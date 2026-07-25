"""Submitting to, and syncing from, teammate B's verification service.

We hold no opinion about how the results were produced. We persist them and
make them renderable.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import (
    Application,
    CaseStatus,
    Discrepancy,
    Document,
    Extraction,
    ExtractedField,
    ForensicFinding,
    RunStatus,
    VerificationRun,
)
from app.schemas import VerificationRunOut
from app.services import audit, ipfs, verification

router = APIRouter(prefix="/api/cases/{case_id}/verification", tags=["verification"])


@router.post("", response_model=VerificationRunOut, status_code=202)
async def start(case_id: str, db: Session = Depends(get_db)) -> VerificationRunOut:
    app_row = db.scalar(
        select(Application)
        .where(Application.id == case_id)
        .options(selectinload(Application.documents))
    )
    if app_row is None:
        raise HTTPException(404, "case not found")
    if not app_row.documents:
        raise HTTPException(400, "upload documents before running verification")

    unpinned = [d.filename for d in app_row.documents if not d.cid]
    if unpinned:
        raise HTTPException(
            409,
            f"these documents are not pinned to IPFS yet: {', '.join(unpinned)}. "
            "Retry the pin before submitting.",
        )

    payload = [
        {
            "doc_id": d.id,
            "cid": d.cid,
            "gateway_url": ipfs.gateway_url(d.cid),
            "filename": d.filename,
            "mime": d.mime,
        }
        for d in app_row.documents
    ]

    accepted = await verification.submit(app_row.ref_no, payload)

    run = VerificationRun(
        application_id=case_id,
        external_run_id=accepted["run_id"],
        status=RunStatus.queued,
    )
    db.add(run)
    app_row.status = CaseStatus.verification_running

    audit.record(
        db,
        actor="system",
        action="verification.submitted",
        application_id=case_id,
        detail={"run_id": accepted["run_id"], "documents": len(payload)},
    )
    db.commit()
    db.refresh(run)

    out = VerificationRunOut.model_validate(run)
    out.status = run.status.value
    return out


@router.post("/sync", response_model=VerificationRunOut)
async def sync(case_id: str, db: Session = Depends(get_db)) -> VerificationRunOut:
    """Poll the external run and persist whatever has landed.

    Idempotent — safe to call repeatedly from the UI while a run is in flight.
    """
    run = db.scalar(
        select(VerificationRun)
        .where(VerificationRun.application_id == case_id)
        .order_by(VerificationRun.submitted_at.desc())
        .limit(1)
    )
    if run is None:
        raise HTTPException(404, "no verification run for this case")

    result = await verification.poll(run.external_run_id)
    status = result.get("status", "running")

    run.status = RunStatus(status)
    run.engine_version = result.get("engine_version")
    run.error = result.get("error")
    if result.get("completed_at"):
        run.completed_at = datetime.fromisoformat(result["completed_at"].replace("Z", "+00:00"))

    if status != "completed":
        db.commit()
        db.refresh(run)
        out = VerificationRunOut.model_validate(run)
        out.status = run.status.value
        return out

    # Completed — replace stored results wholesale so re-syncing stays idempotent.
    for coll in (run.extractions, run.discrepancies, run.findings):
        for row in list(coll):
            db.delete(row)
    db.flush()

    known_docs = {
        d.id for d in db.scalars(select(Document).where(Document.application_id == case_id)).all()
    }

    for doc_result in result.get("documents", []):
        doc_id = doc_result["doc_id"]
        if doc_id not in known_docs:
            continue  # engine returned a document we do not know about; ignore rather than crash

        extraction = Extraction(
            run_id=run.id,
            document_id=doc_id,
            detected_type=doc_result.get("detected_type"),
            script=doc_result.get("script"),
            nature=doc_result.get("nature"),
        )
        db.add(extraction)
        db.flush()

        for f in doc_result.get("fields", []):
            db.add(
                ExtractedField(
                    extraction_id=extraction.id,
                    name=f["name"],
                    value=f["value"],
                    confidence=float(f.get("confidence", 0.0)),
                    page=int(f.get("page", 1)),
                    bbox=f.get("bbox"),
                )
            )

        for finding in doc_result.get("forensics", []):
            db.add(
                ForensicFinding(
                    run_id=run.id,
                    document_id=doc_id,
                    type=finding["type"],
                    severity=finding["severity"],
                    explanation=finding["explanation"],
                    heatmap_url=finding.get("heatmap_url"),
                )
            )

    for d in result.get("discrepancies", []):
        if d["doc_id"] not in known_docs:
            continue
        db.add(
            Discrepancy(
                run_id=run.id,
                document_id=d["doc_id"],
                field=d["field"],
                extracted=d["extracted"],
                reference=d.get("reference"),
                source=d.get("source", "unknown"),
                severity=d["severity"],
                explanation=d["explanation"],
            )
        )

    risk = result.get("risk") or {}
    run.risk_score = risk.get("score")
    run.risk_band = risk.get("band")
    run.risk_factors = risk.get("factors")

    app_row = db.get(Application, case_id)
    if app_row and app_row.status == CaseStatus.verification_running:
        app_row.status = CaseStatus.awaiting_officer

    audit.record(
        db,
        actor="system",
        action="verification.completed",
        application_id=case_id,
        detail={
            "run_id": run.external_run_id,
            "risk_score": run.risk_score,
            "discrepancies": len(result.get("discrepancies", [])),
        },
    )
    db.commit()

    # The session is configured with expire_on_commit=False, so `run` still
    # holds the collections as they looked after the deletes above — i.e. empty.
    # Re-querying alone would hand back that same identity-mapped object.
    # Expire it first so the eager loads actually hit the database.
    run_id = run.id
    db.expire_all()

    run = db.scalar(
        select(VerificationRun)
        .where(VerificationRun.id == run_id)
        .options(
            selectinload(VerificationRun.extractions).selectinload(Extraction.fields),
            selectinload(VerificationRun.discrepancies),
            selectinload(VerificationRun.findings),
        )
    )
    out = VerificationRunOut.model_validate(run)
    out.status = run.status.value
    return out
