import { apiFetch, setAccessToken } from "@/lib/api";
import type { TokenResponse, User } from "@/types";

export const authService = {
  /** Login: grava o access token em memória; o refresh token vai em cookie HttpOnly. */
  async login(email: string, password: string): Promise<TokenResponse> {
    const data = await apiFetch<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setAccessToken(data.access_token);
    return data;
  },

  /** Renova a sessão a partir do cookie de refresh. */
  async refresh(): Promise<TokenResponse> {
    const data = await apiFetch<TokenResponse>("/auth/refresh", { method: "POST" });
    setAccessToken(data.access_token);
    return data;
  },

  /** Revoga o refresh token no backend e limpa o token em memória. */
  async logout(): Promise<void> {
    try {
      await apiFetch<void>("/auth/logout", { method: "POST" });
    } finally {
      setAccessToken(null);
    }
  },

  async me(): Promise<User> {
    return apiFetch<User>("/auth/me");
  },
};
