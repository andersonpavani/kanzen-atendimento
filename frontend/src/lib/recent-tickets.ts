/**
 * Atendimentos consultados recentemente.
 *
 * Decisão da Fase 6: o histórico é local ao navegador (localStorage), não no
 * backend. Ele é uma conveniência de navegação por dispositivo, não um dado de
 * negócio; criar uma tabela só para isso contrariaria a simplicidade do
 * domínio. Só são guardados identificador, número, cliente, solicitante, um
 * trecho curto da descrição e o instante de acesso — nunca tokens, anexos ou a
 * descrição completa.
 */
import { useEffect, useState } from "react";

import { richTextToPlainText, truncatePlainText } from "@/lib/richtext";
import type { Ticket } from "@/types";

export interface RecentTicket {
  id: string;
  number: string;
  client_name: string;
  requester: string;
  snippet: string;
  viewed_at: string;
}

export const RECENT_TICKETS_LIMIT = 8;
const STORAGE_KEY = "kanzen.recent-tickets.v1";
const UPDATE_EVENT = "kanzen:recent-tickets";

export function recentFromTicket(ticket: Ticket, now = new Date()): RecentTicket {
  const plain = richTextToPlainText(ticket.description);
  return {
    id: ticket.id,
    number: ticket.number,
    client_name: ticket.client.trade_name || ticket.client.legal_name,
    requester: ticket.requester,
    snippet: truncatePlainText(plain, 120),
    viewed_at: now.toISOString(),
  };
}

/** Move o atendimento para o topo, sem duplicar e respeitando o limite. */
export function mergeRecent(
  items: RecentTicket[],
  entry: RecentTicket,
  limit = RECENT_TICKETS_LIMIT,
): RecentTicket[] {
  return [entry, ...items.filter((item) => item.id !== entry.id)].slice(0, limit);
}

function isRecentTicket(value: unknown): value is RecentTicket {
  if (!value || typeof value !== "object") return false;
  const item = value as Record<string, unknown>;
  return (
    typeof item.id === "string" &&
    typeof item.number === "string" &&
    typeof item.client_name === "string" &&
    typeof item.requester === "string" &&
    typeof item.snippet === "string" &&
    typeof item.viewed_at === "string"
  );
}

export function readRecentTickets(): RecentTicket[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isRecentTicket).slice(0, RECENT_TICKETS_LIMIT) : [];
  } catch {
    return [];
  }
}

function persist(items: RecentTicket[]): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  } catch {
    // Armazenamento indisponível (modo privado/cota): o recurso é opcional.
  }
  window.dispatchEvent(new CustomEvent(UPDATE_EVENT));
}

export function recordRecentTicket(ticket: Ticket): void {
  const items = mergeRecent(readRecentTickets(), recentFromTicket(ticket));
  persist(items);
}

export function clearRecentTickets(): void {
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignora indisponibilidade do armazenamento.
  }
  window.dispatchEvent(new CustomEvent(UPDATE_EVENT));
}

/** Hook reativo ao histórico local (inclui atualização entre abas). */
export function useRecentTickets(): {
  items: RecentTicket[];
  clear: () => void;
} {
  const [items, setItems] = useState<RecentTicket[]>(() => readRecentTickets());

  useEffect(() => {
    const sync = () => setItems(readRecentTickets());
    window.addEventListener(UPDATE_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(UPDATE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return { items, clear: clearRecentTickets };
}
