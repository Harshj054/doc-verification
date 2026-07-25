"""Public certificate verification — what the QR code resolves to.

No authentication. Deliberately reveals nothing personal: given a hash, it says
whether that decision is on the ledger and whether our local record still
produces the same hash. Someone holding a certificate can confirm it is genuine
without learning anything about anyone else.

The double check matters. The ledger proves the hash was anchored; recomputing
locally proves our stored record has not been altered since. Either one alone is
weaker than both together.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Decision
from app.schemas import PublicVerifyOut
from app.services import chain
from app.services.canonical import payload_hash

router = APIRouter(prefix="/api/verify", tags=["public"])


@router.get("", response_model=PublicVerifyOut)
async def verify(payload_hash_q: str, db: Session = Depends(get_db)) -> PublicVerifyOut:
    phash = payload_hash_q.strip()
    if not phash.startswith("sha256:"):
        phash = f"sha256:{phash}"

    decision = db.scalar(
        select(Decision)
        .where(Decision.payload_hash == phash)
        .options(selectinload(Decision.anchor))
    )

    # Recompute from the stored canonical payload — catches local tampering.
    matches_local = False
    if decision is not None:
        matches_local = payload_hash(decision.canonical_payload) == phash

    try:
        ledger = await chain.verify(phash)
    except chain.ChainError:
        ledger = {"found": False}

    found = bool(ledger.get("found"))

    if found and matches_local:
        message = "Genuine. This decision is recorded on the ledger and the local record is unaltered."
    elif found and decision is None:
        message = "Anchored on the ledger, but no matching local record was found."
    elif found and not matches_local:
        message = "WARNING: anchored on the ledger, but the local record no longer matches. Escalate."
    elif decision is not None:
        message = "A local record exists but was never anchored. Not yet verifiable."
    else:
        message = "No record found for this hash. This certificate cannot be verified."

    return PublicVerifyOut(
        payload_hash=phash,
        found_on_ledger=found,
        matches_local_record=matches_local,
        record_id=ledger.get("record_id") or (decision.application.ref_no if decision else None),
        outcome=decision.outcome.value if decision else None,
        decided_at=decision.decided_at if decision else None,
        tx_id=ledger.get("tx_id"),
        block_number=ledger.get("block_number"),
        anchored_at=decision.anchor.anchored_at if decision and decision.anchor else None,
        message=message,
    )
