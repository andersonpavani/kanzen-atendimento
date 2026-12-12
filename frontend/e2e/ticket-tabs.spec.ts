import { expect, test } from "@playwright/test";

import {
  ADMIN,
  apiToken,
  authHeaders,
  createClient,
  createTicket,
  description,
  login,
  unique,
} from "./helpers";

test("contadores nas abas do atendimento", async ({ page, request }) => {
  const token = await apiToken(request, ADMIN);
  const suffix = unique("tabs");
  const client = await createClient(request, token, {
    legal_name: `Cliente Abas ${suffix} Ltda`,
    trade_name: `Abas ${suffix}`,
  });
  const ticket = await createTicket(request, token, client.id, {
    requester: `Solicitante Abas ${suffix}`,
    description: description(`Atendimento com itens ${suffix}.`),
  });
  const other = await createTicket(request, token, client.id, {
    requester: `Outro ${suffix}`,
    description: description(`Relacionado ${suffix}.`),
  });

  const headers = authHeaders(token);
  await request.post(`/api/v1/tickets/${ticket.id}/comments`, {
    data: { content: `Comentário ${suffix}` },
    headers,
  });
  await request.post(`/api/v1/tickets/${ticket.id}/relations`, {
    data: { target_ticket_id: other.id },
    headers,
  });
  const upload = await request.post(`/api/v1/tickets/${ticket.id}/attachments`, {
    multipart: {
      files: {
        name: "teste.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("arquivo de teste"),
      },
    },
    headers,
  });
  expect(upload.status()).toBe(201);

  await login(page);
  await page.goto(`/tickets/${ticket.id}`);
  await expect(page.getByTestId("tab-count-comments")).toHaveText("1");
  await expect(page.getByTestId("tab-count-attachments")).toHaveText("1");
  await expect(page.getByTestId("tab-count-relations")).toHaveText("1");
  await page.screenshot({ path: "/tmp/opencode/tab-counts.png" });
});
