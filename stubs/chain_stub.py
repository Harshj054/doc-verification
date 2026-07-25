"""Stand-in for the Hyperledger service owned by teammate A.

This is the CONTRACT, not the implementation. Two endpoints, deliberately
minimal. When the real service exists, point CHAIN_API_BASE at it and delete
nothing on our side.

Design rule that must survive into the real service: only hashes cross this
boundary. No applicant name, no caste, no document content. Ever.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Hyperledger stub", version="0.1.0")

# In-memory ledger. Keyed by payload_hash.
_LEDGER: dict[str, dict] = {}
_BLOCK = 184_200


class DocumentHash(BaseModel):
    doc_id: str
    sha256: str
    cid: str | None = None


class AnchorRequest(BaseModel):
    record_type: Literal["tribe_validity_decision"]
    record_id: str
    payload_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    document_hashes: list[DocumentHash] = []
    decided_at: datetime
    decided_by: str


class AnchorResponse(BaseModel):
    tx_id: str
    block_number: int
    channel: str
    chaincode: str
    timestamp: datetime


class VerifyResponse(BaseModel):
    found: bool
    tx_id: str | None = None
    block_number: int | None = None
    timestamp: datetime | None = None
    record_id: str | None = None


@app.post("/anchor", response_model=AnchorResponse)
def anchor(req: AnchorRequest) -> AnchorResponse:
    global _BLOCK

    if req.payload_hash in _LEDGER:
        # Anchoring the same decision twice is idempotent, not an error.
        return AnchorResponse(**_LEDGER[req.payload_hash])

    _BLOCK += 1
    tx_id = hashlib.sha256(
        f"{req.record_id}{req.payload_hash}{_BLOCK}".encode()
    ).hexdigest()

    entry = {
        "tx_id": tx_id,
        "block_number": _BLOCK,
        "channel": "trti-channel",
        "chaincode": "validity-cc",
        "timestamp": datetime.now(timezone.utc),
        "record_id": req.record_id,
    }
    _LEDGER[req.payload_hash] = entry
    return AnchorResponse(**entry)


@app.get("/verify", response_model=VerifyResponse)
def verify(payload_hash: str) -> VerifyResponse:
    if not payload_hash.startswith("sha256:"):
        raise HTTPException(400, "payload_hash must be prefixed with 'sha256:'")

    entry = _LEDGER.get(payload_hash)
    if entry is None:
        return VerifyResponse(found=False)

    return VerifyResponse(
        found=True,
        tx_id=entry["tx_id"],
        block_number=entry["block_number"],
        timestamp=entry["timestamp"],
        record_id=entry["record_id"],
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "anchored": len(_LEDGER)}
