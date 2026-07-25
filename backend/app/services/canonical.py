"""Canonical JSON and hashing.

This module is load-bearing for the whole demo. The hash computed when a
decision is recorded must be byte-identical to the hash recomputed when
somebody scans the QR code months later. If they differ by one character the
verification page says "not found" and the demo dies on stage.

So: exactly one implementation, used by both paths, pinned by a test.

Rules:
  - keys sorted
  - no insignificant whitespace
  - UTF-8, not ASCII-escaped (Devanagari must survive as itself)
  - datetimes as UTC RFC-3339 with a trailing Z, second precision
  - no floats anywhere in the payload (they are not reproducible across
    languages; if you need one, send it as a string)
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any


def rfc3339(dt: datetime) -> str:
    """UTC, second precision, trailing Z. Stable across platforms."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _reject_floats(value: Any, path: str = "$") -> None:
    if isinstance(value, float):
        raise ValueError(
            f"float at {path}: floats are not reproducible across languages. "
            "Send it as a string."
        )
    if isinstance(value, dict):
        for k, v in value.items():
            _reject_floats(v, f"{path}.{k}")
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _reject_floats(v, f"{path}[{i}]")


def canonicalize(payload: dict) -> bytes:
    """Serialise to the exact bytes we hash."""
    _reject_floats(payload)
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def payload_hash(payload: dict) -> str:
    """Prefixed digest, e.g. 'sha256:9f2c...'. The prefix is part of the contract."""
    return "sha256:" + hashlib.sha256(canonicalize(payload)).hexdigest()


def sha256_bytes(data: bytes) -> str:
    """Bare digest for file content — no prefix, per the document_hashes contract."""
    return hashlib.sha256(data).hexdigest()


def build_decision_payload(
    *,
    record_id: str,
    outcome: str,
    reasons: list[str],
    decided_by: str,
    decided_at: datetime,
    document_hashes: list[dict],
) -> dict:
    """The canonical decision record.

    Deliberately contains NO personal data — no applicant name, no caste, no
    document content. Only identifiers, the outcome, and hashes. This is what
    makes it safe to anchor on a ledger we cannot erase from.

    `document_hashes` entries are sorted by doc_id so ordering can never vary.
    """
    return {
        "schema": "trti.decision.v1",
        "record_type": "tribe_validity_decision",
        "record_id": record_id,
        "outcome": outcome,
        "reasons": sorted(reasons),
        "decided_by": decided_by,
        "decided_at": rfc3339(decided_at),
        "document_hashes": sorted(
            (
                {"doc_id": d["doc_id"], "sha256": d["sha256"], "cid": d.get("cid")}
                for d in document_hashes
            ),
            key=lambda d: d["doc_id"],
        ),
    }
