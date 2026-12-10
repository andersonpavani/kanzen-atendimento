import { apiFetch } from "@/lib/api";
import type { CommentInput, Page, TicketComment } from "@/types";

function buildQuery(params: object): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    query.set(key, String(value));
  }
  const qs = query.toString();
  return qs ? `?${qs}` : "";
}

export const commentsService = {
  async list(
    ticketId: string,
    params: { page?: number; limit?: number } = {},
  ): Promise<Page<TicketComment>> {
    return apiFetch<Page<TicketComment>>(`/tickets/${ticketId}/comments${buildQuery(params)}`);
  },

  async create(ticketId: string, input: CommentInput): Promise<TicketComment> {
    return apiFetch<TicketComment>(`/tickets/${ticketId}/comments`, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async update(commentId: string, input: CommentInput): Promise<TicketComment> {
    return apiFetch<TicketComment>(`/comments/${commentId}`, {
      method: "PUT",
      body: JSON.stringify(input),
    });
  },

  async remove(commentId: string): Promise<void> {
    return apiFetch<void>(`/comments/${commentId}`, { method: "DELETE" });
  },
};
