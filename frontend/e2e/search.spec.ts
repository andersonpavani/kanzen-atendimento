import { expect, test } from "@playwright/test";

import {
  ADMIN,
  apiToken,
  cancelTicket,
  completeTicket,
  createClient,
  createSprint,
  createTicket,
  description,
  login,
  moveToSprint,
  openGlobalSearch,
  quickSearch,
  unique,
} from "./helpers";

test.describe("pesquisa global", () => {
  test("localiza por número, cliente, CNPJ, solicitante e descrição", async ({
    page,
    request,
  }) => {
    const token = await apiToken(request, ADMIN);
    const suffix = unique("busca");
    const client = await createClient(request, token, {
      legal_name: `Comércio ${suffix} Ltda`,
      trade_name: `Loja ${suffix}`,
    });
    const first = await createTicket(request, token, client.id, {
      requester: `João ${suffix}`,
      description: description(`Falha na emissão de DANFE ${suffix}.`),
      label: "DUVIDA",
    });
    const second = await createTicket(request, token, client.id, {
      requester: `Maria ${suffix}`,
      description: description(`Solicitação de evolução no relatório ${suffix}.`),
      label: "EVOLUCAO",
    });

    await login(page);

    // Número completo + Enter abre o atendimento.
    await openGlobalSearch(page);
    await quickSearch(page, first.number);
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(new RegExp(`/tickets/${first.id}`));
    await expect(page.getByRole("heading", { name: first.number })).toBeVisible();

    await page.goto("/backlog");
    await openGlobalSearch(page);
    await quickSearch(page, `Loja ${suffix}`);
    await expect(page.getByTestId("quick-result").first()).toContainText(client.legal_name);
    await page
      .getByTestId("quick-result")
      .filter({ hasText: first.number })
      .click();
    await expect(page).toHaveURL(new RegExp(`/tickets/${first.id}`));

    await page.goto("/backlog");
    await openGlobalSearch(page);
    await quickSearch(page, `João ${suffix}`);
    await expect(page.getByTestId("quick-result")).toHaveCount(1);
    await expect(page.getByTestId("quick-result").first()).toContainText(first.number);

    await page.goto("/backlog");
    await openGlobalSearch(page);
    await quickSearch(page, `relatório ${suffix}`);
    await expect(page.getByTestId("quick-result")).toHaveCount(1);
    await expect(page.getByTestId("quick-result").first()).toContainText(second.number);
    await expect(page.getByTestId("search-highlight").first()).toBeVisible();

    // CNPJ com máscara também encontra.
    await page.goto("/backlog");
    await openGlobalSearch(page);
    const formatted = client.cnpj.replace(
      /^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/,
      "$1.$2.$3/$4-$5",
    );
    await quickSearch(page, formatted);
    await expect(
      page.getByTestId("quick-result").filter({ hasText: first.number }),
    ).toBeVisible();
  });

  test("abre atendimento pelo resultado e reabre pelos recentes", async ({ page, request }) => {
    const token = await apiToken(request, ADMIN);
    const client = await createClient(request, token);
    const ticket = await createTicket(request, token, client.id, {
      requester: unique("Solicitante recente"),
    });

    await login(page);
    await openGlobalSearch(page);
    await quickSearch(page, ticket.number);
    await page.getByTestId("quick-result").first().click();
    await expect(page).toHaveURL(new RegExp(`/tickets/${ticket.id}`));

    await page.getByTestId("recent-tickets-trigger").click();
    const recent = page.getByTestId("recent-ticket-item").filter({ hasText: ticket.number });
    await expect(recent).toBeVisible();
    await recent.click();
    await expect(page).toHaveURL(new RegExp(`/tickets/${ticket.id}`));

    // Acessar novamente não duplica o item.
    await page.goto("/backlog");
    await expect(page.getByTestId("global-search-trigger")).toBeVisible();
    await page.goto(`/tickets/${ticket.id}`);
    await expect(page.getByTestId("recent-tickets-trigger")).toBeVisible();
    await page.getByTestId("recent-tickets-trigger").click();
    await expect(
      page.getByTestId("recent-ticket-item").filter({ hasText: ticket.number }),
    ).toHaveCount(1);
  });

  test("encontra atendimentos concluídos e cancelados", async ({ page, request }) => {
    const token = await apiToken(request, ADMIN);
    const client = await createClient(request, token);
    const cancelled = await createTicket(request, token, client.id, {
      requester: unique("Cancelado E2E"),
    });
    const completed = await createTicket(request, token, client.id, {
      requester: unique("Concluído E2E"),
    });
    const sprint = await createSprint(request, token);
    await moveToSprint(request, token, completed.id, sprint.id);
    await completeTicket(request, token, completed.id);
    await cancelTicket(request, token, cancelled.id);

    await login(page);

    await openGlobalSearch(page);
    await quickSearch(page, cancelled.number);
    await expect(page.getByTestId("quick-result").first()).toContainText("Cancelado");

    await page.goto("/backlog");
    await openGlobalSearch(page);
    await quickSearch(page, completed.number);
    await expect(page.getByTestId("quick-result").first()).toContainText("Concluído");
  });

  test("pesquisa avançada combina filtros, preserva a URL e limpa", async ({
    page,
    request,
  }) => {
    const token = await apiToken(request, ADMIN);
    const suffix = unique("avancada");
    const client = await createClient(request, token, {
      legal_name: `Empresa ${suffix} Ltda`,
      trade_name: `Fantasia ${suffix}`,
    });
    const duvida = await createTicket(request, token, client.id, {
      requester: `Ana ${suffix}`,
      description: description(`Dúvida ${suffix}`),
      label: "DUVIDA",
    });
    const evolucao = await createTicket(request, token, client.id, {
      requester: `Bruno ${suffix}`,
      description: description(`Evolução ${suffix}`),
      label: "EVOLUCAO",
    });

    await login(page);
    await page.goto(`/search?q=${encodeURIComponent(`Fantasia ${suffix}`)}`);
    await expect(page.getByRole("heading", { name: "Pesquisa avançada" })).toBeVisible();
    await expect(page.locator("tbody tr").filter({ hasText: duvida.number })).toBeVisible();
    await expect(page.locator("tbody tr").filter({ hasText: evolucao.number })).toBeVisible();

    await page.locator("#search-label").click();
    await page.getByRole("option", { name: "Dúvida" }).click();
    await expect(page.locator("tbody tr").filter({ hasText: duvida.number })).toBeVisible();
    await expect(page.locator("tbody tr").filter({ hasText: evolucao.number })).toHaveCount(0);
    await expect(page).toHaveURL(/label=DUVIDA/);

    await page.locator("#search-requester").fill(`Ana ${suffix}`);
    await expect(page.locator("tbody tr").filter({ hasText: duvida.number })).toBeVisible();
    await expect(page).toHaveURL(/requester=/);

    await page.reload();
    await expect(page.locator("#search-requester")).toHaveValue(`Ana ${suffix}`);
    await expect(page.locator("tbody tr").filter({ hasText: duvida.number })).toBeVisible();

    await page.getByRole("button", { name: "Limpar filtros" }).first().click();
    await expect(page).not.toHaveURL(/label=DUVIDA/);
    await expect(page.locator("#search-requester")).toHaveValue("");
  });

  test("paginação da pesquisa avançada", async ({ page, request }) => {
    const token = await apiToken(request, ADMIN);
    const suffix = unique("paginacao");
    const client = await createClient(request, token);
    for (let index = 0; index < 22; index += 1) {
      await createTicket(request, token, client.id, {
        requester: `Pessoa ${suffix}`,
        description: description(`Lote paginado ${suffix} ${index}`),
      });
    }

    await login(page);
    await page.goto(`/search?q=${encodeURIComponent(`Lote paginado ${suffix}`)}`);
    await expect(page.locator("tbody tr")).toHaveCount(20);
    await page.getByRole("button", { name: "Próxima" }).click();
    await expect(page).toHaveURL(/page=2/);
    await expect(page.locator("tbody tr")).toHaveCount(2);
    await page.getByRole("button", { name: "Anterior" }).click();
    await expect(page.locator("tbody tr")).toHaveCount(20);
  });
});
