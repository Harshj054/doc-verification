import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, setAuthToken } from "./api/client";
import type { Officer } from "./types";

interface AuthState {
  officer: Officer | null;
  ready: boolean; // false until a stored token has been checked
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => void;
}

const STORAGE_KEY = "trti.session";

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [officer, setOfficer] = useState<Officer | null>(null);
  const [ready, setReady] = useState(false);

  // On boot, honour a stored token only if the server still accepts it.
  useEffect(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (!stored) {
      setReady(true);
      return;
    }
    setAuthToken(stored);
    api
      .me()
      .then(setOfficer)
      .catch(() => {
        localStorage.removeItem(STORAGE_KEY);
        setAuthToken(null);
      })
      .finally(() => setReady(true));
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    const { token, officer: who } = await api.login(email, password);
    localStorage.setItem(STORAGE_KEY, token);
    setAuthToken(token);
    setOfficer(who);
  }, []);

  const signOut = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    setAuthToken(null);
    setOfficer(null);
  }, []);

  return (
    <AuthContext.Provider value={{ officer, ready, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
