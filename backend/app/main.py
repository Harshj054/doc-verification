from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import (
    audit_log,
    auth,
    cases,
    decisions,
    documents,
    public_verify,
    verification,
)
from app.services import chain, ipfs
from app.services import verification as verification_svc

app = FastAPI(
    title="TRTI Caste Validity Verification",
    description=(
        "Backend for the TRTI verification prototype. Owns cases, documents, "
        "IPFS pinning, decisions and the audit trail. OCR/verification and the "
        "Hyperledger ledger are external services behind stable contracts."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(cases.router)
app.include_router(documents.router)
app.include_router(verification.router)
app.include_router(decisions.router)
app.include_router(public_verify.router)
app.include_router(audit_log.router)


@app.get("/api/health", tags=["ops"])
async def health() -> dict:
    """Whether every dependency is reachable.

    Worth having on screen during the demo — if IPFS or a stub is down you want
    to know before you click, not during.
    """
    return {
        "api": {"ok": True},
        "ipfs": await ipfs.health(),
        "chain": await chain.health(),
        "verification": await verification_svc.health(),
    }
