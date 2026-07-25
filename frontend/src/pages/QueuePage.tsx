import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { CaseSummary, Severity } from "../types";

const STATUS_LABEL: Record<string, string> = {
  draft: "Draft",
  documents_uploaded: "Documents uploaded",
  verification_running: "Verification running",
  awaiting_officer: "Awaiting officer",
  decided: "Decided",
  anchored: "Anchored",
};

function RiskChip({ score, band }: { score: number | null; band: Severity | null }) {
  if (score === null || band === null) return <span className="chip neutral">not run</span>;
  return (
    <span className={`chip ${band}`}>
      {band} · {score}
    </span>
  );
}

export default function QueuePage() {
  const navigate = useNavigate();
  const [cases, setCases] = useState<CaseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listCases()
      .then(setCases)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="error">Could not load cases: {error}</div>;
  if (!cases) return <div className="loading">Loading cases…</div>;

  return (
    <>
      <div
        style={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 20,
        }}
      >
        <div>
          <h1>Work queue</h1>
          <p className="page-intro">
            Cases awaiting scrutiny, highest risk first. Risk is computed by the
            verification engine from document forensics, record discrepancies and family
            history.
          </p>
        </div>
        <Link to="/cases/new" className="btn primary" style={{ flex: "none" }}>
          + New application
        </Link>
      </div>

      {cases.length === 0 ? (
        <div className="placeholder">
          No cases yet. <Link to="/cases/new">Create the first application</Link>, or seed
          the demo case with <code>python -m app.initdb</code> from <code>backend/</code>.
        </div>
      ) : (
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Applicant</th>
                <th>Claimed caste</th>
                <th>Division</th>
                <th>Docs</th>
                <th>Risk</th>
                <th>High-severity</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {[...cases]
                .sort((a, b) => (b.risk_score ?? -1) - (a.risk_score ?? -1))
                .map((c) => (
                  <tr
                    key={c.id}
                    className="clickable"
                    onClick={() => navigate(`/cases/${c.id}`)}
                  >
                    <td className="mono">{c.ref_no}</td>
                    <td>{c.applicant_name}</td>
                    <td>{c.claimed_caste ?? "—"}</td>
                    <td>{c.division ?? "—"}</td>
                    <td className="mono">{c.document_count}</td>
                    <td>
                      <RiskChip score={c.risk_score} band={c.risk_band} />
                    </td>
                    <td className="mono">
                      {c.open_high_severity > 0 ? (
                        <span className="chip high">{c.open_high_severity}</span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>{STATUS_LABEL[c.status] ?? c.status}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
