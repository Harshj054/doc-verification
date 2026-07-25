import { useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api/client";
import { useAuth } from "./auth";
import type { Health } from "./types";
import AuditPage from "./pages/AuditPage";
import CockpitPage from "./pages/CockpitPage";
import LoginPage from "./pages/LoginPage";
import NewCasePage from "./pages/NewCasePage";
import QueuePage from "./pages/QueuePage";
import VerifyPage from "./pages/VerifyPage";

function HealthStrip() {
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    let cancelled = false;
    const tick = () =>
      api
        .health()
        .then((h) => !cancelled && setHealth(h))
        .catch(() => !cancelled && setHealth(null));
    tick();
    const id = setInterval(tick, 15000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  const deps: [string, boolean | undefined][] = [
    ["api", health?.api.ok],
    ["ipfs", health?.ipfs.ok],
    ["chain", health?.chain.ok],
    ["ocr", health?.verification.ok],
  ];

  return (
    <div className="health" title="Dependency status — check before demoing">
      {deps.map(([name, ok]) => (
        <span key={name}>
          <i className={`dot ${ok === undefined ? "" : ok ? "ok" : "bad"}`} />
          {name}
        </span>
      ))}
    </div>
  );
}

function AppShell({ children }: { children: React.ReactNode }) {
  const { officer, signOut } = useAuth();

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          TRTI
          <small>Caste Validity Verification</small>
        </div>
        <nav>
          <NavLink to="/queue">Work queue</NavLink>
          <NavLink to="/verify">Verify certificate</NavLink>
          <NavLink to="/audit">Audit trail</NavLink>
        </nav>
        <div className="spacer" />
        <HealthStrip />
        {officer && (
          <div className="whoami">
            <span className="whoami-name">{officer.name}</span>
            <span className="whoami-role">{officer.designation}</span>
          </div>
        )}
        <button className="link-btn" onClick={signOut}>
          Sign out
        </button>
      </header>
      <main>{children}</main>
    </div>
  );
}

/** Gate for officer-only routes. The public verification page is not behind this. */
function RequireAuth({ children }: { children: React.ReactNode }) {
  const { officer, ready } = useAuth();
  const location = useLocation();

  if (!ready) return <div className="loading">Checking your session…</div>;
  if (!officer) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

export default function App() {
  const { officer, ready } = useAuth();

  return (
    <Routes>
      <Route
        path="/login"
        element={
          !ready ? (
            <div className="loading">Checking your session…</div>
          ) : officer ? (
            <Navigate to="/queue" replace />
          ) : (
            <LoginPage />
          )
        }
      />

      {/* Public: this is what the QR code on a certificate opens. */}
      <Route
        path="/verify"
        element={
          officer ? (
            <AppShell>
              <VerifyPage />
            </AppShell>
          ) : (
            <div className="shell">
              <header className="topbar">
                <div className="brand">
                  TRTI
                  <small>Certificate verification</small>
                </div>
                <div className="spacer" />
                <NavLink to="/login" className="link-btn">
                  Officer sign-in
                </NavLink>
              </header>
              <main>
                <VerifyPage />
              </main>
            </div>
          )
        }
      />

      <Route
        path="*"
        element={
          <RequireAuth>
            <AppShell>
              <Routes>
                <Route path="/" element={<Navigate to="/queue" replace />} />
                <Route path="/queue" element={<QueuePage />} />
                {/* /cases/new must precede /cases/:caseId or "new" reads as an id */}
                <Route path="/cases/new" element={<NewCasePage />} />
                <Route path="/cases/:caseId" element={<CockpitPage />} />
                <Route path="/audit" element={<AuditPage />} />
                <Route
                  path="*"
                  element={
                    <div className="empty">
                      Nothing here. <NavLink to="/queue">Back to the work queue.</NavLink>
                    </div>
                  }
                />
              </Routes>
            </AppShell>
          </RequireAuth>
        }
      />
    </Routes>
  );
}
