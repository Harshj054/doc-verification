"""End-to-end smoke test for the golden path.

    python scripts/smoke_test.py

Walks one case through every stage the demo touches and asserts on each:
upload -> IPFS pin -> verification -> officer decision -> ledger anchor ->
public QR verification.

Run this before every rehearsal. If it passes, the demo path works.
"""

from __future__ import annotations

import io
import sys
import time
import uuid

import httpx

BASE = "http://127.0.0.1:8000/api"

# Filenames matter: the verification stub keys its canned narrative off them.
DOCUMENTS = [
    ("own_caste_certificate_2019.png", "caste_certificate"),
    ("father_caste_certificate_1994.png", "caste_certificate"),
    ("grandfather_school_record_1968.png", "school_leaving_record"),
]

# A valid 1x1 PNG. Real scans arrive at upload time; the pipeline that reads
# them is teammate B's, so byte content is irrelevant to this test — we only
# need something that passes the MIME check and hashes deterministically.
PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360606060000000050001a5f64540"
    "0000000049454e44ae426082"
)

PASS, FAIL = "  [ok]", "  [FAIL]"
failures: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"{PASS if condition else FAIL} {label}{f' — {detail}' if detail else ''}")
    if not condition:
        failures.append(label)


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=60.0)

    print("\n1. health")
    health = client.get("/health").json()
    for dep in ("api", "ipfs", "chain", "verification"):
        check(f"{dep} reachable", health[dep]["ok"], health[dep].get("error", ""))
    if failures:
        print("\nDependencies are down — start the stack with `docker compose up -d`.")
        return 1

    print("\n2. create case")
    ref = f"TVC-SMOKE-{uuid.uuid4().hex[:8].upper()}"
    resp = client.post(
        "/cases",
        json={
            "ref_no": ref,
            "applicant_name": "Sunita Ramesh Kokare",
            "claimed_caste": "Mahadev Koli",
            "division": "Pune",
            "family": [
                {"role": "applicant", "name": "Sunita Ramesh Kokare"},
                {"role": "father", "name": "Ramesh Dattatray Kokare"},
                {"role": "grandfather", "name": "Dattatray Ganpat Kokare"},
            ],
        },
    )
    check("case created", resp.status_code == 201, f"HTTP {resp.status_code}")
    case = resp.json()
    case_id = case["id"]
    check("family recorded", len(case["persons"]) == 3, f"{len(case['persons'])} persons")

    print("\n3. upload documents (hash + IPFS pin)")
    for filename, declared in DOCUMENTS:
        r = client.post(
            f"/cases/{case_id}/documents",
            files={"file": (filename, io.BytesIO(PNG_1PX), "image/png")},
            data={"declared_type": declared},
        )
        if r.status_code != 201:
            check(f"upload {filename}", False, f"HTTP {r.status_code}: {r.text[:120]}")
            continue
        doc = r.json()
        check(
            f"upload {filename}",
            bool(doc["sha256"]) and bool(doc["cid"]),
            f"cid={doc['cid'][:20] if doc['cid'] else 'NONE'}...",
        )

    print("\n4. family history lookup")
    history = client.get(f"/cases/{case_id}/history").json()
    kokre = [h for h in history if "Kokre" in h["applicant_name"] or "Kokare" in h["applicant_name"]]
    check("prior family applications found", len(kokre) >= 1, f"{len(kokre)} matched")
    rejected = [h for h in kokre if h["outcome"] == "rejected"]
    check("prior REJECTION surfaced", len(rejected) >= 1,
          rejected[0]["ref_no"] if rejected else "none found")

    print("\n5. verification run")
    r = client.post(f"/cases/{case_id}/verification")
    check("run submitted", r.status_code == 202, f"HTTP {r.status_code}: {r.text[:120]}")

    run = None
    for _ in range(10):
        run = client.post(f"/cases/{case_id}/verification/sync").json()
        if run["status"] in ("completed", "failed"):
            break
        time.sleep(1)

    check("run completed", run and run["status"] == "completed", run["status"] if run else "no run")
    check("extractions persisted", len(run["extractions"]) == 3, f"{len(run['extractions'])} docs")
    check("discrepancies persisted", len(run["discrepancies"]) >= 2,
          f"{len(run['discrepancies'])} found")
    check("forensic finding persisted", len(run["findings"]) >= 1, f"{len(run['findings'])} found")
    check("risk scored", run["risk_score"] is not None,
          f"score={run['risk_score']} band={run['risk_band']}")

    handwritten = [e for e in run["extractions"] if e["nature"] == "handwritten"]
    check("handwritten document identified", len(handwritten) == 1)
    if handwritten:
        low_conf = [f for f in handwritten[0]["fields"] if f["confidence"] < 0.7]
        check("low-confidence fields flagged on handwritten doc", len(low_conf) >= 1,
              f"{len(low_conf)} below 0.70")

    bboxes = [f for e in run["extractions"] for f in e["fields"] if f["bbox"]]
    check("field provenance (bbox) present", len(bboxes) >= 5, f"{len(bboxes)} fields locatable")

    print("\n6. officer decision + ledger anchor")
    r = client.post(
        f"/cases/{case_id}/decision",
        json={
            "outcome": "rejected",
            "reasons": ["document_tampering", "affinity_not_established"],
            "note": "Smoke test decision.",
            "decided_by": "officer:SMOKE-TEST",
        },
    )
    check("decision recorded", r.status_code == 201, f"HTTP {r.status_code}: {r.text[:160]}")
    decision = r.json()
    phash = decision["payload_hash"]
    check("payload hashed", phash.startswith("sha256:"), phash[:24] + "...")
    check("anchored on ledger", decision["anchor"] is not None,
          decision["anchor"]["tx_id"][:20] + "..." if decision["anchor"] else "NOT ANCHORED")

    print("\n7. privacy check — no personal data in the anchored payload")
    detail = client.get(f"/cases/{case_id}").json()
    blob = str(detail["decision"]["payload_hash"])
    # Re-fetch the canonical payload via the public verify path instead of trusting
    # the local object, so this checks what a third party could actually see.
    pub = client.get("/verify", params={"payload_hash_q": phash}).json()
    leaked = [t for t in ("Sunita", "Kokare", "Mahadev") if t.lower() in str(pub).lower()]
    check("no applicant name/caste exposed publicly", not leaked,
          f"leaked: {leaked}" if leaked else "clean")

    print("\n8. public QR verification")
    check("found on ledger", pub["found_on_ledger"] is True)
    check("local record matches hash", pub["matches_local_record"] is True)
    check("verdict is genuine", pub["message"].startswith("Genuine"), pub["message"])

    print("\n9. tamper detection — an unknown hash must not verify")
    bogus = client.get("/verify", params={"payload_hash_q": "sha256:" + "0" * 64}).json()
    check("unknown hash rejected", bogus["found_on_ledger"] is False, bogus["message"])

    print("\n10. audit trail")
    events = client.get("/audit", params={"case_id": case_id}).json()
    actions = {e["action"] for e in events}
    for required in ("case.created", "document.uploaded", "verification.completed",
                     "decision.recorded", "decision.anchored"):
        check(f"audit event: {required}", required in actions)

    print("\n" + "=" * 62)
    if failures:
        print(f"FAILED — {len(failures)} check(s):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("ALL CHECKS PASSED — the golden path works end to end.")
    print(f"Case: {ref}  ({case_id})")
    print(f"Hash: {phash}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
