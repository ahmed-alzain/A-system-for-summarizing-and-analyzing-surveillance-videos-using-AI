"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";

import type { UserData } from "./auth-api";
import {
  getAccessToken,
  getMe,
  login as apiLogin,
  logout as apiLogout,
  refreshToken,
  register as apiRegister,
} from "./auth-api";

// ── Types ────────────────────────────────────────────────────────────────────

type AuthState = {
  user: UserData | null;
  loading: boolean;
  initialized: boolean;
  error: string | null;
};

type AuthContextValue = AuthState & {
  login: (username: string, password: string) => Promise<void>;
  register: (data: {
    username: string;
    email: string;
    password: string;
    full_name?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
};

// ── Context ──────────────────────────────────────────────────────────────────

const AuthContext = createContext<AuthContextValue | null>(null);

// ── Provider ─────────────────────────────────────────────────────────────────

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({
    user: null,
    loading: true,
    initialized: false,
    error: null,
  });

  const fetchUser = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setState({ user: null, loading: false, initialized: true, error: null });
      return;
    }

    try {
      const user = await getMe();
      setState({ user, loading: false, initialized: true, error: null });
    } catch {
      // Token might be expired — try refresh
      const refreshed = await refreshToken();
      if (refreshed) {
        try {
          const user = await getMe();
          setState({ user, loading: false, initialized: true, error: null });
          return;
        } catch {
          // refresh failed
        }
      }
      setState({ user: null, loading: false, initialized: true, error: null });
    }
  }, []);

  // Initialize on mount
  useEffect(() => {
    fetchUser();
  }, [fetchUser]);

  const login = useCallback(async (username: string, password: string) => {
    setState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      await apiLogin(username, password);
      const user = await getMe();
      setState({ user, loading: false, initialized: true, error: null });
    } catch (err) {
      const message = err instanceof Error ? err.message : "فشل تسجيل الدخول";
      setState((prev) => ({ ...prev, loading: false, error: message }));
      throw err;
    }
  }, []);

  const register = useCallback(
    async (data: {
      username: string;
      email: string;
      password: string;
      full_name?: string;
    }) => {
      setState((prev) => ({ ...prev, loading: true, error: null }));
      try {
        await apiRegister(data);
        const user = await getMe();
        setState({ user, loading: false, initialized: true, error: null });
      } catch (err) {
        const message = err instanceof Error ? err.message : "فشل إنشاء الحساب";
        setState((prev) => ({ ...prev, loading: false, error: message }));
        throw err;
      }
    },
    [],
  );

  const logout = useCallback(async () => {
    await apiLogout();
    setState({ user: null, loading: false, initialized: true, error: null });
  }, []);

  const refresh = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true }));
    await fetchUser();
  }, [fetchUser]);

  return (
    <AuthContext.Provider
      value={{ ...state, login, register, logout, refresh }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// ── Hook ─────────────────────────────────────────────────────────────────────

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
