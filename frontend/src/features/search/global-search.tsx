/**
 * Pesquisa global (command palette) — Fase 6.
 *
 * Acessível em todas as telas autenticadas pelo cabeçalho ou por Ctrl/⌘+K.
 * Os resultados vêm de `/tickets/quick-search` (payload enxuto, limite de 8) e
 * são navegáveis por teclado. Enter abre o atendimento selecionado; sem seleção
 * (ou pelo rodapé) abre a página de pesquisa avançada com o termo preservado.
 */
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowRight, CornerDownLeft, Search, UserRound } from "lucide-react";

import { ticketsService } from "@/services/tickets.service";
import { ApiError } from "@/lib/api";
import { highlightParts } from "@/lib/search";
import { useDebounced } from "@/lib/use-debounced";
import { formatDateTime } from "@/lib/utils";
import { LabelChip, StatusChip } from "@/components/chips";
import { Spinner } from "@/components/spinner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { TicketSearchItem } from "@/types";

function Highlighted({ text, term }: { text: string; term: string }) {
  return (
    <>
      {highlightParts(text, term).map((part, index) =>
        part.match ? (
          <mark
            key={index}
            className="rounded-md bg-primary/20 px-0.5 text-foreground"
            data-testid="search-highlight"
          >
            {part.text}
          </mark>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </>
  );
}

function ResultRow({
  item,
  term,
  active,
  onHover,
  onSelect,
}: {
  item: TicketSearchItem;
  term: string;
  active: boolean;
  onHover: () => void;
  onSelect: () => void;
}) {
  return (
    <li role="none">
      <button
        type="button"
        id={`quick-result-${item.id}`}
        role="option"
        aria-selected={active}
        data-testid="quick-result"
        onMouseEnter={onHover}
        onClick={onSelect}
        className={cn(
          "flex w-full flex-col gap-1 rounded-md px-3 py-2.5 text-left outline-none transition-colors",
          active ? "bg-accent text-accent-foreground" : "hover:bg-muted/60",
        )}
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-sm font-semibold text-primary">
            <Highlighted text={item.number} term={term} />
          </span>
          <StatusChip status={item.status} />
          <LabelChip label={item.label} />
          <span className="ml-auto text-xs text-muted-foreground">
            {formatDateTime(item.updated_at)}
          </span>
        </div>
        <p className="truncate text-sm font-medium">
          <Highlighted
            text={item.client.trade_name || item.client.legal_name}
            term={term}
          />
          {item.client.trade_name && (
            <span className="ml-2 text-xs font-normal text-muted-foreground">
              {item.client.legal_name}
            </span>
          )}
        </p>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <UserRound className="size-3" />
            <Highlighted text={item.requester} term={term} />
          </span>
          <span>{item.assignee ? item.assignee.name : "Sem responsável"}</span>
          {item.sprint && <span>Sprint: {item.sprint.name}</span>}
        </div>
        {item.description_snippet && (
          <p className="line-clamp-2 text-xs text-muted-foreground">
            <Highlighted text={item.description_snippet} term={term} />
          </p>
        )}
      </button>
    </li>
  );
}

export function GlobalSearch({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const navigate = useNavigate();
  const [term, setTerm] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const debounced = useDebounced(term, 250);
  const normalized = debounced.trim();

  const { data, isLoading, isFetching, isError, error } = useQuery({
    queryKey: ["tickets", "quick-search", normalized],
    queryFn: () => ticketsService.quickSearch(normalized, { limit: 8 }),
    enabled: open && normalized.length >= 2,
    placeholderData: keepPreviousData,
    staleTime: 10_000,
  });

  const items = useMemo(() => data?.items ?? [], [data]);
  const total = data?.total ?? 0;
  const safeIndex = Math.min(activeIndex, Math.max(items.length - 1, 0));

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => inputRef.current?.focus(), 30);
    return () => window.clearTimeout(timer);
  }, [open]);

  function handleOpenChange(next: boolean) {
    if (!next) {
      setTerm("");
      setActiveIndex(0);
    }
    onOpenChange(next);
  }

  function handleTermChange(value: string) {
    setTerm(value);
    setActiveIndex(0);
  }

  useEffect(() => {
    if (!open) return;
    const active = document.getElementById(`quick-result-${items[safeIndex]?.id ?? ""}`);
    active?.scrollIntoView({ block: "nearest" });
  }, [open, safeIndex, items]);

  function openTicket(id: string) {
    handleOpenChange(false);
    navigate(`/tickets/${id}`);
  }

  function openFullSearch() {
    const query = normalized;
    handleOpenChange(false);
    navigate(query ? `/search?q=${encodeURIComponent(query)}` : "/search");
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (items.length > 0) setActiveIndex(Math.min(safeIndex + 1, items.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (items.length > 0) setActiveIndex(Math.max(safeIndex - 1, 0));
    } else if (event.key === "Enter") {
      event.preventDefault();
      const item = items[safeIndex];
      if (item) openTicket(item.id);
      else if (normalized.length > 0) openFullSearch();
    } else if (event.key === "Escape") {
      event.preventDefault();
      handleOpenChange(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent
        className="top-[10vh] max-w-2xl translate-y-0 gap-0 overflow-hidden p-0 sm:max-w-2xl"
        showCloseButton={false}
      >
        <DialogTitle className="sr-only">Pesquisa global de atendimentos</DialogTitle>
        <DialogDescription className="sr-only">
          Pesquise por número, cliente, CNPJ, solicitante ou descrição. Use as setas para
          navegar e Enter para abrir.
        </DialogDescription>

        <div className="flex items-center gap-2 border-b px-4">
          <Search className="size-4 shrink-0 text-muted-foreground" aria-hidden />
          <Input
            ref={inputRef}
            data-testid="global-search-input"
            role="combobox"
            aria-expanded={open}
            aria-controls="quick-search-results"
            aria-autocomplete="list"
            aria-activedescendant={
              items[safeIndex] ? `quick-result-${items[safeIndex]!.id}` : undefined
            }
            aria-label="Pesquisar atendimentos"
            placeholder="Pesquisar número, cliente, CNPJ, solicitante ou descrição..."
            value={term}
            onChange={(event) => handleTermChange(event.target.value)}
            onKeyDown={handleKeyDown}
            className="h-12 border-0 bg-transparent px-0 text-base shadow-none focus-visible:ring-0"
            autoComplete="off"
          />
          {isFetching && normalized.length >= 2 && (
            <Spinner className="size-4 text-muted-foreground" />
          )}
          <kbd className="hidden shrink-0 rounded-md border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground sm:inline">
            Esc
          </kbd>
        </div>

        <div className="max-h-[60vh] overflow-y-auto p-2">
          {normalized.length < 2 && (
            <div className="px-3 py-10 text-center text-sm text-muted-foreground">
              Digite ao menos 2 caracteres para pesquisar.
            </div>
          )}

          {normalized.length >= 2 && isError && (
            <div
              className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive"
              role="alert"
            >
              {error instanceof ApiError ? error.message : "Erro ao pesquisar atendimentos."}
            </div>
          )}

          {normalized.length >= 2 && isLoading && !data && (
            <div className="flex items-center justify-center gap-2 py-10 text-sm text-muted-foreground">
              <Spinner className="size-5" />
              Pesquisando...
            </div>
          )}

          {normalized.length >= 2 && data && items.length === 0 && (
            <div className="px-3 py-10 text-center text-sm text-muted-foreground">
              Nenhum atendimento encontrado para “{normalized}”.
            </div>
          )}

          {items.length > 0 && (
            <ul
              ref={listRef}
              id="quick-search-results"
              role="listbox"
              aria-label="Resultados da pesquisa"
              className="space-y-1"
            >
              {items.map((item, index) => (
                <ResultRow
                  key={item.id}
                  item={item}
                  term={normalized}
                  active={index === safeIndex}
                  onHover={() => setActiveIndex(index)}
                  onSelect={() => openTicket(item.id)}
                />
              ))}
            </ul>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t bg-muted/30 px-4 py-2 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-3">
            <span className="inline-flex items-center gap-1">
              <CornerDownLeft className="size-3" /> abrir
            </span>
            <span className="hidden sm:inline">↑ ↓ navegar</span>
          </span>
          <Button
            variant="ghost"
            size="sm"
            className="h-7 text-xs"
            data-testid="view-all-results"
            onClick={openFullSearch}
          >
            {total > 0 ? `Ver todos os ${total} resultados` : "Pesquisa avançada"}
            <ArrowRight className="size-3.5" />
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
