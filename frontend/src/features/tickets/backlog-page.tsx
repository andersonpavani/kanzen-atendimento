/** Backlog geral: listagem de cards com pesquisa, filtros e ordenação. */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Inbox, Layers, Pencil, Plus, Search, UserRound, X } from "lucide-react";

import { ticketsService, type BacklogListParams } from "@/services/tickets.service";
import { usersService } from "@/services/users.service";
import { ApiError } from "@/lib/api";
import { SprintPickerDialog } from "@/features/sprints/sprint-picker-dialog";
import { LABEL_ORDER, labelName } from "@/lib/labels";
import { formatDateTime } from "@/lib/utils";
import { RichTextCardDescription } from "@/components/rich-text-preview";
import { useDebounced } from "@/lib/use-debounced";
import type { Ticket, TicketLabel } from "@/types";
import { LabelChip, StatusChip } from "@/components/chips";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";

const SORT_OPTIONS: { value: string; label: string }[] = [
  { value: "-created_at", label: "Mais recentes" },
  { value: "created_at", label: "Mais antigos" },
  { value: "number", label: "Número (crescente)" },
  { value: "-number", label: "Número (decrescente)" },
  { value: "requester", label: "Solicitante (A-Z)" },
  { value: "client", label: "Cliente (A-Z)" },
];

function TicketCard({
  ticket,
  selected,
  onToggle,
}: {
  ticket: Ticket;
  selected: boolean;
  onToggle: (ticketId: string) => void;
}) {
  const navigate = useNavigate();

  return (
    <article
      role="link"
      tabIndex={0}
      onClick={() => navigate(`/tickets/${ticket.id}`)}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          navigate(`/tickets/${ticket.id}`);
        }
      }}
      className={
        "group relative cursor-pointer rounded-md border bg-card p-4 shadow-sm transition-shadow outline-none hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring/50" +
        (selected ? " border-primary ring-1 ring-primary/30" : "")
      }
    >
      <label
        className="absolute top-3 right-3 z-10 flex cursor-pointer items-center"
        onClick={(event) => event.stopPropagation()}
      >
        <input
          type="checkbox"
          className="size-4 accent-primary"
          checked={selected}
          aria-label={`Selecionar ${ticket.number}`}
          onChange={() => onToggle(ticket.id)}
        />
      </label>

      <div className="flex items-start justify-between gap-2 pr-6">
        <div className="min-w-0">
          <p className="font-mono text-sm font-semibold text-primary">{ticket.number}</p>
          <p className="truncate text-sm font-medium">
            {ticket.client.trade_name || ticket.client.legal_name}
          </p>
        </div>
        <LabelChip label={ticket.label} />
      </div>

      <p className="mt-2 text-sm text-muted-foreground">
        <span className="font-medium text-foreground">Solicitante:</span> {ticket.requester}
      </p>

      <RichTextCardDescription
        content={ticket.description}
        className="mt-1"
        previewClassName="line-clamp-2"
      />

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1">
          <UserRound className="size-3.5" />
          {ticket.assignee ? ticket.assignee.name : "Sem responsável"}
        </span>
        <span>{formatDateTime(ticket.created_at)}</span>
        <StatusChip status={ticket.status} className="ml-auto" />
      </div>

      <div className="mt-3 flex justify-end gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
        <Button
          variant="ghost"
          size="sm"
          onClick={(event) => {
            event.stopPropagation();
            navigate(`/tickets/${ticket.id}/edit`);
          }}
        >
          <Pencil className="size-4" />
          Editar
        </Button>
      </div>
    </article>
  );
}

export function BacklogPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [label, setLabel] = useState("all");
  const [assignee, setAssignee] = useState("all");
  const [sort, setSort] = useState("-created_at");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [transferOpen, setTransferOpen] = useState(false);
  const [transferError, setTransferError] = useState<string | null>(null);
  const debouncedSearch = useDebounced(search);

  const { data: users } = useQuery({
    queryKey: ["users", "active", { limit: 100 }],
    queryFn: () => usersService.list({ limit: 100, is_active: true, sort: "name" }),
  });

  const params: BacklogListParams = {
    page,
    limit: 12,
    search: debouncedSearch.trim() || undefined,
    label: label === "all" ? undefined : (label as TicketLabel),
    assignee_id: assignee === "all" ? undefined : assignee,
    sort,
  };

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["backlog", params],
    queryFn: () => ticketsService.backlog(params),
  });

  const transferMutation = useMutation({
    mutationFn: async (sprintId: string) => {
      const ids = [...selected];
      const failures: string[] = [];
      for (const ticketId of ids) {
        try {
          await ticketsService.moveToSprint(ticketId, sprintId);
        } catch (err) {
          failures.push(err instanceof ApiError ? err.message : ticketId);
        }
      }
      return { sprintId, moved: ids.length - failures.length, failures };
    },
    onSuccess: async ({ sprintId, moved, failures }) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["backlog"] }),
        queryClient.invalidateQueries({ queryKey: ["sprints"] }),
        queryClient.invalidateQueries({ queryKey: ["sprint-board"] }),
        queryClient.invalidateQueries({ queryKey: ["ticket"] }),
      ]);
      setTransferOpen(false);
      setTransferError(null);
      setSelected(new Set());
      if (failures.length === 0) {
        toast.success(`${moved} atendimento(s) movido(s) para a Sprint.`, {
          action: {
            label: "Abrir quadro",
            onClick: () => navigate(`/sprints/${sprintId}`),
          },
        });
      } else {
        toast.error(
          `${failures.length} atendimento(s) não puderam ser movidos. ${failures
            .slice(0, 2)
            .join(" ")}`,
        );
      }
    },
  });

  function toggleSelected(ticketId: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(ticketId)) next.delete(ticketId);
      else next.add(ticketId);
      return next;
    });
  }

  const hasFilters =
    debouncedSearch.trim() !== "" ||
    label !== "all" ||
    assignee !== "all" ||
    sort !== "-created_at";

  function resetFilters() {
    setSearch("");
    setLabel("all");
    setAssignee("all");
    setSort("-created_at");
    setPage(1);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold">
            <Inbox className="size-5 text-primary" />
            Backlog
          </h1>
          <p className="text-sm text-muted-foreground">
            Atendimentos pendentes de planejamento, independentes de sprints.
          </p>
        </div>
        <Button onClick={() => navigate("/tickets/new")}>
          <Plus className="size-4" />
          Novo atendimento
        </Button>
      </div>

      <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
        <div className="relative w-full lg:max-w-sm">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Pesquisar número, cliente, CNPJ, solicitante ou descrição"
            className="pl-9"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
          />
        </div>

        <Select
          value={label}
          onValueChange={(value) => {
            setLabel(value);
            setPage(1);
          }}
        >
          <SelectTrigger className="w-full lg:w-52">
            <SelectValue placeholder="Etiqueta" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todas as etiquetas</SelectItem>
            {LABEL_ORDER.map((code) => (
              <SelectItem key={code} value={code}>
                {labelName(code)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={assignee}
          onValueChange={(value) => {
            setAssignee(value);
            setPage(1);
          }}
        >
          <SelectTrigger className="w-full lg:w-56">
            <SelectValue placeholder="Responsável" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos os responsáveis</SelectItem>
            {(users?.items ?? []).map((user) => (
              <SelectItem key={user.id} value={user.id}>
                {user.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={sort}
          onValueChange={(value) => {
            setSort(value);
            setPage(1);
          }}
        >
          <SelectTrigger className="w-full lg:w-52">
            <SelectValue placeholder="Ordenação" />
          </SelectTrigger>
          <SelectContent>
            {SORT_OPTIONS.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        {hasFilters && (
          <Button variant="ghost" size="sm" onClick={resetFilters}>
            <X className="size-4" />
            Limpar
          </Button>
        )}
      </div>

      {selected.size > 0 && (
        <div className="flex flex-wrap items-center gap-3 rounded-md border border-primary/30 bg-primary/5 p-3 text-sm">
          <span className="font-medium">{selected.size} atendimento(s) selecionado(s)</span>
          <Button
            size="sm"
            onClick={() => {
              setTransferError(null);
              setTransferOpen(true);
            }}
          >
            <Layers className="size-4" />
            Mover para Sprint
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setSelected(new Set())}>
            <X className="size-4" />
            Limpar seleção
          </Button>
        </div>
      )}

      {isError && (
        <div className="rounded-md border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Erro ao carregar o backlog."}
        </div>
      )}

      {isLoading && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <div key={index} className="rounded-md border bg-card p-4">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="mt-3 h-4 w-3/4" />
              <Skeleton className="mt-2 h-4 w-1/2" />
              <Skeleton className="mt-4 h-4 w-full" />
            </div>
          ))}
        </div>
      )}

      {!isLoading && data && data.items.length === 0 && (
        <div className="flex flex-col items-center justify-center gap-2 rounded-md border border-dashed py-16 text-center">
          <Inbox className="size-8 text-muted-foreground" />
          <p className="font-medium">Nenhum atendimento no backlog.</p>
          <p className="text-sm text-muted-foreground">
            {hasFilters
              ? "Ajuste a pesquisa ou os filtros para encontrar atendimentos."
              : "Crie um atendimento para começar."}
          </p>
          {!hasFilters && (
            <Button className="mt-2" onClick={() => navigate("/tickets/new")}>
              <Plus className="size-4" />
              Novo atendimento
            </Button>
          )}
        </div>
      )}

      {!isLoading && data && data.items.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {data.items.map((ticket) => (
            <TicketCard
              key={ticket.id}
              ticket={ticket}
              selected={selected.has(ticket.id)}
              onToggle={toggleSelected}
            />
          ))}
        </div>
      )}

      {data && data.pages > 1 && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>
            Página {data.page} de {data.pages} — {data.total} atendimento(s)
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Anterior
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= data.pages}
              onClick={() => setPage((current) => current + 1)}
            >
              Próxima
            </Button>
          </div>
        </div>
      )}

      <SprintPickerDialog
        key={`transfer-${transferOpen}`}
        open={transferOpen}
        onOpenChange={(open) => {
          setTransferOpen(open);
          if (!open) setTransferError(null);
        }}
        title="Mover atendimentos para Sprint"
        description={`Os ${selected.size} atendimento(s) selecionado(s) entrarão em A fazer da Sprint escolhida, preservando o responsável.`}
        confirmLabel="Mover selecionados"
        pending={transferMutation.isPending}
        error={transferError}
        onConfirm={(sprintId) => transferMutation.mutate(sprintId)}
      />
    </div>
  );
}
