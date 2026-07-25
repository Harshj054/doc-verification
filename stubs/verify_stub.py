"""Stand-in for the OCR / document-verification service owned by teammate B.

This is the CONTRACT. Teammate B implements these two endpoints; everything
inside them is theirs. Our backend only ever submits a run and polls it.

Async submit-then-poll is deliberate: real OCR over a multi-page bundle takes
tens of seconds, and we do not want that inside a request the officer is
waiting on.

The canned response below encodes the demo narrative (the Kokare file), so the
frontend has realistic data to build against before the real engine lands.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Document verification stub", version="0.1.0")

_RUNS: dict[str, dict] = {}


# ---------------------------------------------------------------- request ---

class DocumentRef(BaseModel):
    doc_id: str
    cid: str
    gateway_url: str
    filename: str
    mime: str


class VerifyRequest(BaseModel):
    application_ref: str
    documents: list[DocumentRef]


class RunAccepted(BaseModel):
    run_id: str
    status: Literal["queued"]


# --------------------------------------------------------------- response ---

class ExtractedField(BaseModel):
    name: str
    value: str
    confidence: float          # 0.0 – 1.0
    page: int
    bbox: list[float]          # [x, y, w, h] normalised 0–1


class ForensicFinding(BaseModel):
    type: str                  # e.g. "date_alteration", "font_mismatch"
    severity: Literal["low", "medium", "high"]
    explanation: str           # plain language — an officer must be able to quote it
    heatmap_url: str | None = None


class DocumentResult(BaseModel):
    doc_id: str
    detected_type: str
    script: str                # "latn" | "deva" | "mixed"
    nature: str                # "printed" | "handwritten" | "hybrid"
    fields: list[ExtractedField]
    forensics: list[ForensicFinding] = []


class Discrepancy(BaseModel):
    doc_id: str
    field: str
    extracted: str
    reference: str | None
    source: str                # which government system the reference came from
    severity: Literal["low", "medium", "high"]
    explanation: str


class RiskFactor(BaseModel):
    factor: str
    weight: int
    explanation: str


class Risk(BaseModel):
    score: int                 # 0–100
    band: Literal["low", "medium", "high"]
    factors: list[RiskFactor]


class RunResult(BaseModel):
    run_id: str
    status: Literal["queued", "running", "completed", "failed"]
    engine_version: str | None = None
    submitted_at: datetime
    completed_at: datetime | None = None
    documents: list[DocumentResult] = []
    discrepancies: list[Discrepancy] = []
    risk: Risk | None = None
    error: str | None = None


# ------------------------------------------------------------------ canned ---

def _canned(run_id: str, req: VerifyRequest, submitted_at: datetime) -> dict:
    """The Kokare demo narrative, so the UI has something real to render."""
    docs = {d.filename: d.doc_id for d in req.documents}

    def pick(*needles: str) -> str:
        for name, doc_id in docs.items():
            if any(n in name.lower() for n in needles):
                return doc_id
        return req.documents[0].doc_id if req.documents else "unknown"

    own_cert = pick("own", "2019", "applicant")
    father_cert = pick("father", "1994")
    grandfather = pick("grandfather", "1968", "school")

    return {
        "run_id": run_id,
        "status": "completed",
        "engine_version": "stub-0.1.0",
        "submitted_at": submitted_at,
        "completed_at": datetime.now(timezone.utc),
        "documents": [
            {
                "doc_id": own_cert,
                "detected_type": "caste_certificate",
                "script": "deva",
                "nature": "printed",
                "fields": [
                    {"name": "holder_name", "value": "सुनीता रमेश कोकरे", "confidence": 0.97, "page": 1, "bbox": [0.14, 0.28, 0.46, 0.05]},
                    {"name": "father_name", "value": "रमेश दत्तात्रय कोकरे", "confidence": 0.95, "page": 1, "bbox": [0.14, 0.35, 0.48, 0.05]},
                    {"name": "caste", "value": "महादेव कोळी", "confidence": 0.93, "page": 1, "bbox": [0.14, 0.42, 0.30, 0.05]},
                    {"name": "certificate_no", "value": "MH/PUN/2019/0084412", "confidence": 0.99, "page": 1, "bbox": [0.58, 0.16, 0.32, 0.04]},
                    {"name": "issue_date", "value": "2019-06-11", "confidence": 0.98, "page": 1, "bbox": [0.58, 0.22, 0.22, 0.04]},
                    {"name": "issuing_authority", "value": "Tahsildar, Pune", "confidence": 0.91, "page": 1, "bbox": [0.14, 0.78, 0.36, 0.05]},
                ],
                "forensics": [],
            },
            {
                "doc_id": father_cert,
                "detected_type": "caste_certificate",
                "script": "deva",
                "nature": "hybrid",
                "fields": [
                    {"name": "holder_name", "value": "रमेश दत्तात्रय कोकरे", "confidence": 0.89, "page": 1, "bbox": [0.15, 0.30, 0.47, 0.05]},
                    {"name": "caste", "value": "महादेव कोळी", "confidence": 0.86, "page": 1, "bbox": [0.15, 0.44, 0.30, 0.05]},
                    {"name": "certificate_no", "value": "MH/PUN/1994/1173", "confidence": 0.82, "page": 1, "bbox": [0.57, 0.17, 0.30, 0.04]},
                    {"name": "issue_date", "value": "1994-03-22", "confidence": 0.41, "page": 1, "bbox": [0.57, 0.23, 0.22, 0.04]},
                ],
                "forensics": [
                    {
                        "type": "date_alteration",
                        "severity": "high",
                        "explanation": (
                            "The issue-date field shows compression and noise characteristics "
                            "inconsistent with the surrounding document. The digits appear to "
                            "have been overwritten after the original scan."
                        ),
                        "heatmap_url": "/static/heatmaps/father_cert_ela.png",
                    }
                ],
            },
            {
                "doc_id": grandfather,
                "detected_type": "school_leaving_record",
                "script": "deva",
                "nature": "handwritten",
                "fields": [
                    {"name": "holder_name", "value": "दत्तात्रय गणपत कोकरे", "confidence": 0.71, "page": 1, "bbox": [0.18, 0.26, 0.44, 0.06]},
                    {"name": "caste", "value": "महादेव कोली", "confidence": 0.58, "page": 1, "bbox": [0.18, 0.40, 0.28, 0.06]},
                    {"name": "issue_date", "value": "1968-04-30", "confidence": 0.64, "page": 1, "bbox": [0.60, 0.20, 0.24, 0.05]},
                ],
                "forensics": [],
            },
        ],
        "discrepancies": [
            {
                "doc_id": grandfather,
                "field": "caste",
                "extracted": "महादेव कोली",
                "reference": "महादेव कोळी",
                "source": "MAHA-IT caste certificate register",
                "severity": "medium",
                "explanation": (
                    "Spelling differs by one character (कोली vs कोळी) between the 1968 "
                    "school record and the government register. Common transliteration "
                    "variance in records of this period, but requires officer confirmation "
                    "because the affinity claim rests on this document."
                ),
            },
            {
                "doc_id": father_cert,
                "field": "issue_date",
                "extracted": "1994-03-22",
                "reference": "1994-03-12",
                "source": "MAHA-IT caste certificate register",
                "severity": "high",
                "explanation": (
                    "Issue date on the submitted document does not match the register entry "
                    "for certificate MH/PUN/1994/1173. Combined with the forensic finding on "
                    "the same field, this indicates deliberate alteration."
                ),
            },
        ],
        "risk": {
            "score": 72,
            "band": "high",
            "factors": [
                {
                    "factor": "prior_rejection_same_family",
                    "weight": 40,
                    "explanation": (
                        "Application TVC-2021-004417 by Sunita R. Kokare (recorded as "
                        "'Sunita Ramesh Kokre') was rejected in 2021 on affinity grounds. "
                        "Name variance suggests the same individual."
                    ),
                },
                {
                    "factor": "document_tampering_detected",
                    "weight": 25,
                    "explanation": "High-severity forensic finding on the father's caste certificate.",
                },
                {
                    "factor": "low_confidence_affinity_source",
                    "weight": 7,
                    "explanation": (
                        "The affinity claim rests on a handwritten 1968 record extracted at "
                        "0.58 confidence. Manual reading recommended."
                    ),
                },
            ],
        },
    }


# ------------------------------------------------------------------ routes ---

@app.post("/verify", response_model=RunAccepted, status_code=202)
def submit(req: VerifyRequest) -> RunAccepted:
    if not req.documents:
        raise HTTPException(400, "at least one document is required")

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    _RUNS[run_id] = _canned(run_id, req, datetime.now(timezone.utc))
    return RunAccepted(run_id=run_id, status="queued")


@app.get("/runs/{run_id}", response_model=RunResult)
def get_run(run_id: str) -> RunResult:
    run = _RUNS.get(run_id)
    if run is None:
        raise HTTPException(404, f"no such run: {run_id}")
    return RunResult(**run)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "runs": len(_RUNS)}
