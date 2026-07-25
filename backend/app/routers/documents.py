"""Document upload — hash, store, pin to IPFS.

This is our lane. The order matters: we hash the original bytes first, so the
SHA-256 describes exactly what the citizen submitted, before anything else in
the system has had a chance to touch it.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import Application, CaseStatus, Document
from app.schemas import DocumentOut
from app.services import audit, ipfs
from app.services.canonical import sha256_bytes

router = APIRouter(prefix="/api/cases/{case_id}/documents", tags=["documents"])

MAX_BYTES = 50 * 1024 * 1024  # 50 MB — generous for a scanned bundle
ALLOWED = {
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/webp",
    "application/pdf",
}


@router.post("", response_model=DocumentOut, status_code=201)
async def upload(
    case_id: str,
    file: UploadFile = File(...),
    declared_type: str | None = Form(None),
    db: Session = Depends(get_db),
) -> DocumentOut:
    app_row = db.get(Application, case_id)
    if app_row is None:
        raise HTTPException(404, "case not found")

    if file.content_type not in ALLOWED:
        raise HTTPException(
            415,
            f"unsupported type {file.content_type}. Accepted: {', '.join(sorted(ALLOWED))}",
        )

    data = await file.read()
    if not data:
        raise HTTPException(400, "empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"file exceeds {MAX_BYTES // (1024 * 1024)} MB")

    # Hash the original bytes before anything else touches them.
    digest = sha256_bytes(data)

    # Keep a local copy too. IPFS is the addressable store; this is the
    # operational one, and it means a dead IPFS node never blocks the demo.
    safe_name = f"{digest[:16]}_{file.filename or 'upload'}".replace("/", "_").replace("\\", "_")
    path = settings.resolved_upload_dir / safe_name
    path.write_bytes(data)

    cid: str | None = None
    try:
        cid = await ipfs.add_bytes(data, file.filename or safe_name)
    except ipfs.IPFSError as exc:
        # Non-fatal: the document is stored and hashed. Pin can be retried.
        audit.record(
            db,
            actor="system",
            action="document.ipfs_pin_failed",
            application_id=case_id,
            detail={"filename": file.filename, "error": str(exc)},
        )

    doc = Document(
        application_id=case_id,
        filename=file.filename or safe_name,
        mime=file.content_type,
        size_bytes=len(data),
        sha256=digest,
        cid=cid,
        storage_path=str(path),
        declared_type=declared_type,
    )
    db.add(doc)

    if app_row.status == CaseStatus.draft:
        app_row.status = CaseStatus.documents_uploaded

    audit.record(
        db,
        actor="system",
        action="document.uploaded",
        application_id=case_id,
        detail={"filename": doc.filename, "sha256": digest, "cid": cid},
    )
    db.commit()
    db.refresh(doc)

    out = DocumentOut.model_validate(doc)
    out.gateway_url = ipfs.gateway_url(cid) if cid else None
    return out


@router.post("/{doc_id}/repin", response_model=DocumentOut)
async def repin(case_id: str, doc_id: str, db: Session = Depends(get_db)) -> DocumentOut:
    """Retry an IPFS pin that failed at upload time."""
    doc = db.get(Document, doc_id)
    if doc is None or doc.application_id != case_id:
        raise HTTPException(404, "document not found")

    from pathlib import Path

    data = Path(doc.storage_path).read_bytes()
    doc.cid = await ipfs.add_bytes(data, doc.filename)

    audit.record(
        db,
        actor="system",
        action="document.repinned",
        application_id=case_id,
        detail={"doc_id": doc_id, "cid": doc.cid},
    )
    db.commit()
    db.refresh(doc)

    out = DocumentOut.model_validate(doc)
    out.gateway_url = ipfs.gateway_url(doc.cid) if doc.cid else None
    return out
