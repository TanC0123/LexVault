import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, getAuthToken, setAuthToken } from '@/lib/api';
import { selectGoldenDemoAccounts } from '@/lib/defenseConfig';
import { clearEngineTraces } from '@/lib/xray';
import type { AuthenticatedLawyer, DemoAccountSummary } from '@/types/api';

const AUTO_RESET_STORAGE_KEY = 'lexvault_auto_reset_on_reload';

interface ResetResult {
  ok: boolean;
  message: string;
}

interface AuthContextValue {
  lawyer: AuthenticatedLawyer | null;
  demoAccounts: DemoAccountSummary[];
  loading: boolean;
  switching: boolean;
  resetting: boolean;
  autoResetOnReload: boolean;
  setAutoResetOnReload: (enabled: boolean) => void;
  resetBanner: string | null;
  clearResetBanner: () => void;
  loginWithPassword: (email: string, password: string) => Promise<void>;
  switchDemoAccount: (emailOrId: { email?: string; lawyerId?: string }) => Promise<void>;
  resetDemoSandbox: (options?: { silent?: boolean }) => Promise<ResetResult>;
  logout: () => void;
  sessionEpoch: number;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function isBrowserReload(): boolean {
  try {
    const entries = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[];
    return entries.length > 0 && entries[0].type === 'reload';
  } catch {
    return false;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [lawyer, setLawyer] = useState<AuthenticatedLawyer | null>(null);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccountSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [switching, setSwitching] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetBanner, setResetBanner] = useState<string | null>(null);
  const [sessionEpoch, setSessionEpoch] = useState(0);
  const [autoResetOnReload, setAutoResetOnReloadState] = useState<boolean>(() => {
    const stored = localStorage.getItem(AUTO_RESET_STORAGE_KEY);
    return stored === null ? true : stored === 'true';
  });

  const autoResetTriggeredRef = useRef(false);

  const setAutoResetOnReload = useCallback((enabled: boolean) => {
    setAutoResetOnReloadState(enabled);
    localStorage.setItem(AUTO_RESET_STORAGE_KEY, String(enabled));
  }, []);

  const resetDemoSandbox = useCallback(
    async (options?: { silent?: boolean; bannerText?: string }): Promise<ResetResult> => {
      setResetting(true);
      try {
        let dbResetOk = false;
        try {
          await api.resetDemoSandbox();
          dbResetOk = true;
        } catch {
          dbResetOk = false;
        }
        await api.aiClearCache().catch(() => null);
        clearEngineTraces();
        setSessionEpoch((n) => n + 1);

        const message = dbResetOk
          ? (options?.bannerText ??
            '已复原至初始金标准演练数据并清空语义缓存（84 万压测底库完整保留）')
          : '已清空语义缓存与前端记录（如需激活数据库一键复原，请重启一次 Java 核心服务）';

        if (!options?.silent) {
          setResetBanner(message);
        }
        return { ok: dbResetOk, message };
      } finally {
        setResetting(false);
      }
    },
    [],
  );

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        // Trigger auto-reset at most once per page reload (StrictMode-safe: never skips setLoading(false))
        if (autoResetOnReload && isBrowserReload() && !autoResetTriggeredRef.current) {
          autoResetTriggeredRef.current = true;
          await resetDemoSandbox({
            bannerText: '页面刷新已自动复原至初始金标准演练数据（可随时安心重演）',
          });
        }

        const rawAccounts = await api.listDemoAccounts().catch(() => []);
        if (active) {
          setDemoAccounts(selectGoldenDemoAccounts(rawAccounts));
        }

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
    // Intentionally run once on mount (StrictMode double-mount safe)
    // eslint-disable-next-line react-hooks/exhaustive-deps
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

  const switchDemoAccount = useCallback(
    async (payload: { email?: string; lawyerId?: string }) => {
      setSwitching(true);
      try {
        const res = await api.demoSwitch(payload);
        setAuthToken(res.accessToken);
        setLawyer(res.lawyer);
        setSessionEpoch((n) => n + 1);
      } finally {
        setSwitching(false);
      }
    },
    [],
  );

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
        resetting,
        autoResetOnReload,
        setAutoResetOnReload,
        resetBanner,
        clearResetBanner: () => setResetBanner(null),
        loginWithPassword,
        switchDemoAccount,
        resetDemoSandbox,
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
