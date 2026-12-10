/**
 * Camada centralizada de comunicação com a API.
 *
 * - Access token mantido SOMENTE em memória (nunca em localStorage).
 * - Refresh token vive em cookie HttpOnly definido pelo backend.
 * - Em 401, tenta renovar a sessão uma única vez e repete a requisição.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export function getApiBase(): string {
  return API_BASE;
}

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

let accessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;
let onSessionExpired: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

/** Registrado pelo AuthProvider para tratar expiração definitiva da sessão. */
export function setOnSessionExpired(handler: (() => void) | null): void {
  onSessionExpired = handler;
}

/** Limpa o token local e notifica o AuthProvider (sessão inválida). */
export function announceSessionExpired(): void {
  accessToken = null;
  onSessionExpired?.();
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
    public readonly details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function extractMessage(data: unknown, status: number): string {
  if (data && typeof data === "object" && "detail" in data) {
    const detail = (data as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) =>
          item && typeof item === "object" && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : JSON.stringify(item),
        )
        .join("; ");
    }
  }
  return `Erro ${status}`;
}

/** Renova a sessão (single-flight por aba e coordenação entre abas). */
export async function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;

  const run = async (): Promise<string | null> => {
    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) return null;
      const data = (await response.json()) as { access_token: string };
      accessToken = data.access_token;
      return accessToken;
    } catch {
      return null;
    }
  };

  refreshPromise = (async () => {
    try {
      // Web Locks evita que duas abas renovem o mesmo refresh token ao mesmo
      // tempo (a rotação no backend revoga o token anterior).
      const locks =
        typeof navigator !== "undefined"
          ? (
              navigator as Navigator & {
                locks?: {
                  request<T>(name: string, callback: () => Promise<T>): Promise<T>;
                };
              }
            ).locks
          : undefined;
      if (locks) {
        return await locks.request("kanzen-auth-refresh", run);
      }
      return await run();
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  allowRefresh = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (options.body !== undefined && options.body !== null) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  // Sessão expirada: renova uma vez e repete a requisição original.
  if (response.status === 401 && !path.startsWith("/auth/")) {
    if (allowRefresh) {
      const renewed = await refreshAccessToken();
      if (renewed) {
        return apiFetch<T>(path, options, false);
      }
    }
    announceSessionExpired();
    throw new ApiError(401, "Sessão expirada. Faça login novamente.");
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const data: unknown = await response.json().catch(() => null);
  const message = extractMessage(data, response.status);

  // Usuário desativado durante a sessão: encerra o estado local e volta ao login.
  if (response.status === 403 && /inativ/i.test(message)) {
    announceSessionExpired();
  }

  if (!response.ok) {
    throw new ApiError(response.status, message, data);
  }
  return data as T;
}
