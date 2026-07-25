"""Audit trail.

Called on every state change. Retrofitting this later is miserable, so it goes
in from the first commit.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditEvent


def record(
    db: Session,
    *,
    actor: str,
    action: str,
    application_id: str | None = None,
    detail: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        application_id=application_id,
        actor=actor,
        action=action,
        detail=detail or {},
    )
    db.add(event)
    return event
