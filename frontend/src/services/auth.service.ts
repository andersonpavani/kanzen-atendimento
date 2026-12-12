import { ApiError, apiFetch, refreshAccessToken, setAccessToken } from "@/lib/api";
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

  /**
   * Renova a sessão a partir do cookie de refresh.
   *
   * Usa o mesmo mecanismo single-flight/Web Locks das renovações por 401 para
   * que o bootstrap do React em StrictMode (efeito executado duas vezes) e
   * múltiplas abas não apresentem o mesmo refresh token ao backend — a rotação
   * com detecção de reuso revogaria todas as sessões.
   */
  async refresh(): Promise<TokenResponse> {
    const accessToken = await refreshAccessToken();
    if (!accessToken) {
      throw new ApiError(401, "Sessão não iniciada.");
    }
    const user = await this.me();
    return { access_token: accessToken, token_type: "bearer", user };
  },

  /** Revoga o refresh token no backend e limpa o token em memória. */
  async logout(): Promise<void> {
    try {
      await apiFetch<void>("/auth/logout", { method: "POST" });
    } finally {
      setAccessToken(null);
    }
  },

  /** Troca a senha do próprio usuário autenticado. */
  async changePassword(input: {
    current_password: string;
    new_password: string;
  }): Promise<void> {
    return apiFetch<void>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async me(): Promise<User> {
    return apiFetch<User>("/auth/me");
  },
};
