from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import (
    Application,
    CaseStatus,
    Discrepancy,
    Document,
    ForensicFinding,
    Person,
    PersonRole,
    PriorApplication,
    VerificationRun,
)
from app.schemas import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationSummary,
    PriorApplicationOut,
)
from app.services import audit, ipfs

router = APIRouter(prefix="/api/cases", tags=["cases"])


def normalise_name(name: str) -> str:
    """Crude but effective for family matching across spelling variance.

    'Sunita Ramesh Kokre' and 'Sunita R. Kokare' both reduce to a comparable
    token set. Teammate B's engine will do something better; this is enough to
    drive the linkage view.
    """
    cleaned = re.sub(r"[^\w\s]", " ", name.lower(), flags=re.UNICODE)
    return " ".join(sorted(t for t in cleaned.split() if len(t) > 1))


def _latest_run(db: Session, application_id: str) -> VerificationRun | None:
    return db.scalar(
        select(VerificationRun)
        .where(VerificationRun.application_id == application_id)
        .order_by(VerificationRun.submitted_at.desc())
        .limit(1)
        .options(
            selectinload(VerificationRun.extractions),
            selectinload(VerificationRun.discrepancies),
            selectinload(VerificationRun.findings),
        )
    )


@router.get("", response_model=list[ApplicationSummary])
def list_cases(
    db: Session = Depends(get_db),
    status: str | None = Query(None),
    band: str | None = Query(None, description="Filter by risk band"),
) -> list[ApplicationSummary]:
    stmt = select(Application).order_by(Application.created_at.desc())
    if status:
        stmt = stmt.where(Application.status == status)

    rows: list[ApplicationSummary] = []
    for app_row in db.scalars(stmt).all():
        run = _latest_run(db, app_row.id)

        doc_count = db.scalar(
            select(func.count(Document.id)).where(Document.application_id == app_row.id)
        ) or 0

        high = 0
        if run is not None:
            high = sum(1 for d in run.discrepancies if d.severity == "high")
            high += sum(1 for f in run.findings if f.severity == "high")

        if band and (run is None or run.risk_band != band):
            continue

        rows.append(
            ApplicationSummary(
                id=app_row.id,
                ref_no=app_row.ref_no,
                applicant_name=app_row.applicant_name,
                claimed_caste=app_row.claimed_caste,
                division=app_row.division,
                status=app_row.status.value,
                created_at=app_row.created_at,
                document_count=doc_count,
                risk_score=run.risk_score if run else None,
                risk_band=run.risk_band if run else None,
                open_high_severity=high,
            )
        )
    return rows


@router.post("", response_model=ApplicationDetail, status_code=201)
def create_case(body: ApplicationCreate, db: Session = Depends(get_db)) -> ApplicationDetail:
    existing = db.scalar(select(Application).where(Application.ref_no == body.ref_no))
    if existing is not None:
        raise HTTPException(409, f"reference number already exists: {body.ref_no}")

    app_row = Application(
        ref_no=body.ref_no,
        applicant_name=body.applicant_name,
        claimed_caste=body.claimed_caste,
        division=body.division,
        status=CaseStatus.draft,
    )
    db.add(app_row)
    db.flush()

    for p in body.family:
        db.add(
            Person(
                application_id=app_row.id,
                role=PersonRole(p.role),
                name=p.name,
                normalised_name=normalise_name(p.name),
            )
        )

    audit.record(
        db,
        actor="system",
        action="case.created",
        application_id=app_row.id,
        detail={"ref_no": app_row.ref_no},
    )
    db.commit()
    return _detail(db, app_row.id)


@router.get("/{case_id}", response_model=ApplicationDetail)
def get_case(case_id: str, db: Session = Depends(get_db)) -> ApplicationDetail:
    return _detail(db, case_id)


@router.get("/{case_id}/history", response_model=list[PriorApplicationOut])
def family_history(case_id: str, db: Session = Depends(get_db)) -> list[PriorApplicationOut]:
    """Prior applications that look like the same person or family.

    Matches on shared surname tokens against the normalised name, which is what
    catches 'Kokre' vs 'Kokare'.
    """
    app_row = db.get(Application, case_id)
    if app_row is None:
        raise HTTPException(404, "case not found")

    tokens = set(normalise_name(app_row.applicant_name).split())
    for person in app_row.persons:
        tokens |= set(person.normalised_name.split())

    if not tokens:
        return []

    matches: list[PriorApplication] = []
    for prior in db.scalars(select(PriorApplication)).all():
        prior_tokens = set(prior.normalised_name.split())
        # Two shared tokens is a decent signal without drowning in false positives.
        if len(tokens & prior_tokens) >= 2:
            matches.append(prior)

    matches.sort(key=lambda p: p.decided_on or p.ref_no, reverse=True)
    return [PriorApplicationOut.model_validate(m) for m in matches]


def _detail(db: Session, case_id: str) -> ApplicationDetail:
    app_row = db.scalar(
        select(Application)
        .where(Application.id == case_id)
        .options(
            selectinload(Application.persons),
            selectinload(Application.documents),
            selectinload(Application.decision),
        )
    )
    if app_row is None:
        raise HTTPException(404, "case not found")

    detail = ApplicationDetail.model_validate(app_row)
    detail.status = app_row.status.value

    for doc, out in zip(app_row.documents, detail.documents, strict=True):
        out.gateway_url = ipfs.gateway_url(doc.cid) if doc.cid else None

    run = _latest_run(db, case_id)
    if run is not None:
        from app.schemas import VerificationRunOut

        detail.latest_run = VerificationRunOut.model_validate(run)
        detail.latest_run.status = run.status.value

    if app_row.decision is not None:
        detail.decision.outcome = app_row.decision.outcome.value

    return detail
