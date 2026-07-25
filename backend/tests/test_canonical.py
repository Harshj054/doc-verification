"""Pins the canonical hash.

If this test fails, QR verification is broken and the demo dies on stage. Do
not "fix" it by updating the expected hash — work out why the bytes changed.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.canonical import (
    build_decision_payload,
    canonicalize,
    payload_hash,
    rfc3339,
)

FIXED = datetime(2026, 7, 25, 10, 14, 22, 123456, tzinfo=timezone.utc)

PAYLOAD = build_decision_payload(
    record_id="TVC-2026-000117",
    outcome="approved",
    reasons=["affinity_established", "documents_verified"],
    decided_by="officer:SCC-PUNE-014",
    decided_at=FIXED,
    document_hashes=[
        {"doc_id": "d2", "sha256": "b" * 64, "cid": "bafy2"},
        {"doc_id": "d1", "sha256": "a" * 64, "cid": "bafy1"},
    ],
)

# Golden value. Regenerate ONLY with a deliberate schema change.
EXPECTED = "sha256:e27cd2774268160d26aecb67acf8ad787e742d44b4d9b96828f6c3fac61246ca"


def test_microseconds_are_truncated():
    assert rfc3339(FIXED) == "2026-07-25T10:14:22Z"


def test_naive_datetime_treated_as_utc():
    naive = datetime(2026, 7, 25, 10, 14, 22)
    assert rfc3339(naive) == "2026-07-25T10:14:22Z"


def test_document_hashes_sorted_regardless_of_input_order():
    assert [d["doc_id"] for d in PAYLOAD["document_hashes"]] == ["d1", "d2"]


def test_reasons_sorted():
    payload = build_decision_payload(
        record_id="X",
        outcome="approved",
        reasons=["zebra", "alpha"],
        decided_by="o",
        decided_at=FIXED,
        document_hashes=[],
    )
    assert payload["reasons"] == ["alpha", "zebra"]


def test_devanagari_survives_as_utf8_not_escaped():
    """ensure_ascii=False matters — escaped Devanagari would hash differently."""
    raw = canonicalize({"caste": "महादेव कोळी"})
    assert "महादेव".encode("utf-8") in raw
    assert b"\\u" not in raw


def test_floats_are_rejected():
    with pytest.raises(ValueError, match="float"):
        canonicalize({"confidence": 0.94})


def test_no_personal_data_in_payload():
    """The whole privacy argument rests on this."""
    blob = canonicalize(PAYLOAD).decode("utf-8").lower()
    for forbidden in ("sunita", "kokare", "koli", "महादेव"):
        assert forbidden.lower() not in blob


def test_hash_is_order_independent():
    reordered = build_decision_payload(
        record_id="TVC-2026-000117",
        outcome="approved",
        reasons=["documents_verified", "affinity_established"],
        decided_by="officer:SCC-PUNE-014",
        decided_at=FIXED,
        document_hashes=[
            {"doc_id": "d1", "sha256": "a" * 64, "cid": "bafy1"},
            {"doc_id": "d2", "sha256": "b" * 64, "cid": "bafy2"},
        ],
    )
    assert payload_hash(reordered) == payload_hash(PAYLOAD)


def test_golden_hash():
    assert payload_hash(PAYLOAD) == EXPECTED
