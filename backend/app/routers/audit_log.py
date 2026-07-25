from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuditEvent
from app.schemas import AuditEventOut

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=list[AuditEventOut])
def list_events(
    db: Session = Depends(get_db),
    case_id: str | None = Query(None),
    limit: int = Query(200, le=1000),
) -> list[AuditEventOut]:
    stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit)
    if case_id:
        stmt = stmt.where(AuditEvent.application_id == case_id)
    return [AuditEventOut.model_validate(e) for e in db.scalars(stmt).all()]
