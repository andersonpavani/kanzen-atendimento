import { expect, test, type Page } from "@playwright/test";

import {
  ADMIN,
  OPERATOR,
  apiToken,
  authHeaders,
  createClient,
  createSprint,
  createTicket,
  description,
  getTicket,
  login,
  moveToSprint,
  unique,
} from "./helpers";

async function dragCardToColumn(
  page: Page,
  ticketNumber: string,
  sourceColumn: string,
  targetColumn: string,
): Promise<void> {
  const column = (name: string) =>
    page.locator("section").filter({ has: page.getByRole("heading", { name, exact: true }) });

  const source = column(sourceColumn).locator("article").filter({ hasText: ticketNumber });
  const grip = source.getByRole("button", { name: `Mover ${ticketNumber}` });
  const target = column(targetColumn);

  // dnd-kit usa eventos de ponteiro (não HTML5 drag). Simulamos um arraste real
  // a partir do grip até o centro da coluna de destino.
  const from = await grip.boundingBox();
  const to = await target.boundingBox();
  expect(from).not.toBeNull();
  expect(to).not.toBeNull();

  await page.mouse.move(from!.x + from!.width / 2, from!.y + from!.height / 2);
  await page.mouse.down();
  await page.mouse.move(from!.x + from!.width / 2 + 12, from!.y + from!.height / 2 + 12, {
    steps: 8,
  });
  await page.mouse.move(to!.x + to!.width / 2, to!.y + Math.min(to!.height / 2, 220), {
    steps: 25,
  });
  await page.waitForTimeout(250);
  await page.mouse.up();
}

test.describe("atendimentos", () => {
  test("cria atendimento pela interface", async ({ page, request }) => {
    const token = await apiToken(request, ADMIN);
    const suffix = unique("criacao");
    await createClient(request, token, {
      legal_name: `Cliente Criação ${suffix} Ltda`,
      trade_name: `Criação ${suffix}`,
    });

    await login(page);
    await page.getByTestId("new-ticket-trigger").click();
    await expect(page.getByRole("heading", { name: "Novo atendimento" })).toBeVisible();

    await page.getByRole("button", { name: "Cliente *" }).click();
    await page
      .getByPlaceholder("Razão social, fantasia ou CNPJ")
      .fill(`Cliente Criação ${suffix}`);
    await page
      .getByRole("button", { name: new RegExp(`Cliente Criação ${suffix} Ltda`) })
      .click();

    await page.getByPlaceholder("Nome do solicitante").fill(`Solicitante ${suffix}`);
    await page.locator(".ProseMirror").fill(`Descrição criada pela interface ${suffix}.`);

    await page.getByRole("button", { name: "Criar atendimento" }).click();
    await expect(page).toHaveURL(/\/tickets\/[0-9a-f-]+$/);
    await expect(page.getByRole("heading", { name: /ATD-\d{4}-\d{6}/ })).toBeVisible();
    await expect(page.getByText(`Solicitante ${suffix}`, { exact: true })).toBeVisible();

    await page.goto("/backlog");
    await expect(
      page.getByText(`Cliente Criação ${suffix} Ltda`).first(),
    ).toBeVisible();
  });

  test("movimenta card no Kanban de A fazer para Em desenvolvimento", async ({
    page,
    request,
  }) => {
    const adminToken = await apiToken(request, ADMIN);
    const operatorToken = await apiToken(request, OPERATOR);
    const meResponse = await request.get("/api/v1/auth/me", {
      headers: authHeaders(operatorToken),
    });
    const operator = (await meResponse.json()) as { id: string; name: string };

    const suffix = unique("kanban");
    const client = await createClient(request, adminToken, {
      legal_name: `Cliente Kanban ${suffix} Ltda`,
    });
    const sprint = await createSprint(request, adminToken, `Sprint Kanban ${suffix}`);
    const ticket = await createTicket(request, adminToken, client.id, {
      requester: `Solicitante Kanban ${suffix}`,
      description: description(`Movimentação Kanban ${suffix}.`),
      assignee_id: operator.id,
    });
    await moveToSprint(request, adminToken, ticket.id, sprint.id);

    await login(page, ADMIN);
    await page.goto(`/sprints/${sprint.id}`);
    await expect(page.getByRole("heading", { name: sprint.name })).toBeVisible();

    const todo = page
      .locator("section")
      .filter({ has: page.getByRole("heading", { name: "A fazer", exact: true }) });
    await expect(todo.locator("article").filter({ hasText: ticket.number })).toBeVisible();

    await dragCardToColumn(page, ticket.number, "A fazer", "Em desenvolvimento");

    const inProgress = page
      .locator("section")
      .filter({ has: page.getByRole("heading", { name: "Em desenvolvimento", exact: true }) });
    await expect(
      inProgress.locator("article").filter({ hasText: ticket.number }),
    ).toBeVisible({ timeout: 15_000 });

    const updated = await getTicket(request, adminToken, ticket.id);
    expect(updated.status).toBe("IN_PROGRESS");
  });
});
