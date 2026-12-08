import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, getAuthToken, setAuthToken } from '@/lib/api';
import type { AuthenticatedLawyer, DemoAccountSummary } from '@/types/api';

interface AuthContextValue {
  lawyer: AuthenticatedLawyer | null;
  demoAccounts: DemoAccountSummary[];
  loading: boolean;
  switching: boolean;
  loginWithPassword: (email: string, password: string) => Promise<void>;
  switchDemoAccount: (emailOrId: { email?: string; lawyerId?: string }) => Promise<void>;
  logout: () => void;
  sessionEpoch: number;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [lawyer, setLawyer] = useState<AuthenticatedLawyer | null>(null);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccountSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [switching, setSwitching] = useState(false);
  const [sessionEpoch, setSessionEpoch] = useState(0);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const accounts = await api.listDemoAccounts().catch(() => []);
        if (active) setDemoAccounts(accounts);

        const existingToken = getAuthToken();
        if (existingToken) {
          try {
            const current = await api.me();
            if (active) setLawyer(current);
          } catch {
            setAuthToken(null);
          }
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const loginWithPassword = useCallback(async (email: string, password: string) => {
    setSwitching(true);
    try {
      const res = await api.login(email, password);
      setAuthToken(res.accessToken);
      setLawyer(res.lawyer);
      setSessionEpoch((n) => n + 1);
    } finally {
      setSwitching(false);
    }
  }, []);

  const switchDemoAccount = useCallback(async (payload: { email?: string; lawyerId?: string }) => {
    setSwitching(true);
    try {
      const res = await api.demoSwitch(payload);
      setAuthToken(res.accessToken);
      setLawyer(res.lawyer);
      setSessionEpoch((n) => n + 1);
    } finally {
      setSwitching(false);
    }
  }, []);

  const logout = useCallback(() => {
    setAuthToken(null);
    setLawyer(null);
    setSessionEpoch((n) => n + 1);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        lawyer,
        demoAccounts,
        loading,
        switching,
        loginWithPassword,
        switchDemoAccount,
        logout,
        sessionEpoch,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
