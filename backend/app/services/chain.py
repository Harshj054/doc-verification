"""Client for the Hyperledger service (teammate A).

Thin on purpose. Everything about how the ledger actually works is theirs; our
entire responsibility is a correct payload and a stored transaction reference.

Point CHAIN_API_BASE at the stub or the real service — nothing else changes.
"""
from __future__ import annotations

from datetime import datetime

import httpx

from app.config import settings


class ChainError(RuntimeError):
    pass


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.chain_api_token}"}


async def anchor(
    *,
    record_id: str,
    payload_hash: str,
    document_hashes: list[dict],
    decided_at: datetime,
    decided_by: str,
) -> dict:
    """Anchor a decision. Returns the raw response so we can persist all of it."""
    body = {
        "record_type": "tribe_validity_decision",
        "record_id": record_id,
        "payload_hash": payload_hash,
        "document_hashes": document_hashes,
        "decided_at": decided_at.isoformat(),
        "decided_by": decided_by,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{settings.chain_api_base}/anchor", json=body, headers=_headers()
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as exc:
        raise ChainError(
            f"anchor rejected ({exc.response.status_code}): {exc.response.text[:300]}"
        ) from exc
    except httpx.HTTPError as exc:
        raise ChainError(f"anchor failed: {exc}") from exc


async def verify(payload_hash: str) -> dict:
    """Ask the ledger whether this hash was ever anchored."""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{settings.chain_api_base}/verify",
                params={"payload_hash": payload_hash},
                headers=_headers(),
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        raise ChainError(f"verify failed: {exc}") from exc


async def health() -> dict:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.chain_api_base}/health")
            resp.raise_for_status()
            return {"ok": True, **resp.json()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
