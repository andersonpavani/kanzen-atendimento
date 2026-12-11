import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const ADMIN = { email: "e2e.admin@kanzen.dev", password: "Admin12345!" };
export const OPERATOR = { email: "e2e.operator@kanzen.dev", password: "Oper12345!" };

export interface ClientBody {
  id: string;
  legal_name: string;
  trade_name: string | null;
  cnpj: string;
}

export interface TicketBody {
  id: string;
  number: string;
  status: string;
  client: ClientBody;
}

export interface SprintBody {
  id: string;
  name: string;
  status: string;
}

let sequence = 0;

export function unique(prefix: string): string {
  sequence += 1;
  return `${prefix}-${Date.now()}-${sequence}`;
}

function cnpjCheckDigit(base: string, weights: number[]): number {
  const total = base
    .split("")
    .reduce((sum, digit, index) => sum + Number(digit) * weights[index]!, 0);
  const remainder = total % 11;
  return remainder < 2 ? 0 : 11 - remainder;
}

/** Gera um CNPJ válido e distinto a cada chamada. */
export function makeCnpj(): string {
  sequence += 1;
  const root = String((Date.now() % 90_000_000) + sequence).slice(-8).padStart(8, "0");
  const base = `${root}0001`;
  const first = cnpjCheckDigit(base, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]);
  const second = cnpjCheckDigit(
    `${base}${first}`,
    [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2],
  );
  return `${base}${first}${second}`;
}

export function description(text: string): Record<string, unknown> {
  return {
    type: "doc",
    content: [{ type: "paragraph", content: [{ type: "text", text }] }],
  };
}

export async function login(
  page: Page,
  credentials: { email: string; password: string } = ADMIN,
): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("E-mail").fill(credentials.email);
  await page.getByLabel("Senha").fill(credentials.password);
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page).toHaveURL(/\/backlog/);
}

export async function apiToken(
  request: APIRequestContext,
  credentials: { email: string; password: string } = ADMIN,
): Promise<string> {
  const response = await request.post("/api/v1/auth/login", { data: credentials });
  expect(response.status()).toBe(200);
  const body = (await response.json()) as { access_token: string };
  return body.access_token;
}

export function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export async function createClient(
  request: APIRequestContext,
  token: string,
  overrides: Partial<{ legal_name: string; trade_name: string | null; cnpj: string }> = {},
): Promise<ClientBody> {
  const payload = {
    legal_name: overrides.legal_name ?? unique("Cliente E2E"),
    trade_name: overrides.trade_name ?? null,
    cnpj: overrides.cnpj ?? makeCnpj(),
  };
  const response = await request.post("/api/v1/clients", {
    data: payload,
    headers: authHeaders(token),
  });
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()) as ClientBody;
}

export async function createTicket(
  request: APIRequestContext,
  token: string,
  clientId: string,
  overrides: Partial<{
    requester: string;
    description: Record<string, unknown>;
    label: string;
    assignee_id: string | null;
  }> = {},
): Promise<TicketBody> {
  const payload = {
    client_id: clientId,
    requester: overrides.requester ?? unique("Solicitante E2E"),
    description: overrides.description ?? description(unique("Descrição do atendimento E2E")),
    label: overrides.label ?? "DUVIDA",
    assignee_id: overrides.assignee_id ?? null,
  };
  const response = await request.post("/api/v1/tickets", {
    data: payload,
    headers: authHeaders(token),
  });
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()) as TicketBody;
}

export async function createSprint(
  request: APIRequestContext,
  token: string,
  name = unique("Sprint E2E"),
): Promise<SprintBody> {
  const response = await request.post("/api/v1/sprints", {
    data: { name, description: "Sprint criada pelo teste E2E." },
    headers: authHeaders(token),
  });
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()) as SprintBody;
}

export async function moveToSprint(
  request: APIRequestContext,
  token: string,
  ticketId: string,
  sprintId: string,
): Promise<void> {
  const response = await request.post(`/api/v1/tickets/${ticketId}/move-to-sprint`, {
    data: { sprint_id: sprintId },
    headers: authHeaders(token),
  });
  expect(response.status(), await response.text()).toBe(200);
}

export async function cancelTicket(
  request: APIRequestContext,
  token: string,
  ticketId: string,
  reason = "Cancelado pelo teste E2E.",
): Promise<void> {
  const response = await request.post(`/api/v1/tickets/${ticketId}/cancel`, {
    data: { reason },
    headers: authHeaders(token),
  });
  expect(response.status(), await response.text()).toBe(200);
}

export async function completeTicket(
  request: APIRequestContext,
  token: string,
  ticketId: string,
): Promise<void> {
  const response = await request.post(`/api/v1/tickets/${ticketId}/complete`, {
    data: {},
    headers: authHeaders(token),
  });
  expect(response.status(), await response.text()).toBe(200);
}

export async function getTicket(
  request: APIRequestContext,
  token: string,
  ticketId: string,
): Promise<TicketBody> {
  const response = await request.get(`/api/v1/tickets/${ticketId}`, {
    headers: authHeaders(token),
  });
  expect(response.status(), await response.text()).toBe(200);
  return (await response.json()) as TicketBody;
}

/** Abre a pesquisa global pelo atalho de teclado. */
export async function openGlobalSearch(page: Page): Promise<void> {
  // Garante que o layout autenticado já montou (e registrou o listener) após
  // uma navegação/reload.
  await expect(page.getByTestId("global-search-trigger")).toBeVisible();
  await page.keyboard.press("Control+k");
  await expect(page.getByTestId("global-search-input")).toBeVisible();
}

/** Executa a pesquisa rápida e aguarda os resultados. */
export async function quickSearch(page: Page, term: string): Promise<void> {
  const input = page.getByTestId("global-search-input");
  await input.fill(term);
  await expect(page.getByTestId("quick-result").first()).toBeVisible();
}
