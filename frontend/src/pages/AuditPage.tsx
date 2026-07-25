import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { AuditEvent } from "../types";

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .audit()
      .then(setEvents)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="error">Could not load audit trail: {error}</div>;
  if (!events) return <div className="loading">Loading audit trail…</div>;

  return (
    <>
      <h1>Audit trail</h1>
      <p className="page-intro">
        Every state change, in order. Written by the system on each action — this is the
        record an oversight review reads, and it exists independently of the ledger.
      </p>

      {events.length === 0 ? (
        <div className="placeholder">No events recorded yet.</div>
      ) : (
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>When (UTC)</th>
                <th>Actor</th>
                <th>Action</th>
                <th>Case</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {events.map((e) => (
                <tr key={e.id}>
                  <td className="mono">{e.created_at.slice(0, 19).replace("T", " ")}</td>
                  <td className="mono">{e.actor}</td>
                  <td>
                    <span
                      className={`chip ${
                        e.action.includes("failed")
                          ? "high"
                          : e.action.includes("anchored")
                            ? "low"
                            : "neutral"
                      }`}
                    >
                      {e.action}
                    </span>
                  </td>
                  <td className="mono">{e.application_id?.slice(0, 10) ?? "—"}</td>
                  <td
                    className="mono"
                    style={{ fontSize: 12, maxWidth: 460, wordBreak: "break-all" }}
                  >
                    {e.detail && Object.keys(e.detail).length > 0
                      ? JSON.stringify(e.detail)
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
