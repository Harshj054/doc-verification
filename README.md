# TRTI — Caste Validity Certificate Verification (prototype)

Prototype for demonstration to the Tribal Research and Training Institute, Pune.
Walks one application end to end: upload → IPFS pin → AI verification →
officer decision → blockchain anchor → public QR verification.

> Source tender: `doc/TenderDocument.pdf` (TRTI/2026/IT/Desk-1/764).

---

## Who owns what

Three people, three lanes. Two of the three lanes meet this repo through an
HTTP contract, so nobody blocks anybody.

| Lane | Owner | Where it lives |
|---|---|---|
| Backend, frontend, IPFS upload, integration | **this repo** | `backend/`, `frontend/` |
| Hyperledger ledger | teammate A | external service — contract in `stubs/chain_stub.py` |
| OCR + document verification | teammate B | external service — contract in `stubs/verify_stub.py` |

Both external services are stubbed locally. Point the environment variables at
the real services when they exist; no code changes on our side.

---

## Running it

Requires Docker, Python 3.12+, Node 20+.

```bash
# 1. infrastructure — postgres, ipfs, and both stubs
docker compose up -d

# 2. config
cp .env.example .env

# 3. database
cd backend
pip install -e ".[dev]"
python -m app.initdb              # add --reset to wipe and reseed

# 4. api  (http://localhost:8000, docs at /docs)
python -m uvicorn app.main:app --reload --port 8000

# 5. web  (http://localhost:5173)
cd ../frontend
npm install
npm run dev
```

Then confirm the whole path works:

```bash
python scripts/smoke_test.py
```

30 assertions covering upload, hashing, IPFS pinning, verification, family
history, decision, anchoring, privacy, QR verification, tamper detection and
the audit trail. **Run this before every rehearsal.**

### Ports

| Service | Port | Notes |
|---|---|---|
| Frontend (Vite) | 5173 | proxies `/api` to the backend |
| Backend (FastAPI) | 8000 | OpenAPI docs at `/docs` |
| PostgreSQL | **5433** | not 5432 — that port is taken by another project |
| Adminer | 8081 | database browser |
| IPFS API / gateway | 5001 / 8080 | kubo, running offline |
| Chain stub | 9001 | teammate A's contract |
| Verification stub | 9002 | teammate B's contract |

---

## Signing in

| | |
|---|---|
| Email | `officer@officer.com` |
| Password | `Virtual%09` |

One officer, no roles. Credentials live in `.env` (`OFFICER_EMAIL` /
`OFFICER_PASSWORD`) and are **checked on the server** — a frontend-only check
would sit readable in the JS bundle. Sessions are HMAC-signed tokens valid for
12 hours; the signing key is `SESSION_SECRET` and any real deployment must
change it.

The signed-in officer's id is what lands in `decided_by`, on the anchored
payload, and in the audit trail — so the ledger carries a real name rather than
a placeholder.

> ⚠️ **The API itself is not gated.** Officer-only *screens* require sign-in,
> but `/api/cases`, `/api/…/documents` and the rest still answer unauthenticated
> requests, so the smoke test and your teammates' scripts keep working. That is
> a deliberate prototype trade-off, not an oversight — do not present this login
> as an access-control implementation. Adding
> `Depends(current_officer)` to the routers closes it whenever you want.

The public verification page (`/verify`) is intentionally **not** behind the
login — it is what a citizen's QR scan opens.

---

## Creating an application and uploading documents

**In the UI** — open http://localhost:5173:

1. **Work queue → “+ New application”.** Fill in the reference number (one is
   suggested), applicant name, claimed caste and division, then name the family
   members on the file. Naming the father and grandfather matters: family names
   are what the history lookup matches on, and it is how the demo surfaces the
   2021 rejection filed under a different spelling.
2. **Save → you land in the cockpit.** Drag scanned documents onto the drop zone,
   or click to pick them. Multiple files at once; the document type is guessed
   from the filename and can be corrected per file.
3. **“Upload”.** Each file is hashed (SHA-256), written to `data/uploads/`, and
   pinned to IPFS. The row shows `pinned` with the CID, or `stored, unpinned` if
   the IPFS node was unreachable — the document is safe either way and the
   Documents table offers a **Retry pin**.
4. **“Run verification” → “Sync results”**, then record a decision.

Accepted: JPEG, PNG, TIFF, WebP, PDF — up to 50 MB each. Anything else is
rejected with a 415 naming the accepted types.

**Over the API** — same thing, for scripting or for teammates:

```bash
CASE=$(curl -s -X POST localhost:8000/api/cases -H 'Content-Type: application/json' -d '{
  "ref_no": "TVC-2026-000118",
  "applicant_name": "Sunita Ramesh Kokare",
  "claimed_caste": "Mahadev Koli",
  "division": "Pune",
  "family": [
    {"role": "applicant",   "name": "Sunita Ramesh Kokare"},
    {"role": "father",      "name": "Ramesh Dattatray Kokare"},
    {"role": "grandfather", "name": "Dattatray Ganpat Kokare"}
  ]
}' | python -c "import sys,json;print(json.load(sys.stdin)['id'])")

curl -X POST localhost:8000/api/cases/$CASE/documents \
  -F "file=@father_caste_certificate_1994.png" \
  -F "declared_type=caste_certificate"
```

> **While teammate B's service is stubbed**, the canned results are keyed off
> filenames. Include `own`/`2019`, `father`/`1994`, and `grandfather`/`1968` in
> the three filenames to get the full narrative — tampered date, spelling
> discrepancy, handwritten low-confidence extraction. Any other names still
> upload and verify, you just get the generic response.

---

## Two design decisions worth defending out loud

**Only hashes go on the ledger.** The anchored payload contains the record
reference, the outcome, reason codes, the officer id, a timestamp, and document
hashes. No applicant name, no caste, no document content — see
`build_decision_payload()` in `backend/app/services/canonical.py`, and the test
that asserts it.

This resolves a real contradiction in the tender (p.7 says hash-only, p.11 says
all extracted data) the defensible way. Caste data is about as sensitive as
personal data gets, and an immutable ledger sits badly beside any erasure
obligation. Hash-only anchoring gives full tamper-evidence with none of the
exposure.

**A decision is never lost because a blockchain was down.** The decision is
recorded and hashed first; anchoring is a separate, retryable step. If the
ledger is unreachable the case is still lawfully decided and an
`decision.anchor_failed` audit event is written. `POST /decision/anchor` retries.

---

## The canonical hash

`backend/app/services/canonical.py` is load-bearing. The hash computed when a
decision is recorded must be byte-identical to the hash recomputed when someone
scans the QR months later — sorted keys, no insignificant whitespace, UTF-8
(Devanagari must survive as itself), UTC timestamps at second precision, and no
floats anywhere.

`backend/tests/test_canonical.py` pins a known payload to a known digest. **If
that test fails, do not update the expected value** — work out why the bytes
changed.

```bash
cd backend && python -m pytest -q
```

---

## Contracts for teammates

### Hyperledger (teammate A)

```
POST {CHAIN_API_BASE}/anchor          → { tx_id, block_number, channel, chaincode, timestamp }
GET  {CHAIN_API_BASE}/verify?payload_hash=sha256:…
                                       → { found, tx_id, block_number, timestamp, record_id }
```

Anchoring the same `payload_hash` twice must be idempotent. Full request shapes
in `stubs/chain_stub.py`.

### OCR / verification (teammate B)

```
POST {VERIFICATION_API_BASE}/verify   → 202 { run_id, status }
GET  {VERIFICATION_API_BASE}/runs/{run_id}
                                       → { status, documents[], discrepancies[], risk }
```

Submit-then-poll, because OCR over a bundle takes tens of seconds. We pass IPFS
gateway URLs rather than bytes. Every extracted field needs `confidence` and a
normalised `bbox` — the cockpit's click-through provenance depends on it, and
it is the single most persuasive thing in the demo. Full shapes, including a
worked example, in `stubs/verify_stub.py`.

---

## Layout

```
backend/
  app/
    models.py            SQLAlchemy — cases, documents, verification results,
                         decisions, anchors, audit
    routers/             cases · documents · verification · decisions
                         · public_verify · audit_log
    services/
      canonical.py       canonical JSON + hashing   ← load-bearing
      ipfs.py            kubo client (ours)
      chain.py           teammate A client
      verification.py    teammate B client
      audit.py
    initdb.py            create tables + seed fixtures
  tests/test_canonical.py
frontend/src/
  pages/                 QueuePage · CockpitPage · VerifyPage · AuditPage
  api/client.ts          typed fetch wrapper
  types.ts               mirrors backend schemas
stubs/                   chain_stub.py · verify_stub.py
scripts/smoke_test.py    end-to-end golden path check
```

---

## Status

Working today: case management, document upload with SHA-256 + real IPFS
pinning, verification submit/poll/persist, family-history matching across
spelling variance, officer decisions, canonical hashing, ledger anchoring with
retry, public QR verification, and the audit trail. Frontend has the work queue,
a functional cockpit, the public verify page and the audit view.

Next, in order: the verification cockpit becomes the split-pane hero screen —
document viewer with bounding-box overlays and click-through from field to
pixels. Then certificate PDF generation with an embedded QR. The API those need
already exists.

Not built, deliberately: citizen self-service portal, ingestion at 64 TB scale,
real integrations with MAHA-IT and the other three government databases, auth
beyond a role switcher, HA/DR.
