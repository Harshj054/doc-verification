import type {
  AuditEvent,
  CaseDetail,
  CaseSummary,
  Decision,
  Document,
  Health,
  LoginResult,
  Officer,
  PriorApplication,
  PublicVerifyResult,
  VerificationRun,
} from "../types";

const BASE = "/api";

let authToken: string | null = null;

/** Set by the auth provider. Kept out of React state so plain fetches can use it. */
export function setAuthToken(token: string | null) {
  authToken = token;
}

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // FormData sets its own multipart boundary — never override its content type.
  const headers: Record<string, string> = init?.body instanceof FormData
    ? {}
    : { "Content-Type": "application/json" };
  if (authToken) headers.Authorization = `Bearer ${authToken}`;

  const resp = await fetch(`${BASE}${path}`, { ...init, headers });

  if (!resp.ok) {
    // FastAPI puts the useful part in `detail`. Surface it rather than "500".
    let message = resp.statusText;
    try {
      const body = await resp.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail)) message = body.detail.map((d: never) => JSON.stringify(d)).join("; ");
    } catch {
      /* non-JSON error body — keep statusText */
    }
    throw new ApiError(resp.status, message);
  }

  if (resp.status === 204) return undefined as T;
  return resp.json() as Promise<T>;
}

export const api = {
  health: () => request<Health>("/health"),

  login: (email: string, password: string) =>
    request<LoginResult>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<Officer>("/auth/me"),

  listCases: (params?: { status?: string; band?: string }) => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.band) q.set("band", params.band);
    const qs = q.toString();
    return request<CaseSummary[]>(`/cases${qs ? `?${qs}` : ""}`);
  },

  getCase: (id: string) => request<CaseDetail>(`/cases/${id}`),

  createCase: (body: {
    ref_no: string;
    applicant_name: string;
    claimed_caste?: string;
    division?: string;
    family?: { role: string; name: string }[];
  }) => request<CaseDetail>("/cases", { method: "POST", body: JSON.stringify(body) }),

  familyHistory: (id: string) => request<PriorApplication[]>(`/cases/${id}/history`),

  uploadDocument: (caseId: string, file: File, declaredType?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (declaredType) form.append("declared_type", declaredType);
    return request<Document>(`/cases/${caseId}/documents`, { method: "POST", body: form });
  },

  repin: (caseId: string, docId: string) =>
    request<Document>(`/cases/${caseId}/documents/${docId}/repin`, { method: "POST" }),

  startVerification: (caseId: string) =>
    request<VerificationRun>(`/cases/${caseId}/verification`, { method: "POST" }),

  syncVerification: (caseId: string) =>
    request<VerificationRun>(`/cases/${caseId}/verification/sync`, { method: "POST" }),

  decide: (
    caseId: string,
    body: { outcome: string; reasons: string[]; note?: string; decided_by: string },
  ) => request<Decision>(`/cases/${caseId}/decision`, { method: "POST", body: JSON.stringify(body) }),

  retryAnchor: (caseId: string) =>
    request<Decision>(`/cases/${caseId}/decision/anchor`, { method: "POST" }),

  publicVerify: (payloadHash: string) =>
    request<PublicVerifyResult>(`/verify?payload_hash_q=${encodeURIComponent(payloadHash)}`),

  audit: (caseId?: string) =>
    request<AuditEvent[]>(`/audit${caseId ? `?case_id=${caseId}` : ""}`),
};

export { ApiError };
