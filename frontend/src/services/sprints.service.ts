import { apiFetch } from "@/lib/api";
import type { Page, Sprint, SprintBoard, SprintEvent, SprintInput, SprintStatus } from "@/types";

export interface SprintListParams {
  page?: number;
  limit?: number;
  status?: SprintStatus;
  search?: string;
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

export const sprintsService = {
  async list(params: SprintListParams = {}): Promise<Page<Sprint>> {
    return apiFetch<Page<Sprint>>(`/sprints${buildQuery(params)}`);
  },

  async get(id: string): Promise<Sprint> {
    return apiFetch<Sprint>(`/sprints/${id}`);
  },

  async create(input: SprintInput): Promise<Sprint> {
    return apiFetch<Sprint>("/sprints", { method: "POST", body: JSON.stringify(input) });
  },

  async update(id: string, input: SprintInput): Promise<Sprint> {
    return apiFetch<Sprint>(`/sprints/${id}`, {
      method: "PUT",
      body: JSON.stringify(input),
    });
  },

  async close(id: string): Promise<Sprint> {
    return apiFetch<Sprint>(`/sprints/${id}/close`, { method: "POST" });
  },

  async remove(id: string): Promise<void> {
    return apiFetch<void>(`/sprints/${id}`, { method: "DELETE" });
  },

  async board(id: string): Promise<SprintBoard> {
    return apiFetch<SprintBoard>(`/sprints/${id}/board`);
  },

  async events(
    id: string,
    params: { page?: number; limit?: number; order?: "asc" | "desc" } = {},
  ): Promise<Page<SprintEvent>> {
    return apiFetch<Page<SprintEvent>>(`/sprints/${id}/events${buildQuery(params)}`);
  },
};
