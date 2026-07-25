from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------ input ---

class ApplicationCreate(BaseModel):
    ref_no: str = Field(min_length=3, max_length=64)
    applicant_name: str = Field(min_length=1, max_length=255)
    claimed_caste: str | None = None
    division: str | None = None
    family: list[PersonIn] = []


class PersonIn(BaseModel):
    role: Literal["applicant", "father", "mother", "grandfather", "other"]
    name: str


class DecisionCreate(BaseModel):
    outcome: Literal["approved", "rejected", "referred"]
    reasons: list[str] = []
    note: str | None = None
    decided_by: str


# ----------------------------------------------------------------- output ---

class PersonOut(ORM):
    id: str
    role: str
    name: str


class DocumentOut(ORM):
    id: str
    filename: str
    mime: str
    size_bytes: int
    sha256: str
    cid: str | None
    declared_type: str | None
    uploaded_at: datetime
    gateway_url: str | None = None


class ExtractedFieldOut(ORM):
    id: str
    name: str
    value: str
    confidence: float
    page: int
    bbox: list[float] | None


class ExtractionOut(ORM):
    id: str
    document_id: str
    detected_type: str | None
    script: str | None
    nature: str | None
    fields: list[ExtractedFieldOut]


class DiscrepancyOut(ORM):
    id: str
    document_id: str
    field: str
    extracted: str
    reference: str | None
    source: str
    severity: str
    explanation: str


class ForensicFindingOut(ORM):
    id: str
    document_id: str
    type: str
    severity: str
    explanation: str
    heatmap_url: str | None


class VerificationRunOut(ORM):
    id: str
    external_run_id: str
    status: str
    engine_version: str | None
    submitted_at: datetime
    completed_at: datetime | None
    error: str | None
    risk_score: int | None
    risk_band: str | None
    risk_factors: list | None
    extractions: list[ExtractionOut] = []
    discrepancies: list[DiscrepancyOut] = []
    findings: list[ForensicFindingOut] = []


class LedgerAnchorOut(ORM):
    id: str
    tx_id: str
    block_number: int | None
    channel: str | None
    chaincode: str | None
    anchored_at: datetime


class DecisionOut(ORM):
    id: str
    outcome: str
    reasons: list
    note: str | None
    decided_by: str
    decided_at: datetime
    payload_hash: str
    anchor: LedgerAnchorOut | None = None


class ApplicationSummary(ORM):
    """Row shape for the officer work queue."""
    id: str
    ref_no: str
    applicant_name: str
    claimed_caste: str | None
    division: str | None
    status: str
    created_at: datetime
    document_count: int = 0
    risk_score: int | None = None
    risk_band: str | None = None
    open_high_severity: int = 0


class ApplicationDetail(ORM):
    id: str
    ref_no: str
    applicant_name: str
    claimed_caste: str | None
    division: str | None
    status: str
    created_at: datetime
    persons: list[PersonOut] = []
    documents: list[DocumentOut] = []
    latest_run: VerificationRunOut | None = None
    decision: DecisionOut | None = None


class PriorApplicationOut(ORM):
    id: str
    ref_no: str
    applicant_name: str
    claimed_caste: str | None
    division: str | None
    outcome: str
    decided_on: datetime | None
    ground: str | None


class AuditEventOut(ORM):
    id: str
    application_id: str | None
    actor: str
    action: str
    detail: dict | None
    created_at: datetime


class PublicVerifyOut(BaseModel):
    """What the QR code resolves to. Deliberately reveals nothing personal."""
    payload_hash: str
    found_on_ledger: bool
    matches_local_record: bool
    record_id: str | None = None
    outcome: str | None = None
    decided_at: datetime | None = None
    tx_id: str | None = None
    block_number: int | None = None
    anchored_at: datetime | None = None
    message: str


ApplicationCreate.model_rebuild()
