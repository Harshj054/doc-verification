"""Officer decision, canonical hashing, and the ledger anchor.

The sequence is deliberate and worth defending out loud in the demo:

  1. build a payload containing NO personal data
  2. hash it with the one canonical function
  3. store payload + hash locally
  4. send only the hash to the ledger
  5. store the transaction reference

If step 5 fails the decision still stands — it is recorded and hashed. Anchoring
is retryable. Losing a lawful decision because a blockchain node was down would
be an absurd failure mode.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Application, CaseStatus, Decision, LedgerAnchor, Outcome
from app.schemas import DecisionCreate, DecisionOut
from app.services import audit, chain
from app.services.canonical import build_decision_payload, payload_hash

router = APIRouter(prefix="/api/cases/{case_id}/decision", tags=["decisions"])


@router.post("", response_model=DecisionOut, status_code=201)
async def decide(
    case_id: str, body: DecisionCreate, db: Session = Depends(get_db)
) -> DecisionOut:
    app_row = db.scalar(
        select(Application)
        .where(Application.id == case_id)
        .options(selectinload(Application.documents), selectinload(Application.decision))
    )
    if app_row is None:
        raise HTTPException(404, "case not found")
    if app_row.decision is not None:
        raise HTTPException(409, "a decision already exists for this case")
    if body.outcome == "rejected" and not body.reasons:
        raise HTTPException(400, "a rejection must carry at least one reason")

    from datetime import datetime, timezone

    decided_at = datetime.now(timezone.utc)
    doc_hashes = [
        {"doc_id": d.id, "sha256": d.sha256, "cid": d.cid} for d in app_row.documents
    ]

    payload = build_decision_payload(
        record_id=app_row.ref_no,
        outcome=body.outcome,
        reasons=body.reasons,
        decided_by=body.decided_by,
        decided_at=decided_at,
        document_hashes=doc_hashes,
    )
    phash = payload_hash(payload)

    decision = Decision(
        application_id=case_id,
        outcome=Outcome(body.outcome),
        reasons=body.reasons,
        note=body.note,
        decided_by=body.decided_by,
        decided_at=decided_at,
        canonical_payload=payload,
        payload_hash=phash,
    )
    db.add(decision)
    app_row.status = CaseStatus.decided

    audit.record(
        db,
        actor=body.decided_by,
        action="decision.recorded",
        application_id=case_id,
        detail={"outcome": body.outcome, "payload_hash": phash},
    )
    db.commit()
    db.refresh(decision)

    # Anchor. Failure here is recoverable — see module docstring.
    try:
        result = await chain.anchor(
            record_id=app_row.ref_no,
            payload_hash=phash,
            document_hashes=doc_hashes,
            decided_at=decided_at,
            decided_by=body.decided_by,
        )
        db.add(
            LedgerAnchor(
                decision_id=decision.id,
                tx_id=result["tx_id"],
                block_number=result.get("block_number"),
                channel=result.get("channel"),
                chaincode=result.get("chaincode"),
                raw_response=result,
            )
        )
        app_row.status = CaseStatus.anchored
        audit.record(
            db,
            actor="system",
            action="decision.anchored",
            application_id=case_id,
            detail={"tx_id": result["tx_id"], "block_number": result.get("block_number")},
        )
    except chain.ChainError as exc:
        audit.record(
            db,
            actor="system",
            action="decision.anchor_failed",
            application_id=case_id,
            detail={"error": str(exc)},
        )

    db.commit()
    return _out(db, decision.id)


@router.post("/anchor", response_model=DecisionOut)
async def retry_anchor(case_id: str, db: Session = Depends(get_db)) -> DecisionOut:
    """Retry a failed anchor. Idempotent on the ledger side."""
    app_row = db.scalar(
        select(Application)
        .where(Application.id == case_id)
        .options(selectinload(Application.documents), selectinload(Application.decision))
    )
    if app_row is None or app_row.decision is None:
        raise HTTPException(404, "no decision to anchor")

    decision = app_row.decision
    if decision.anchor is not None:
        return _out(db, decision.id)

    result = await chain.anchor(
        record_id=app_row.ref_no,
        payload_hash=decision.payload_hash,
        document_hashes=[
            {"doc_id": d.id, "sha256": d.sha256, "cid": d.cid} for d in app_row.documents
        ],
        decided_at=decision.decided_at,
        decided_by=decision.decided_by,
    )

    db.add(
        LedgerAnchor(
            decision_id=decision.id,
            tx_id=result["tx_id"],
            block_number=result.get("block_number"),
            channel=result.get("channel"),
            chaincode=result.get("chaincode"),
            raw_response=result,
        )
    )
    app_row.status = CaseStatus.anchored
    audit.record(
        db,
        actor="system",
        action="decision.anchored",
        application_id=case_id,
        detail={"tx_id": result["tx_id"], "retry": True},
    )
    db.commit()
    return _out(db, decision.id)


def _out(db: Session, decision_id: str) -> DecisionOut:
    decision = db.scalar(
        select(Decision).where(Decision.id == decision_id).options(selectinload(Decision.anchor))
    )
    out = DecisionOut.model_validate(decision)
    out.outcome = decision.outcome.value
    return out
