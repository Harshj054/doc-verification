/* Public certificate verification — what the QR code on a certificate opens.
 *
 * No login. Given a hash it answers one question: is this genuine? It reveals
 * nothing about the applicant, which is the point — anyone can check a
 * certificate they are holding without learning anything about anyone else.
 */
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { PublicVerifyResult } from "../types";

export default function VerifyPage() {
  const [params, setParams] = useSearchParams();
  const [hash, setHash] = useState(params.get("h") ?? "");
  const [result, setResult] = useState<PublicVerifyResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async (value: string) => {
    if (!value.trim()) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.publicVerify(value.trim()));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  // Deep-link support: /verify?h=sha256:... is what the QR encodes.
  useEffect(() => {
    const q = params.get("h");
    if (q) run(q);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const genuine = result?.found_on_ledger && result?.matches_local_record;

  return (
    <>
      <h1>Verify a certificate</h1>
      <p className="page-intro">
        Scan the QR code on a validity certificate, or paste its verification hash below.
        This page confirms two independent things: that the decision was anchored on the
        ledger, and that our record of it has not been altered since.
      </p>

      <div className="card">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setParams(hash ? { h: hash } : {});
            run(hash);
          }}
        >
          <div className="btn-row">
            <input
              value={hash}
              onChange={(e) => setHash(e.target.value)}
              placeholder="sha256:…"
              spellCheck={false}
              style={{
                flex: 1,
                minWidth: 320,
                padding: "9px 12px",
                border: "1px solid var(--rule-strong)",
                borderRadius: 3,
                fontFamily: "var(--mono)",
                fontSize: 13,
              }}
            />
            <button className="btn primary" disabled={busy || !hash.trim()}>
              {busy ? "Checking…" : "Verify"}
            </button>
          </div>
        </form>
      </div>

      {error && <div className="error">{error}</div>}

      {result && (
        <div
          className="card"
          style={{
            borderLeft: `4px solid ${genuine ? "var(--low)" : "var(--high)"}`,
          }}
        >
          <h2>
            <span className={`chip ${genuine ? "low" : "high"}`}>
              {genuine ? "genuine" : "not verified"}
            </span>
          </h2>
          <p style={{ fontSize: 16 }}>{result.message}</p>

          <div className="tablewrap" style={{ marginTop: 16 }}>
            <table>
              <tbody>
                <tr>
                  <th style={{ width: 220 }}>Anchored on ledger</th>
                  <td>{result.found_on_ledger ? "yes" : "no"}</td>
                </tr>
                <tr>
                  <th>Local record intact</th>
                  <td>{result.matches_local_record ? "yes" : "no"}</td>
                </tr>
                <tr>
                  <th>Certificate reference</th>
                  <td className="mono">{result.record_id ?? "—"}</td>
                </tr>
                <tr>
                  <th>Outcome</th>
                  <td>{result.outcome ?? "—"}</td>
                </tr>
                <tr>
                  <th>Decided</th>
                  <td className="mono">
                    {result.decided_at?.slice(0, 19).replace("T", " ") ?? "—"}
                  </td>
                </tr>
                <tr>
                  <th>Transaction</th>
                  <td className="mono" style={{ wordBreak: "break-all" }}>
                    {result.tx_id ?? "—"}
                  </td>
                </tr>
                <tr>
                  <th>Block</th>
                  <td className="mono">{result.block_number ?? "—"}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <p style={{ color: "var(--grey)", fontSize: 13, marginTop: 14, marginBottom: 0 }}>
            No personal data is stored on the ledger — only this hash. The applicant's
            name, caste and documents never leave the department's own systems.
          </p>
        </div>
      )}
    </>
  );
}
