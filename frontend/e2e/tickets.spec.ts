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
    const client = await createClient(request, token, {
      legal_name: `Cliente Criação ${suffix} Ltda`,
      trade_name: `Criação ${suffix}`,
    });
    const requesterHistory = `Histórico ${suffix}`;
    await createTicket(request, token, client.id, {
      requester: requesterHistory,
      description: description(`Atendimento anterior ${suffix}.`),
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

    await page.getByPlaceholder("Nome do solicitante").click();
    await expect(page.getByText("Solicitantes usados neste cliente")).toBeVisible();
    // Regressão: o popover não pode fechar sozinho logo após o primeiro clique.
    await page.waitForTimeout(700);
    await expect(page.getByText("Solicitantes usados neste cliente")).toBeVisible();
    await page.getByRole("button", { name: new RegExp(requesterHistory) }).click();
    await expect(page.getByPlaceholder("Nome do solicitante")).toHaveValue(requesterHistory);

    // Após selecionar, o input continua focado; um novo clique deve reabrir a lista.
    await page.getByPlaceholder("Nome do solicitante").click();
    await expect(page.getByText("Solicitantes usados neste cliente")).toBeVisible();
    await page.keyboard.press("Escape");

    await page.locator(".ProseMirror").fill(`Descrição criada pela interface ${suffix}.`);

    // Regressão: o menu de cores não pode fechar ao atravessar o pequeno
    // espaço entre o botão e a paleta.
    const colorTrigger = page.getByRole("button", { name: "Cor do texto", exact: true });
    await colorTrigger.hover();
    const colorOption = page.getByRole("button", {
      name: "Cor do texto: Vermelho",
      exact: true,
    });
    await expect(colorOption).toBeVisible();
    const colorFrom = await colorTrigger.boundingBox();
    const colorTo = await colorOption.boundingBox();
    expect(colorFrom).not.toBeNull();
    expect(colorTo).not.toBeNull();
    await page.mouse.move(colorFrom!.x + colorFrom!.width / 2, colorFrom!.y + colorFrom!.height / 2);
    await page.mouse.move(colorTo!.x + colorTo!.width / 2, colorTo!.y + colorTo!.height / 2, {
      steps: 30,
    });
    await expect(colorOption).toBeVisible();
    await colorOption.click();

    await page.getByRole("button", { name: "Criar atendimento" }).click();
    await expect(page).toHaveURL(/\/tickets\/[0-9a-f-]+$/);
    await expect(page.getByRole("heading", { name: /ATD-\d{4}-\d{6}/ })).toBeVisible();
    await expect(page.getByText(requesterHistory, { exact: true })).toBeVisible();

    await page.goto("/backlog");
    await expect(
      page.getByText(`Criação ${suffix}`, { exact: true }).first(),
    ).toBeVisible();
  });

  test("hover na descrição abre o popover sem quebrar a tela", async ({ page, request }) => {
    const token = await apiToken(request, ADMIN);
    const suffix = unique("hover");
    const client = await createClient(request, token, {
      legal_name: `Cliente Hover ${suffix} Ltda`,
      trade_name: `Hover ${suffix}`,
    });
    await createTicket(request, token, client.id, {
      requester: `Solicitante Hover ${suffix}`,
      description: description(`Descrição do card para hover ${suffix}.`),
      label: "DUVIDA",
    });

    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (message) => {
      if (message.type() === "error") errors.push(message.text());
    });

    await login(page);
    const trigger = page.getByTitle("Ver descrição completa").first();
    await trigger.waitFor();
    await trigger.hover();

    await expect(page.getByText("Descrição", { exact: true })).toBeVisible();

    // Ao sair com o mouse, o popover fecha e o gatilho não deve ficar com foco
    // (o Radix devolvia o foco e a descrição ganhava um anel azul).
    await page.mouse.move(30, 400);
    await expect(page.getByText("Descrição", { exact: true })).toHaveCount(0);
    await expect(trigger).not.toBeFocused();

    await expect(page.getByText("Não foi possível exibir esta página.")).toHaveCount(0);
    expect(errors.filter((line) => line.includes("commands"))).toEqual([]);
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

    const inProgress = page
      .locator("section")
      .filter({ has: page.getByRole("heading", { name: "Em desenvolvimento", exact: true }) });

    // Atrasa a resposta do servidor para garantir que o card é exibido na fila
    // de destino de forma otimista, sem voltar para a fila original.
    await page.route("**/api/v1/tickets/*/move", async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      await route.continue();
    });

    await dragCardToColumn(page, ticket.number, "A fazer", "Em desenvolvimento");

    await expect(
      inProgress.locator("article").filter({ hasText: ticket.number }),
    ).toBeVisible({ timeout: 1_000 });

    await expect(page.getByText("Card movimentado.")).toBeVisible({ timeout: 10_000 });

    const updated = await getTicket(request, adminToken, ticket.id);
    expect(updated.status).toBe("IN_PROGRESS");
  });
});
