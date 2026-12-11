import { apiFetch } from "@/lib/api";
import type {
  Page,
  RelatedTicket,
  RequesterSuggestions,
  RichTextDoc,
  Ticket,
  TicketEvent,
  TicketInput,
  TicketLabel,
  TicketLocation,
  TicketMoveInput,
  TicketQuickSearchResponse,
  TicketReopenInput,
  TicketStatus,
} from "@/types";

/** Filtros combináveis da pesquisa global de atendimentos. */
export interface TicketListParams {
  page?: number;
  limit?: number;
  search?: string;
  number?: string;
  requester?: string;
  client_id?: string;
  sprint_id?: string;
  label?: TicketLabel;
  assignee_id?: string;
  status?: TicketStatus;
  location?: TicketLocation;
  created_from?: string;
  created_to?: string;
  completed_from?: string;
  completed_to?: string;
  sort?: string;
}

/** Histórico do cliente: mesmos filtros, com opção de incluir cancelados. */
export interface ClientTicketListParams extends TicketListParams {
  include_cancelled?: boolean;
}

export interface BacklogListParams {
  page?: number;
  limit?: number;
  search?: string;
  label?: TicketLabel;
  assignee_id?: string;
  created_from?: string;
  created_to?: string;
  sort?: string;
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

export const ticketsService = {
  async list(params: TicketListParams = {}): Promise<Page<Ticket>> {
    return apiFetch<Page<Ticket>>(`/tickets${buildQuery(params)}`);
  },

  /** Resultados rápidos do palette global (limite máximo de 10 no backend). */
  async quickSearch(
    term: string,
    params: { limit?: number } = {},
  ): Promise<TicketQuickSearchResponse> {
    return apiFetch<TicketQuickSearchResponse>(
      `/tickets/quick-search${buildQuery({ q: term, ...params })}`,
    );
  },

  async backlog(params: BacklogListParams = {}): Promise<Page<Ticket>> {
    return apiFetch<Page<Ticket>>(`/backlog${buildQuery(params)}`);
  },

  async get(id: string): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}`);
  },

  async create(input: TicketInput): Promise<Ticket> {
    return apiFetch<Ticket>("/tickets", { method: "POST", body: JSON.stringify(input) });
  },

  async update(id: string, input: TicketInput): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}`, { method: "PUT", body: JSON.stringify(input) });
  },

  async cancel(id: string, reason: string): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  },

  async moveToSprint(id: string, sprintId: string): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}/move-to-sprint`, {
      method: "POST",
      body: JSON.stringify({ sprint_id: sprintId }),
    });
  },

  async moveToBacklog(id: string): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}/move-to-backlog`, { method: "POST" });
  },

  async transferSprint(id: string, targetSprintId: string): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}/transfer-sprint`, {
      method: "POST",
      body: JSON.stringify({ target_sprint_id: targetSprintId }),
    });
  },

  async move(id: string, input: TicketMoveInput): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}/move`, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async complete(id: string): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}/complete`, {
      method: "POST",
      body: JSON.stringify({}),
    });
  },

  async reopen(id: string, input: TicketReopenInput): Promise<Ticket> {
    return apiFetch<Ticket>(`/tickets/${id}/reopen`, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async events(
    id: string,
    params: { page?: number; limit?: number; order?: "asc" | "desc" } = {},
  ): Promise<Page<TicketEvent>> {
    return apiFetch<Page<TicketEvent>>(`/tickets/${id}/events${buildQuery(params)}`);
  },

  async relations(id: string): Promise<RelatedTicket[]> {
    return apiFetch<RelatedTicket[]>(`/tickets/${id}/relations`);
  },

  async addRelation(id: string, targetTicketId: string): Promise<RelatedTicket> {
    return apiFetch<RelatedTicket>(`/tickets/${id}/relations`, {
      method: "POST",
      body: JSON.stringify({ target_ticket_id: targetTicketId }),
    });
  },

  async removeRelation(id: string, relationId: string): Promise<void> {
    return apiFetch<void>(`/tickets/${id}/relations/${relationId}`, { method: "DELETE" });
  },

  /** Sugestões de solicitantes usados em atendimentos anteriores do cliente. */
  async requesters(
    clientId: string,
    params: { q?: string; limit?: number } = {},
  ): Promise<RequesterSuggestions> {
    return apiFetch<RequesterSuggestions>(`/clients/${clientId}/requesters${buildQuery(params)}`);
  },

  async clientTickets(
    clientId: string,
    params: ClientTicketListParams = {},
  ): Promise<Page<Ticket>> {
    return apiFetch<Page<Ticket>>(`/clients/${clientId}/tickets${buildQuery(params)}`);
  },
};

/** Payload de criação/edição a partir dos valores do formulário. */
export function toTicketInput(values: {
  client_id: string;
  requester: string;
  description: RichTextDoc;
  label: TicketLabel;
  assignee_id?: string | null;
}): TicketInput {
  return {
    client_id: values.client_id,
    requester: values.requester.trim(),
    description: values.description,
    label: values.label,
    assignee_id: values.assignee_id ?? null,
  };
}
