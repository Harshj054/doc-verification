"""Data model.

Note the split of ownership: everything under "verification results" is
*written by us but computed by teammate B* — we persist what their service
returns so the UI can render it and the audit trail can reference it. We never
compute those values ourselves.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _uid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class CaseStatus(str, enum.Enum):
    draft = "draft"
    documents_uploaded = "documents_uploaded"
    verification_running = "verification_running"
    awaiting_officer = "awaiting_officer"
    decided = "decided"
    anchored = "anchored"


class Outcome(str, enum.Enum):
    approved = "approved"
    rejected = "rejected"
    referred = "referred"


class PersonRole(str, enum.Enum):
    applicant = "applicant"
    father = "father"
    mother = "mother"
    grandfather = "grandfather"
    other = "other"


# --------------------------------------------------------------- the case ---

class Application(Base):
    __tablename__ = "applications"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    ref_no: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    applicant_name: Mapped[str] = mapped_column(String(255))
    claimed_caste: Mapped[str | None] = mapped_column(String(255), nullable=True)
    division: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[CaseStatus] = mapped_column(
        Enum(CaseStatus, native_enum=False), default=CaseStatus.draft, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    persons: Mapped[list[Person]] = relationship(back_populates="application", cascade="all, delete-orphan")
    documents: Mapped[list[Document]] = relationship(back_populates="application", cascade="all, delete-orphan")
    runs: Mapped[list[VerificationRun]] = relationship(back_populates="application", cascade="all, delete-orphan")
    decision: Mapped[Decision | None] = relationship(back_populates="application", uselist=False, cascade="all, delete-orphan")


class Person(Base):
    """Family members named on the file. Drives the linkage view."""
    __tablename__ = "persons"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    application_id: Mapped[str] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    role: Mapped[PersonRole] = mapped_column(Enum(PersonRole, native_enum=False))
    name: Mapped[str] = mapped_column(String(255), index=True)
    normalised_name: Mapped[str] = mapped_column(String(255), index=True)  # for fuzzy family matching

    application: Mapped[Application] = relationship(back_populates="persons")


class Document(Base):
    """An uploaded file. We own hashing and the IPFS pin."""
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    application_id: Mapped[str] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(512))
    mime: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    cid: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    storage_path: Mapped[str] = mapped_column(String(1024))
    declared_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    application: Mapped[Application] = relationship(back_populates="documents")


# ----------------------------------------------- verification (teammate B) ---

class RunStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class VerificationRun(Base):
    __tablename__ = "verification_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    application_id: Mapped[str] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    external_run_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus, native_enum=False), default=RunStatus.queued)
    engine_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    risk_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    risk_band: Mapped[str | None] = mapped_column(String(16), nullable=True)
    risk_factors: Mapped[list | None] = mapped_column(JSON, nullable=True)

    application: Mapped[Application] = relationship(back_populates="runs")
    extractions: Mapped[list[Extraction]] = relationship(back_populates="run", cascade="all, delete-orphan")
    discrepancies: Mapped[list[Discrepancy]] = relationship(back_populates="run", cascade="all, delete-orphan")
    findings: Mapped[list[ForensicFinding]] = relationship(back_populates="run", cascade="all, delete-orphan")


class Extraction(Base):
    __tablename__ = "extractions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    run_id: Mapped[str] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    detected_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    script: Mapped[str | None] = mapped_column(String(16), nullable=True)
    nature: Mapped[str | None] = mapped_column(String(16), nullable=True)

    run: Mapped[VerificationRun] = relationship(back_populates="extractions")
    fields: Mapped[list[ExtractedField]] = relationship(back_populates="extraction", cascade="all, delete-orphan")


class ExtractedField(Base):
    """One field, with the provenance that lets the UI point at the pixels."""
    __tablename__ = "extracted_fields"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    extraction_id: Mapped[str] = mapped_column(ForeignKey("extractions.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(64), index=True)
    value: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    page: Mapped[int] = mapped_column(Integer, default=1)
    bbox: Mapped[list | None] = mapped_column(JSON, nullable=True)  # [x, y, w, h] normalised

    extraction: Mapped[Extraction] = relationship(back_populates="fields")


class Discrepancy(Base):
    __tablename__ = "discrepancies"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    run_id: Mapped[str] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    field: Mapped[str] = mapped_column(String(64))
    extracted: Mapped[str] = mapped_column(Text)
    reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(255))
    severity: Mapped[str] = mapped_column(String(16), index=True)
    explanation: Mapped[str] = mapped_column(Text)

    run: Mapped[VerificationRun] = relationship(back_populates="discrepancies")


class ForensicFinding(Base):
    __tablename__ = "forensic_findings"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    run_id: Mapped[str] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16), index=True)
    explanation: Mapped[str] = mapped_column(Text)
    heatmap_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    run: Mapped[VerificationRun] = relationship(back_populates="findings")


# ------------------------------------------------ decision + chain anchor ---

class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), unique=True, index=True
    )
    outcome: Mapped[Outcome] = mapped_column(Enum(Outcome, native_enum=False))
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by: Mapped[str] = mapped_column(String(128))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    # The exact bytes we hashed. Stored so verification is reproducible years later.
    canonical_payload: Mapped[dict] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(String(71), unique=True, index=True)  # "sha256:" + 64

    application: Mapped[Application] = relationship(back_populates="decision")
    anchor: Mapped[LedgerAnchor | None] = relationship(
        back_populates="decision", uselist=False, cascade="all, delete-orphan"
    )


class LedgerAnchor(Base):
    __tablename__ = "ledger_anchors"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    decision_id: Mapped[str] = mapped_column(
        ForeignKey("decisions.id", ondelete="CASCADE"), unique=True, index=True
    )
    tx_id: Mapped[str] = mapped_column(String(128), index=True)
    block_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    channel: Mapped[str | None] = mapped_column(String(128), nullable=True)
    chaincode: Mapped[str | None] = mapped_column(String(128), nullable=True)
    anchored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    raw_response: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    decision: Mapped[Decision] = relationship(back_populates="anchor")


# ------------------------------------------------------------ audit trail ---

class AuditEvent(Base):
    """Written on every state change. Tamper-evidence starts here, not at the chain."""
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    application_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(64), index=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)


# ------------------------------------- prior applications (family history) ---

class PriorApplication(Base):
    """Historical outcomes seeded from the legacy archive.

    In production this is a view over the real 7.5 lakh records. Here it is a
    table we seed, so the risk engine has something to find.
    """
    __tablename__ = "prior_applications"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    ref_no: Mapped[str] = mapped_column(String(64), unique=True)
    applicant_name: Mapped[str] = mapped_column(String(255), index=True)
    normalised_name: Mapped[str] = mapped_column(String(255), index=True)
    claimed_caste: Mapped[str | None] = mapped_column(String(255), nullable=True)
    division: Mapped[str | None] = mapped_column(String(128), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32))
    decided_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ground: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_same_family_hint: Mapped[bool] = mapped_column(Boolean, default=False)
