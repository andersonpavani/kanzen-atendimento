import { describe, expect, it } from "vitest";

import { mergeRecent, recentFromTicket, type RecentTicket } from "./recent-tickets";
import type { Ticket } from "@/types";

function entry(id: string): RecentTicket {
  return {
    id,
    number: `ATD-2026-${id.padStart(6, "0")}`,
    client_name: "Cliente",
    requester: "Solicitante",
    snippet: "Trecho",
    viewed_at: "2026-12-10T10:00:00.000Z",
  };
}

describe("atendimentos recentes", () => {
  it("move o item para o topo sem duplicar", () => {
    const first = mergeRecent([entry("1")], entry("2"));
    expect(first.map((item) => item.id)).toEqual(["2", "1"]);

    const moved = mergeRecent(first, entry("1"));
    expect(moved.map((item) => item.id)).toEqual(["1", "2"]);
    expect(moved).toHaveLength(2);
  });

  it("respeita o limite configurado", () => {
    let items: RecentTicket[] = [];
    for (let index = 0; index < 12; index += 1) {
      items = mergeRecent(items, entry(String(index)), 5);
    }
    expect(items).toHaveLength(5);
    expect(items[0]?.id).toBe("11");
    expect(items.at(-1)?.id).toBe("7");
  });

  it("extrai somente dados resumidos do atendimento", () => {
    const ticket = {
      id: "abc",
      number: "ATD-2026-000123",
      requester: "Maria",
      client: {
        id: "client",
        legal_name: "Empresa Legal Ltda",
        trade_name: "Empresa",
        cnpj: "11222333000181",
      },
      description: {
        type: "doc",
        content: [
          {
            type: "paragraph",
            content: [{ type: "text", text: "Descrição completa do atendimento." }],
          },
        ],
      },
    } as Ticket;

    const recent = recentFromTicket(ticket, new Date("2026-12-10T12:00:00.000Z"));
    expect(recent.client_name).toBe("Empresa");
    expect(recent.snippet).toBe("Descrição completa do atendimento.");
    expect(recent.viewed_at).toBe("2026-12-10T12:00:00.000Z");
    expect("description" in recent).toBe(false);
  });
});
