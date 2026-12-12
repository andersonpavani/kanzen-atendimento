import { expect, test } from "@playwright/test";

import {
  ADMIN,
  OPERATOR,
  apiToken,
  authHeaders,
  createTicket,
  createClient,
  login,
  unique,
} from "./helpers";

test.describe("autenticação e autorização", () => {
  test("login e acesso ao backlog", async ({ page }) => {
    await login(page);
    await expect(page.getByRole("heading", { name: "Backlog" })).toBeVisible();
    await expect(page.getByTestId("global-search-trigger")).toBeVisible();

    // Regressão visual: o campo de pesquisa não pode ficar sob o bloco da
    // marca no menu lateral (que se estende além dos 64 px da barra).
    const brand = await page.getByTestId("sidebar-brand").boundingBox();
    const trigger = await page.getByTestId("global-search-trigger").boundingBox();
    expect(brand).not.toBeNull();
    expect(trigger).not.toBeNull();
    expect(trigger!.x).toBeGreaterThanOrEqual(brand!.x + brand!.width);
  });

  test("OPERATOR não acessa a administração de usuários", async ({ page, request }) => {
    await login(page, OPERATOR);
    await page.goto("/users");
    await expect(page).toHaveURL(/\/backlog/);
    await expect(page.getByRole("link", { name: "Usuários" })).toHaveCount(0);

    // Reforço E2E no backend: a operação administrativa também é negada.
    const token = await apiToken(request, OPERATOR);
    const response = await request.post("/api/v1/users", {
      data: {
        name: unique("Usuário proibido"),
        email: `${unique("proibido").toLowerCase()}@kanzen.dev`,
        password: "Senha123",
        role: "ADMIN",
      },
      headers: authHeaders(token),
    });
    expect(response.status()).toBe(403);
  });

  test("ADMIN acessa a administração de usuários", async ({ page }) => {
    await login(page, ADMIN);
    await page.getByRole("link", { name: "Usuários" }).click();
    await expect(page).toHaveURL(/\/users/);
    await expect(page.getByRole("heading", { name: "Usuários" })).toBeVisible();
  });

  test("OPERATOR pode abrir atendimentos e a pesquisa avançada", async ({ page, request }) => {
    const token = await apiToken(request, OPERATOR);
    const client = await createClient(request, token);
    const ticket = await createTicket(request, token, client.id);

    await login(page, OPERATOR);
    await page.goto(`/tickets/${ticket.id}`);
    await expect(page.getByRole("heading", { name: ticket.number })).toBeVisible();

    await page.goto("/search");
    await expect(page.getByRole("heading", { name: "Pesquisa avançada" })).toBeVisible();
  });

  test("usuário altera a própria senha e precisa entrar novamente", async ({ page, request }) => {
    const adminToken = await apiToken(request, ADMIN);
    const email = `${unique("senha")}@kanzen.dev`.toLowerCase();
    const oldPassword = "SenhaAntiga123";
    const newPassword = "SenhaNova456";

    const create = await request.post("/api/v1/users", {
      data: {
        name: "Usuário Troca de Senha",
        email,
        password: oldPassword,
        role: "OPERATOR",
      },
      headers: authHeaders(adminToken),
    });
    expect(create.status(), await create.text()).toBe(201);

    await login(page, { email, password: oldPassword });
    await page.getByRole("button", { name: "Menu do usuário" }).click();
    await page.getByRole("menuitem", { name: "Alterar senha" }).click();

    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Senha atual").fill(oldPassword);
    await dialog.getByLabel("Nova senha", { exact: true }).fill(newPassword);
    await dialog.getByLabel("Confirmar nova senha").fill(newPassword);
    await dialog.getByRole("button", { name: "Alterar senha" }).click();

    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByLabel("E-mail")).toBeVisible();

    await login(page, { email, password: newPassword });
    await expect(page.getByRole("heading", { name: "Backlog" })).toBeVisible();
  });
});
