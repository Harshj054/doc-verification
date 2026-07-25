// Mirrors backend/app/schemas.py. Keep the two in sync by hand for now —
// generating from the OpenAPI schema is a day-9 nicety, not a day-1 necessity.

export type CaseStatus =
  | "draft"
  | "documents_uploaded"
  | "verification_running"
  | "awaiting_officer"
  | "decided"
  | "anchored";

export type Severity = "low" | "medium" | "high";
export type Outcome = "approved" | "rejected" | "referred";

export interface Person {
  id: string;
  role: string;
  name: string;
}

export interface Document {
  id: string;
  filename: string;
  mime: string;
  size_bytes: number;
  sha256: string;
  cid: string | null;
  declared_type: string | null;
  uploaded_at: string;
  gateway_url: string | null;
}

export interface ExtractedField {
  id: string;
  name: string;
  value: string;
  confidence: number;
  page: number;
  bbox: [number, number, number, number] | null;
}

export interface Extraction {
  id: string;
  document_id: string;
  detected_type: string | null;
  script: string | null;
  nature: string | null;
  fields: ExtractedField[];
}

export interface Discrepancy {
  id: string;
  document_id: string;
  field: string;
  extracted: string;
  reference: string | null;
  source: string;
  severity: Severity;
  explanation: string;
}

export interface ForensicFinding {
  id: string;
  document_id: string;
  type: string;
  severity: Severity;
  explanation: string;
  heatmap_url: string | null;
}

export interface RiskFactor {
  factor: string;
  weight: number;
  explanation: string;
}

export interface VerificationRun {
  id: string;
  external_run_id: string;
  status: "queued" | "running" | "completed" | "failed";
  engine_version: string | null;
  submitted_at: string;
  completed_at: string | null;
  error: string | null;
  risk_score: number | null;
  risk_band: Severity | null;
  risk_factors: RiskFactor[] | null;
  extractions: Extraction[];
  discrepancies: Discrepancy[];
  findings: ForensicFinding[];
}

export interface LedgerAnchor {
  id: string;
  tx_id: string;
  block_number: number | null;
  channel: string | null;
  chaincode: string | null;
  anchored_at: string;
}

export interface Decision {
  id: string;
  outcome: Outcome;
  reasons: string[];
  note: string | null;
  decided_by: string;
  decided_at: string;
  payload_hash: string;
  anchor: LedgerAnchor | null;
}

export interface CaseSummary {
  id: string;
  ref_no: string;
  applicant_name: string;
  claimed_caste: string | null;
  division: string | null;
  status: CaseStatus;
  created_at: string;
  document_count: number;
  risk_score: number | null;
  risk_band: Severity | null;
  open_high_severity: number;
}

export interface CaseDetail {
  id: string;
  ref_no: string;
  applicant_name: string;
  claimed_caste: string | null;
  division: string | null;
  status: CaseStatus;
  created_at: string;
  persons: Person[];
  documents: Document[];
  latest_run: VerificationRun | null;
  decision: Decision | null;
}

export interface PriorApplication {
  id: string;
  ref_no: string;
  applicant_name: string;
  claimed_caste: string | null;
  division: string | null;
  outcome: string;
  decided_on: string | null;
  ground: string | null;
}

export interface AuditEvent {
  id: string;
  application_id: string | null;
  actor: string;
  action: string;
  detail: Record<string, unknown> | null;
  created_at: string;
}

export interface PublicVerifyResult {
  payload_hash: string;
  found_on_ledger: boolean;
  matches_local_record: boolean;
  record_id: string | null;
  outcome: string | null;
  decided_at: string | null;
  tx_id: string | null;
  block_number: number | null;
  anchored_at: string | null;
  message: string;
}

export interface Officer {
  email: string;
  name: string;
  designation: string;
  officer_id: string;
}

export interface LoginResult {
  token: string;
  officer: Officer;
}

export interface Health {
  api: { ok: boolean };
  ipfs: { ok: boolean; peer_id?: string; error?: string };
  chain: { ok: boolean; anchored?: number; error?: string };
  verification: { ok: boolean; runs?: number; error?: string };
}
