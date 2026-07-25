import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";

const ROLES = [
  { value: "applicant", label: "Applicant" },
  { value: "father", label: "Father" },
  { value: "mother", label: "Mother" },
  { value: "grandfather", label: "Grandfather" },
  { value: "other", label: "Other relative" },
];

/** Suggest the next reference in the department's format. Editable — the real
 *  number comes from the registry, this is just so the field is never blank. */
function suggestRef(): string {
  const year = new Date().getFullYear();
  const serial = String(Math.floor(Math.random() * 900000) + 100000);
  return `TVC-${year}-${serial}`;
}

interface PersonRow {
  key: number;
  role: string;
  name: string;
}

export default function NewCasePage() {
  const navigate = useNavigate();

  const [refNo, setRefNo] = useState(suggestRef);
  const [applicantName, setApplicantName] = useState("");
  const [claimedCaste, setClaimedCaste] = useState("");
  const [division, setDivision] = useState("");
  const [family, setFamily] = useState<PersonRow[]>([
    { key: 1, role: "father", name: "" },
    { key: 2, role: "grandfather", name: "" },
  ]);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const addPerson = () =>
    setFamily((f) => [...f, { key: Date.now(), role: "other", name: "" }]);

  const updatePerson = (key: number, patch: Partial<PersonRow>) =>
    setFamily((f) => f.map((p) => (p.key === key ? { ...p, ...patch } : p)));

  const removePerson = (key: number) =>
    setFamily((f) => f.filter((p) => p.key !== key));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      // The applicant is always the first family member — the linkage engine
      // matches on the whole set, so leaving them out weakens history lookup.
      const people = [
        { role: "applicant", name: applicantName.trim() },
        ...family
          .filter((p) => p.name.trim())
          .map((p) => ({ role: p.role, name: p.name.trim() })),
      ];

      const created = await api.createCase({
        ref_no: refNo.trim(),
        applicant_name: applicantName.trim(),
        claimed_caste: claimedCaste.trim() || undefined,
        division: division.trim() || undefined,
        family: people,
      });

      // Straight to the cockpit, where documents get uploaded.
      navigate(`/cases/${created.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  const canSubmit = refNo.trim().length >= 3 && applicantName.trim().length > 0;

  return (
    <>
      <Link to="/queue">← Work queue</Link>
      <h1 style={{ marginTop: 12 }}>New application</h1>
      <p className="page-intro">
        Register the applicant and the family members named on the file. Documents are
        uploaded on the next screen. Family names matter — the system matches them
        against the historical archive to surface prior applications, including ones
        filed under a different spelling.
      </p>

      {error && <div className="error">{error}</div>}

      <form onSubmit={submit}>
        <div className="card">
          <h2>Applicant</h2>

          <div className="field-row">
            <div className="field">
              <label htmlFor="ref">
                Reference number
                <span className="hint"> — as issued by the registry</span>
              </label>
              <input
                id="ref"
                className="mono"
                type="text"
                value={refNo}
                onChange={(e) => setRefNo(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="division">Division</label>
              <input
                id="division"
                type="text"
                value={division}
                onChange={(e) => setDivision(e.target.value)}
                placeholder="Pune"
              />
            </div>
          </div>

          <div className="field-row">
            <div className="field">
              <label htmlFor="name">Applicant name</label>
              <input
                id="name"
                type="text"
                value={applicantName}
                onChange={(e) => setApplicantName(e.target.value)}
                placeholder="Sunita Ramesh Kokare"
                required
              />
            </div>

            <div className="field">
              <label htmlFor="caste">
                Claimed caste / tribe
              </label>
              <input
                id="caste"
                type="text"
                value={claimedCaste}
                onChange={(e) => setClaimedCaste(e.target.value)}
                placeholder="Mahadev Koli"
              />
            </div>
          </div>
        </div>

        <div className="card">
          <h2>Family named on the file</h2>
          <p style={{ color: "var(--grey)", marginTop: -6 }}>
            Affinity claims usually rest on a father's or grandfather's record. Naming
            them here is what lets the system find those documents and any prior
            applications.
          </p>

          {family.map((p) => (
            <div className="person-row" key={p.key}>
              <select
                value={p.role}
                onChange={(e) => updatePerson(p.key, { role: e.target.value })}
                aria-label="Relationship"
              >
                {ROLES.filter((r) => r.value !== "applicant").map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={p.name}
                onChange={(e) => updatePerson(p.key, { name: e.target.value })}
                placeholder="Full name as written on their documents"
                aria-label="Name"
              />
              <button
                type="button"
                className="link-btn danger"
                onClick={() => removePerson(p.key)}
              >
                Remove
              </button>
            </div>
          ))}

          <button type="button" className="link-btn" onClick={addPerson}>
            + Add another family member
          </button>
        </div>

        <div className="btn-row">
          <button className="btn primary" disabled={!canSubmit || busy}>
            {busy ? "Creating…" : "Create and add documents"}
          </button>
          <Link to="/queue" className="btn">
            Cancel
          </Link>
        </div>
      </form>
    </>
  );
}
