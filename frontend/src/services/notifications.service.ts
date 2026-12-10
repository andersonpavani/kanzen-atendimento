import { apiFetch, getApiBase } from "@/lib/api";
import type { MarkAllReadResult, Notification, Page, UnreadCount } from "@/types";

export interface NotificationListParams {
  page?: number;
  limit?: number;
  is_read?: boolean;
}

function buildQuery(params: object): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    query.set(key, String(value));
  }
  const qs = query.toString();
  return qs ? `?${qs}` : "";
}

export const notificationsService = {
  async list(params: NotificationListParams = {}): Promise<Page<Notification>> {
    return apiFetch<Page<Notification>>(`/notifications${buildQuery(params)}`);
  },

  async unreadCount(): Promise<UnreadCount> {
    return apiFetch<UnreadCount>("/notifications/unread-count");
  },

  async markRead(notificationId: string): Promise<Notification> {
    return apiFetch<Notification>(`/notifications/${notificationId}/read`, {
      method: "POST",
    });
  },

  async markAllRead(): Promise<MarkAllReadResult> {
    return apiFetch<MarkAllReadResult>("/notifications/read-all", { method: "POST" });
  },
};

/**
 * URL do WebSocket derivada da base da API.
 * Nunca inclui token na URL (a autenticação é feita na primeira mensagem).
 */
export function notificationsWebSocketUrl(): string {
  const base = getApiBase();
  if (/^https?:\/\//i.test(base)) {
    const url = new URL(base);
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
    url.pathname = `${url.pathname.replace(/\/$/, "")}/ws/notifications`;
    return url.toString();
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const path = `${base.replace(/\/$/, "")}/ws/notifications`;
  return `${protocol}//${window.location.host}${path}`;
}
