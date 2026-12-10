import { apiFetch } from "@/lib/api";
import type { Client, ClientInput, Page } from "@/types";

export interface ClientListParams {
  page?: number;
  limit?: number;
  search?: string;
  is_active?: boolean;
  sort?: string;
}

function buildQuery(params: ClientListParams): string {
  const query = new URLSearchParams();
  if (params.page) query.set("page", String(params.page));
  if (params.limit) query.set("limit", String(params.limit));
  if (params.search) query.set("search", params.search);
  if (params.is_active !== undefined) query.set("is_active", String(params.is_active));
  if (params.sort) query.set("sort", params.sort);
  const qs = query.toString();
  return qs ? `?${qs}` : "";
}

export const clientsService = {
  async list(params: ClientListParams = {}): Promise<Page<Client>> {
    return apiFetch<Page<Client>>(`/clients${buildQuery(params)}`);
  },

  async get(id: string): Promise<Client> {
    return apiFetch<Client>(`/clients/${id}`);
  },

  async create(input: ClientInput): Promise<Client> {
    return apiFetch<Client>("/clients", { method: "POST", body: JSON.stringify(input) });
  },

  async update(id: string, input: ClientInput): Promise<Client> {
    return apiFetch<Client>(`/clients/${id}`, { method: "PUT", body: JSON.stringify(input) });
  },

  async setStatus(id: string, isActive: boolean): Promise<Client> {
    return apiFetch<Client>(`/clients/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    });
  },
};
