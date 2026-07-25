"""Client for the OCR / document-verification service (teammate B).

We submit a run and poll it. Everything inside — preprocessing, OCR, entity
extraction, cross-checking, forensics, risk scoring — is theirs. We persist
what comes back.

Submit-then-poll rather than a blocking call: real OCR over a multi-page bundle
takes tens of seconds and must not sit inside a request an officer is waiting
on.
"""
from __future__ import annotations

import httpx

from app.config import settings


class VerificationError(RuntimeError):
    pass


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.verification_api_token}"}


async def submit(application_ref: str, documents: list[dict]) -> dict:
    """Queue a verification run.

    `documents` entries: doc_id, cid, gateway_url, filename, mime.
    We pass the IPFS gateway URL rather than the bytes — their service fetches
    what it needs, and large scans never travel through our API twice.
    """
    body = {"application_ref": application_ref, "documents": documents}

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{settings.verification_api_base}/verify", json=body, headers=_headers()
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as exc:
        raise VerificationError(
            f"submit rejected ({exc.response.status_code}): {exc.response.text[:300]}"
        ) from exc
    except httpx.HTTPError as exc:
        raise VerificationError(f"submit failed: {exc}") from exc


async def poll(run_id: str) -> dict:
    """Fetch current state of a run."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{settings.verification_api_base}/runs/{run_id}", headers=_headers()
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        raise VerificationError(f"poll failed for {run_id}: {exc}") from exc


async def health() -> dict:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.verification_api_base}/health")
            resp.raise_for_status()
            return {"ok": True, **resp.json()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
