import { apiFetch } from "@/lib/api";
import type { Page, User, UserInput } from "@/types";

export interface UserListParams {
  page?: number;
  limit?: number;
  search?: string;
  role?: string;
  is_active?: boolean;
  sort?: string;
}

function buildQuery(params: UserListParams): string {
  const query = new URLSearchParams();
  if (params.page) query.set("page", String(params.page));
  if (params.limit) query.set("limit", String(params.limit));
  if (params.search) query.set("search", params.search);
  if (params.role) query.set("role", params.role);
  if (params.is_active !== undefined) query.set("is_active", String(params.is_active));
  if (params.sort) query.set("sort", params.sort);
  const qs = query.toString();
  return qs ? `?${qs}` : "";
}

export const usersService = {
  async list(params: UserListParams = {}): Promise<Page<User>> {
    return apiFetch<Page<User>>(`/users${buildQuery(params)}`);
  },

  async get(id: string): Promise<User> {
    return apiFetch<User>(`/users/${id}`);
  },

  async create(input: UserInput): Promise<User> {
    return apiFetch<User>("/users", { method: "POST", body: JSON.stringify(input) });
  },

  async update(id: string, input: UserInput): Promise<User> {
    return apiFetch<User>(`/users/${id}`, { method: "PUT", body: JSON.stringify(input) });
  },

  async setStatus(id: string, isActive: boolean): Promise<User> {
    return apiFetch<User>(`/users/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    });
  },
};
