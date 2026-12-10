/**
 * Contexto de autenticação centralizado.
 *
 * - Bootstrap da sessão via refresh token (cookie HttpOnly) ao carregar a página.
 * - Access token mantido em memória (camada `lib/api`).
 * - Tratamento de sessão expirada e logout.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { setAccessToken, setOnSessionExpired } from "@/lib/api";
import { authService } from "@/services/auth.service";
import type { User } from "@/types";

type AuthStatus = "loading" | "authenticated" | "unauthenticated";

interface AuthContextValue {
  user: User | null;
  status: AuthStatus;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  /** Encerra o estado local sem chamar a API (sessão já inválida). */
  expireSession: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  const expireSession = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  // Tratamento de sessão expirada disparado pela camada de API.
  useEffect(() => {
    setOnSessionExpired(expireSession);
    return () => setOnSessionExpired(null);
  }, [expireSession]);

  // Bootstrap: tenta renovar a sessão a partir do cookie de refresh.
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await authService.refresh();
        if (!active) return;
        setUser(data.user);
        setStatus("authenticated");
      } catch {
        if (!active) return;
        setAccessToken(null);
        setUser(null);
        setStatus("unauthenticated");
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const data = await authService.login(email, password);
    setUser(data.user);
    setStatus("authenticated");
  }, []);

  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } finally {
      expireSession();
    }
  }, [expireSession]);

  const value = useMemo(
    () => ({ user, status, login, logout, expireSession }),
    [user, status, login, logout, expireSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth deve ser usado dentro de AuthProvider.");
  }
  return context;
}
