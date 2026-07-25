"""IPFS client (kubo HTTP API).

Ours to own. Documents are pinned to IPFS and addressed by CID; only the CID
and the SHA-256 ever travel to the ledger.

The node in docker-compose runs offline (no public DHT announce), so nothing
leaves the machine. Say that out loud in the demo — "is this data public?" is
the first question any government audience asks about IPFS, and the answer is
no.
"""
from __future__ import annotations

import httpx

from app.config import settings


class IPFSError(RuntimeError):
    pass


async def add_bytes(data: bytes, filename: str) -> str:
    """Pin content and return its CID."""
    url = f"{settings.ipfs_api_url}/api/v0/add"
    params = {"cid-version": "1", "pin": "true", "quieter": "true"}

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, params=params, files={"file": (filename, data)})
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise IPFSError(f"IPFS add failed: {exc}") from exc

    # With quieter=true kubo returns a single JSON object.
    try:
        cid = resp.json()["Hash"]
    except (ValueError, KeyError) as exc:
        raise IPFSError(f"unexpected IPFS response: {resp.text[:200]}") from exc

    return cid


async def cat(cid: str) -> bytes:
    """Retrieve content by CID."""
    url = f"{settings.ipfs_api_url}/api/v0/cat"
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, params={"arg": cid})
            resp.raise_for_status()
            return resp.content
    except httpx.HTTPError as exc:
        raise IPFSError(f"IPFS cat failed for {cid}: {exc}") from exc


def gateway_url(cid: str) -> str:
    return f"{settings.ipfs_gateway_url}/ipfs/{cid}"


async def health() -> dict:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(f"{settings.ipfs_api_url}/api/v0/id")
            resp.raise_for_status()
            body = resp.json()
            return {"ok": True, "peer_id": body.get("ID"), "version": body.get("AgentVersion")}
    except Exception as exc:  # noqa: BLE001 - health check reports, never raises
        return {"ok": False, "error": str(exc)}
