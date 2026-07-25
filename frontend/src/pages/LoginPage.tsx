import { useState } from "react";
import { useNavigate } from "react-router-dom";
import Guilloche from "../components/Guilloche";
import { useAuth } from "../auth";

export default function LoginPage() {
  const { signIn } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [reveal, setReveal] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
      navigate("/queue", { replace: true });
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <div className="login">
      {/* Security-printed side — the identity, on engraved ground. */}
      <aside className="login-seal">
        <Guilloche className="login-guilloche" />

        <div className="login-seal-body">
          <p className="login-eyebrow">
            <span className="mr">महाराष्ट्र शासन · आदिवासी विकास विभाग</span>
            <span className="en">Government of Maharashtra</span>
          </p>

          <h1 className="login-institute">Tribal Research and Training Institute</h1>

          <p className="login-institute-mr">आदिवासी संशोधन व प्रशिक्षण संस्था, पुणे</p>

          <hr className="login-rule" />

          <p className="login-purpose">
            Caste Validity Certificate
            <br />
            Verification System
          </p>
        </div>

        <p className="login-ref">TRTI/2026/IT/Desk-1</p>
      </aside>

      {/* Paper side — the form. */}
      <main className="login-form-side">
        <div className="login-form-inner">
          <h2 className="login-heading">Officer sign-in</h2>
          <p className="login-sub">
            Every action you take is recorded against your name in the case audit trail.
          </p>

          <form onSubmit={submit} noValidate>
            <div className="field">
              <label htmlFor="email">Departmental email</label>
              <input
                id="email"
                type="text"
                inputMode="email"
                autoComplete="username"
                autoFocus
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="officer@officer.com"
              />
            </div>

            <div className="field">
              <label htmlFor="password">Password</label>
              <div className="login-password">
                <input
                  id="password"
                  type={reveal ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="login-reveal"
                  onClick={() => setReveal((r) => !r)}
                  aria-label={reveal ? "Hide password" : "Show password"}
                >
                  {reveal ? "Hide" : "Show"}
                </button>
              </div>
            </div>

            {error && (
              <p className="login-error" role="alert">
                {error}
              </p>
            )}

            <button
              className="login-submit"
              disabled={busy || !email.trim() || !password}
            >
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div className="login-demo">
            <p className="login-demo-title">Prototype account</p>
            <dl>
              <dt>Email</dt>
              <dd>officer@officer.com</dd>
              <dt>Password</dt>
              <dd>Virtual%09</dd>
            </dl>
            <p className="login-demo-note">
              One account, no roles. Role-based access, multi-factor and departmental
              single sign-on are named in the tender and are out of scope for this
              prototype.
            </p>
          </div>

          <p className="login-public">
            Holding a certificate and want to check it?{" "}
            <a href="/verify">Verify it without signing in.</a>
          </p>
        </div>
      </main>
    </div>
  );
}
