/* The verification cockpit.
 *
 * Day 1 state: everything the backend returns, rendered plainly, so the data
 * shape is proven and the demo path is walkable. Days 6–7 turn this into the
 * split-pane hero screen — document viewer with bbox overlays on the left,
 * click-through provenance on the right. The API surface it needs is already
 * here; only presentation changes.
 */
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth";
import DocumentUpload from "../components/DocumentUpload";
import type { CaseDetail, PriorApplication } from "../types";

function confidenceChip(c: number) {
  const band = c >= 0.85 ? "low" : c >= 0.7 ? "medium" : "high";
  return <span className={`chip ${band}`}>{(c * 100).toFixed(0)}%</span>;
}

export default function CockpitPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { officer } = useAuth();
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [history, setHistory] = useState<PriorApplication[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!caseId) return;
    try {
      const [d, h] = await Promise.all([api.getCase(caseId), api.familyHistory(caseId)]);
      setDetail(d);
      setHistory(h);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [caseId]);

  useEffect(() => {
    load();
  }, [load]);

  const act = async (label: string, fn: () => Promise<unknown>) => {
    setBusy(label);
    setError(null);
    try {
      await fn();
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  if (error && !detail) return <div className="error">{error}</div>;
  if (!detail) return <div className="loading">Loading case…</div>;

  const run = detail.latest_run;

  return (
    <>
      <Link to="/queue">← Work queue</Link>
      <h1 style={{ marginTop: 12 }}>{detail.applicant_name}</h1>
      <p className="page-intro">
        <span className="mono">{detail.ref_no}</span> · {detail.claimed_caste ?? "—"} ·{" "}
        {detail.division ?? "—"} · {detail.status.replace(/_/g, " ")}
      </p>

      {error && <div className="error">{error}</div>}

      <div className="card">
        <h2>Actions</h2>
        <div className="btn-row">
          <button
            className="btn"
            disabled={!!busy || detail.documents.length === 0}
            onClick={() => act("verify", () => api.startVerification(detail.id))}
          >
            {busy === "verify" ? "Submitting…" : "Run verification"}
          </button>
          <button
            className="btn"
            disabled={!!busy || !run}
            onClick={() => act("sync", () => api.syncVerification(detail.id))}
          >
            {busy === "sync" ? "Syncing…" : "Sync results"}
          </button>
          <button
            className="btn primary"
            disabled={!!busy || !!detail.decision || !run || run.status !== "completed"}
            onClick={() =>
              act("decide", () =>
                api.decide(detail.id, {
                  outcome: "rejected",
                  reasons: ["document_tampering", "affinity_not_established"],
                  // The signed-in officer, so the ledger and audit trail carry
                  // a real name rather than a placeholder.
                  decided_by: officer?.officer_id ?? "officer:unknown",
                }),
              )
            }
          >
            {busy === "decide" ? "Recording…" : "Record decision"}
          </button>
        </div>
      </div>

      {run?.risk_factors && (
        <div className="card">
          <h2>
            Risk assessment{" "}
            <span className={`chip ${run.risk_band ?? "neutral"}`}>
              {run.risk_band} · {run.risk_score}
            </span>
          </h2>
          {run.risk_factors.map((f) => (
            <p key={f.factor} style={{ marginBottom: 10 }}>
              <strong>
                {f.factor.replace(/_/g, " ")} (+{f.weight})
              </strong>
              <br />
              {f.explanation}
            </p>
          ))}
        </div>
      )}

      <div className="card">
        <h2>Add documents</h2>
        <p style={{ color: "var(--grey)", marginTop: -6 }}>
          Each file is hashed and pinned to IPFS as it uploads. The hash is what later
          goes to the ledger — the document itself never does.
        </p>
        <DocumentUpload caseId={detail.id} onUploaded={load} />
      </div>

      <div className="card">
        <h2>Documents ({detail.documents.length})</h2>
        {detail.documents.length === 0 ? (
          <div className="placeholder">
            Nothing uploaded yet. Use the box above.
          </div>
        ) : (
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>File</th>
                  <th>Detected</th>
                  <th>Nature</th>
                  <th>SHA-256</th>
                  <th>IPFS CID</th>
                </tr>
              </thead>
              <tbody>
                {detail.documents.map((d) => {
                  const ex = run?.extractions.find((e) => e.document_id === d.id);
                  return (
                    <tr key={d.id}>
                      <td>{d.filename}</td>
                      <td>{ex?.detected_type ?? "—"}</td>
                      <td>
                        {ex?.nature ? (
                          <span
                            className={`chip ${ex.nature === "handwritten" ? "medium" : "neutral"}`}
                          >
                            {ex.nature}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="mono" title={d.sha256}>
                        {d.sha256.slice(0, 12)}…
                      </td>
                      <td className="mono">
                        {d.cid ? (
                          <a href={d.gateway_url ?? "#"} target="_blank" rel="noreferrer">
                            {d.cid.slice(0, 16)}…
                          </a>
                        ) : (
                          <span className="btn-row">
                            <span className="chip high">unpinned</span>
                            <button
                              className="link-btn"
                              disabled={!!busy}
                              onClick={() =>
                                act("repin", () => api.repin(detail.id, d.id))
                              }
                            >
                              Retry pin
                            </button>
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {run && run.extractions.length > 0 && (
        <div className="card">
          <h2>Extracted fields</h2>
          <p style={{ color: "var(--grey)", marginTop: -6 }}>
            Every field carries a confidence score and page coordinates. Days 6–7 wire
            these to click-through highlighting on the document image.
          </p>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Field</th>
                  <th>Value</th>
                  <th>Confidence</th>
                  <th>Locatable</th>
                </tr>
              </thead>
              <tbody>
                {run.extractions.flatMap((ex) => {
                  const doc = detail.documents.find((d) => d.id === ex.document_id);
                  return ex.fields.map((f) => (
                    <tr key={f.id}>
                      <td>{doc?.filename ?? ex.document_id}</td>
                      <td className="mono">{f.name}</td>
                      <td>{f.value}</td>
                      <td>{confidenceChip(f.confidence)}</td>
                      <td className="mono">{f.bbox ? `p${f.page}` : "—"}</td>
                    </tr>
                  ));
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {run && run.discrepancies.length > 0 && (
        <div className="card">
          <h2>Discrepancies against government records</h2>
          {run.discrepancies.map((d) => (
            <div key={d.id} style={{ marginBottom: 16 }}>
              <div>
                <span className={`chip ${d.severity}`}>{d.severity}</span>{" "}
                <strong>{d.field.replace(/_/g, " ")}</strong>{" "}
                <span style={{ color: "var(--grey)" }}>· {d.source}</span>
              </div>
              <div className="mono" style={{ margin: "6px 0" }}>
                submitted: {d.extracted} &nbsp;|&nbsp; on record: {d.reference ?? "not found"}
              </div>
              <div style={{ color: "var(--ink-soft)" }}>{d.explanation}</div>
            </div>
          ))}
        </div>
      )}

      {run && run.findings.length > 0 && (
        <div className="card">
          <h2>Forensic findings</h2>
          {run.findings.map((f) => (
            <div key={f.id} style={{ marginBottom: 16 }}>
              <div>
                <span className={`chip ${f.severity}`}>{f.severity}</span>{" "}
                <strong>{f.type.replace(/_/g, " ")}</strong>
              </div>
              <div style={{ color: "var(--ink-soft)", marginTop: 6 }}>{f.explanation}</div>
            </div>
          ))}
        </div>
      )}

      {history.length > 0 && (
        <div className="card">
          <h2>Family history</h2>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Name on file</th>
                  <th>Outcome</th>
                  <th>Decided</th>
                  <th>Ground</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id}>
                    <td className="mono">{h.ref_no}</td>
                    <td>{h.applicant_name}</td>
                    <td>
                      <span className={`chip ${h.outcome === "rejected" ? "high" : "low"}`}>
                        {h.outcome}
                      </span>
                    </td>
                    <td className="mono">{h.decided_on?.slice(0, 10) ?? "—"}</td>
                    <td style={{ maxWidth: 420 }}>{h.ground ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {detail.decision && (
        <div className="card">
          <h2>Decision</h2>
          <p>
            <span
              className={`chip ${detail.decision.outcome === "rejected" ? "high" : "low"}`}
            >
              {detail.decision.outcome}
            </span>{" "}
            by <strong>{detail.decision.decided_by}</strong> on{" "}
            {detail.decision.decided_at.slice(0, 19).replace("T", " ")} UTC
          </p>
          <p className="mono" style={{ wordBreak: "break-all" }}>
            {detail.decision.payload_hash}
          </p>
          {detail.decision.anchor ? (
            <p>
              Anchored — tx{" "}
              <span className="mono">{detail.decision.anchor.tx_id.slice(0, 24)}…</span> in
              block <span className="mono">{detail.decision.anchor.block_number}</span> on{" "}
              <span className="mono">{detail.decision.anchor.channel}</span>
            </p>
          ) : (
            <div className="btn-row">
              <span className="chip high">not anchored</span>
              <button
                className="btn"
                disabled={!!busy}
                onClick={() => act("anchor", () => api.retryAnchor(detail.id))}
              >
                Retry anchor
              </button>
            </div>
          )}
        </div>
      )}
    </>
  );
}
