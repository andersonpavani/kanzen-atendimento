/**
 * Pesquisa avançada de atendimentos (Fase 6).
 *
 * Todos os filtros ficam na URL (`?q=...&status=...`), são combináveis e
 * sobrevivem a recarregamento/compartilhamento do link. A pesquisa textual é
 * enviada ao backend com debounce; a tabela usa paginação e ordenação.
 */
import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Search, SlidersHorizontal, X } from "lucide-react";

import { ticketsService, type TicketListParams } from "@/services/tickets.service";
import { clientsService } from "@/services/clients.service";
import { sprintsService } from "@/services/sprints.service";
import { usersService } from "@/services/users.service";
import { ApiError } from "@/lib/api";
import { LABEL_ORDER, LOCATION_NAMES, STATUS_NAMES, labelName } from "@/lib/labels";
import { useDebounced } from "@/lib/use-debounced";
import { formatDateTime } from "@/lib/utils";
import { LabelChip, StatusChip } from "@/components/chips";
import { Combobox, type ComboboxOption } from "@/components/combobox";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { TicketLabel, TicketLocation, TicketStatus } from "@/types";

const PAGE_SIZE = 20;

const SORT_OPTIONS = [
  { value: "-created_at", label: "Criação (mais recentes)" },
  { value: "created_at", label: "Criação (mais antigas)" },
  { value: "-updated_at", label: "Atualização (mais recentes)" },
  { value: "updated_at", label: "Atualização (mais antigas)" },
  { value: "-number", label: "Número (decrescente)" },
  { value: "number", label: "Número (crescente)" },
];

const STATUS_OPTIONS = Object.keys(STATUS_NAMES) as TicketStatus[];

function useFilterState() {
  const [searchParams, setSearchParams] = useSearchParams();

  function value(key: string): string {
    return searchParams.get(key) ?? "";
  }

  function update(key: string, next: string) {
    const params = new URLSearchParams(searchParams);
    if (next) params.set(key, next);
    else params.delete(key);
    params.delete("page");
    setSearchParams(params, { replace: true });
  }

  function setPage(page: number) {
    const params = new URLSearchParams(searchParams);
    if (page > 1) params.set("page", String(page));
    else params.delete("page");
    setSearchParams(params, { replace: true });
  }

  function clearAll() {
    const params = new URLSearchParams();
    const sort = searchParams.get("sort");
    if (sort && sort !== "-created_at") params.set("sort", sort);
    setSearchParams(params, { replace: true });
  }

  return { searchParams, value, update, setPage, clearAll };
}

function ActiveFilters({
  items,
  onRemove,
  onClear,
}: {
  items: { key: string; label: string }[];
  onRemove: (key: string) => void;
  onClear: () => void;
}) {
  if (items.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-muted/30 p-3 text-sm">
      <span className="font-medium">Filtros ativos:</span>
      {items.map((item) => (
        <span
          key={item.key}
          className="inline-flex items-center gap-1 rounded-full border bg-background px-2 py-0.5 text-xs"
        >
          {item.label}
          <button
            type="button"
            aria-label={`Remover filtro ${item.label}`}
            className="rounded-full text-muted-foreground hover:text-foreground"
            onClick={() => onRemove(item.key)}
          >
            <X className="size-3" />
          </button>
        </span>
      ))}
      <Button variant="ghost" size="sm" className="ml-auto h-7" onClick={onClear}>
        Limpar todos
      </Button>
    </div>
  );
}

export function SearchPage() {
  const navigate = useNavigate();
  const { searchParams, value, update, setPage, clearAll } = useFilterState();

  const q = value("q");
  const number = value("number");
  const requester = value("requester");
  const clientId = value("client_id");
  const sprintId = value("sprint_id");
  const label = value("label");
  const assigneeId = value("assignee_id");
  const location = value("location");
  const status = value("status");
  const createdFrom = value("created_from");
  const createdTo = value("created_to");
  const completedFrom = value("completed_from");
  const completedTo = value("completed_to");
  const sort = value("sort") || "-created_at";
  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);

  const debouncedQ = useDebounced(q, 300);
  const debouncedNumber = useDebounced(number, 300);
  const debouncedRequester = useDebounced(requester, 300);

  const [clientSearch, setClientSearch] = useState("");

  const params: TicketListParams = {
    page,
    limit: PAGE_SIZE,
    search: debouncedQ.trim() || undefined,
    number: debouncedNumber.trim() || undefined,
    requester: debouncedRequester.trim() || undefined,
    client_id: clientId || undefined,
    sprint_id: sprintId || undefined,
    label: (label || undefined) as TicketLabel | undefined,
    assignee_id: assigneeId || undefined,
    status: (status || undefined) as TicketStatus | undefined,
    location: (location || undefined) as TicketLocation | undefined,
    created_from: createdFrom || undefined,
    created_to: createdTo || undefined,
    completed_from: completedFrom || undefined,
    completed_to: completedTo || undefined,
    sort,
  };

  const { data, isLoading, isError, error, isFetching } = useQuery({
    queryKey: ["tickets", "advanced-search", params],
    queryFn: () => ticketsService.list(params),
  });

  const { data: users } = useQuery({
    queryKey: ["users", "active", { limit: 100 }],
    queryFn: () => usersService.list({ limit: 100, is_active: true, sort: "name" }),
  });
  const { data: sprints } = useQuery({
    queryKey: ["sprints", { limit: 100 }],
    queryFn: () => sprintsService.list({ limit: 100, sort: "-created_at" }),
  });
  const { data: clients, isLoading: clientsLoading } = useQuery({
    queryKey: ["clients", "search", clientSearch],
    queryFn: () =>
      clientsService.list({
        search: clientSearch.trim() || undefined,
        limit: 20,
        sort: "legal_name",
      }),
  });
  const { data: selectedClient } = useQuery({
    queryKey: ["client", clientId],
    queryFn: () => clientsService.get(clientId),
    enabled: Boolean(clientId),
  });

  const clientOptions: ComboboxOption[] = useMemo(
    () =>
      (clients?.items ?? []).map((client) => ({
        value: client.id,
        label: client.legal_name,
        description: client.trade_name ?? client.cnpj,
      })),
    [clients],
  );

  const activeFilters = useMemo(() => {
    const items: { key: string; label: string }[] = [];
    if (q) items.push({ key: "q", label: `Busca: ${q}` });
    if (number) items.push({ key: "number", label: `Número: ${number}` });
    if (requester) items.push({ key: "requester", label: `Solicitante: ${requester}` });
    if (clientId)
      items.push({
        key: "client_id",
        label: `Cliente: ${selectedClient?.legal_name ?? clientId}`,
      });
    if (sprintId)
      items.push({
        key: "sprint_id",
        label: `Sprint: ${sprints?.items.find((item) => item.id === sprintId)?.name ?? sprintId}`,
      });
    if (label) items.push({ key: "label", label: `Etiqueta: ${labelName(label as TicketLabel)}` });
    if (assigneeId)
      items.push({
        key: "assignee_id",
        label: `Responsável: ${users?.items.find((item) => item.id === assigneeId)?.name ?? assigneeId}`,
      });
    if (location)
      items.push({
        key: "location",
        label: `Local: ${LOCATION_NAMES[location as TicketLocation] ?? location}`,
      });
    if (status)
      items.push({
        key: "status",
        label: `Situação: ${STATUS_NAMES[status as TicketStatus] ?? status}`,
      });
    if (createdFrom) items.push({ key: "created_from", label: `Criado de: ${createdFrom}` });
    if (createdTo) items.push({ key: "created_to", label: `Criado até: ${createdTo}` });
    if (completedFrom)
      items.push({ key: "completed_from", label: `Concluído de: ${completedFrom}` });
    if (completedTo) items.push({ key: "completed_to", label: `Concluído até: ${completedTo}` });
    return items;
  }, [
    q,
    number,
    requester,
    clientId,
    sprintId,
    label,
    assigneeId,
    location,
    status,
    createdFrom,
    createdTo,
    completedFrom,
    completedTo,
    selectedClient,
    sprints,
    users,
  ]);

  const hasFilters = activeFilters.length > 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="ghost" size="icon" onClick={() => navigate(-1)} title="Voltar">
          <ArrowLeft className="size-4" />
        </Button>
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold">
            <Search className="size-5 text-primary" />
            Pesquisa avançada
          </h1>
          <p className="text-sm text-muted-foreground">
            Combine filtros para localizar qualquer atendimento, inclusive concluídos e
            cancelados.
          </p>
        </div>
      </div>

      <section className="space-y-3 rounded-lg border bg-card p-4" aria-label="Filtros">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          <div className="space-y-1 xl:col-span-2">
            <Label htmlFor="search-q">Pesquisa livre</Label>
            <div className="relative">
              <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                id="search-q"
                className="pl-9"
                placeholder="Número, cliente, CNPJ, solicitante ou descrição"
                value={q}
                onChange={(event) => update("q", event.target.value)}
                data-testid="advanced-search-q"
              />
            </div>
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-number">Número do atendimento</Label>
            <Input
              id="search-number"
              placeholder="ATD-2026-000123"
              value={number}
              onChange={(event) => update("number", event.target.value)}
            />
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-requester">Solicitante</Label>
            <Input
              id="search-requester"
              placeholder="Nome do solicitante"
              value={requester}
              onChange={(event) => update("requester", event.target.value)}
            />
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-client">Cliente</Label>
            <Combobox
              id="search-client"
              options={clientOptions}
              value={clientId || null}
              selectedLabel={selectedClient?.legal_name ?? null}
              loading={clientsLoading}
              allowClear
              placeholder="Todos os clientes"
              searchPlaceholder="Pesquisar cliente..."
              onSearchChange={setClientSearch}
              onChange={(value) => update("client_id", value ?? "")}
            />
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-label">Etiqueta</Label>
            <Select
              value={label || "all"}
              onValueChange={(value) => update("label", value === "all" ? "" : value)}
            >
              <SelectTrigger id="search-label">
                <SelectValue placeholder="Todas as etiquetas" />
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
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-sprint">Sprint</Label>
            <Select
              value={sprintId || "all"}
              onValueChange={(value) => update("sprint_id", value === "all" ? "" : value)}
            >
              <SelectTrigger id="search-sprint">
                <SelectValue placeholder="Todas as Sprints" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todas as Sprints</SelectItem>
                {(sprints?.items ?? []).map((sprint) => (
                  <SelectItem key={sprint.id} value={sprint.id}>
                    {sprint.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-assignee">Responsável</Label>
            <Select
              value={assigneeId || "all"}
              onValueChange={(value) => update("assignee_id", value === "all" ? "" : value)}
            >
              <SelectTrigger id="search-assignee">
                <SelectValue placeholder="Todos os responsáveis" />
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
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-location">Local</Label>
            <Select
              value={location || "all"}
              onValueChange={(value) => update("location", value === "all" ? "" : value)}
            >
              <SelectTrigger id="search-location">
                <SelectValue placeholder="Backlog e Sprints" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Backlog e Sprints</SelectItem>
                <SelectItem value="BACKLOG">Backlog</SelectItem>
                <SelectItem value="SPRINT">Sprint</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1">
            <Label htmlFor="search-status">Situação</Label>
            <Select
              value={status || "all"}
              onValueChange={(value) => update("status", value === "all" ? "" : value)}
            >
              <SelectTrigger id="search-status">
                <SelectValue placeholder="Todas as situações" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todas as situações</SelectItem>
                {STATUS_OPTIONS.map((item) => (
                  <SelectItem key={item} value={item}>
                    {STATUS_NAMES[item]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1">
            <Label htmlFor="created-from">Criado de</Label>
            <Input
              id="created-from"
              type="date"
              value={createdFrom}
              onChange={(event) => update("created_from", event.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="created-to">Criado até</Label>
            <Input
              id="created-to"
              type="date"
              value={createdTo}
              onChange={(event) => update("created_to", event.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="completed-from">Concluído de</Label>
            <Input
              id="completed-from"
              type="date"
              value={completedFrom}
              onChange={(event) => update("completed_from", event.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="completed-to">Concluído até</Label>
            <Input
              id="completed-to"
              type="date"
              value={completedTo}
              onChange={(event) => update("completed_to", event.target.value)}
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <SlidersHorizontal className="size-4 text-muted-foreground" />
          <Select value={sort} onValueChange={(value) => update("sort", value)}>
            <SelectTrigger className="w-full sm:w-64" aria-label="Ordenação">
              <SelectValue />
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
            <Button variant="ghost" size="sm" onClick={clearAll}>
              <X className="size-4" />
              Limpar filtros
            </Button>
          )}
          {isFetching && <span className="text-xs text-muted-foreground">Atualizando...</span>}
        </div>
      </section>

      <ActiveFilters
        items={activeFilters}
        onRemove={(key) => update(key, "")}
        onClear={clearAll}
      />

      {isError && (
        <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Erro ao pesquisar atendimentos."}
        </div>
      )}

      {isLoading && (
        <div className="space-y-2 rounded-lg border bg-card p-4">
          {Array.from({ length: 6 }).map((_, index) => (
            <Skeleton key={index} className="h-9 w-full" />
          ))}
        </div>
      )}

      {!isLoading && data && data.items.length === 0 && (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed py-16 text-center">
          <Search className="size-8 text-muted-foreground" />
          <p className="font-medium">Nenhum atendimento encontrado.</p>
          <p className="text-sm text-muted-foreground">
            {hasFilters
              ? "Ajuste a pesquisa ou remova alguns filtros."
              : "Ainda não há atendimentos cadastrados."}
          </p>
          {hasFilters && (
            <Button variant="outline" size="sm" onClick={clearAll}>
              Limpar filtros
            </Button>
          )}
        </div>
      )}

      {!isLoading && data && data.items.length > 0 && (
        <>
          <div className="overflow-x-auto rounded-lg border bg-card">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Número</TableHead>
                  <TableHead>Cliente</TableHead>
                  <TableHead className="hidden lg:table-cell">Solicitante</TableHead>
                  <TableHead>Etiqueta</TableHead>
                  <TableHead>Situação</TableHead>
                  <TableHead className="hidden md:table-cell">Responsável</TableHead>
                  <TableHead className="hidden xl:table-cell">Sprint</TableHead>
                  <TableHead className="hidden sm:table-cell">Criado em</TableHead>
                  <TableHead className="hidden lg:table-cell">Atualizado em</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.items.map((ticket) => (
                  <TableRow
                    key={ticket.id}
                    className="cursor-pointer"
                    onClick={() => navigate(`/tickets/${ticket.id}`)}
                  >
                    <TableCell>
                      <Link
                        to={`/tickets/${ticket.id}`}
                        className="font-mono text-sm font-semibold text-primary hover:underline"
                        onClick={(event) => event.stopPropagation()}
                      >
                        {ticket.number}
                      </Link>
                    </TableCell>
                    <TableCell className="max-w-56">
                      <p className="truncate text-sm font-medium">
                        {ticket.client.trade_name || ticket.client.legal_name}
                      </p>
                      {ticket.client.trade_name && (
                        <p className="truncate text-xs text-muted-foreground">
                          {ticket.client.legal_name}
                        </p>
                      )}
                    </TableCell>
                    <TableCell className="hidden max-w-48 lg:table-cell">
                      <span className="block truncate text-sm">{ticket.requester}</span>
                    </TableCell>
                    <TableCell>
                      <LabelChip label={ticket.label} />
                    </TableCell>
                    <TableCell>
                      <StatusChip status={ticket.status} />
                    </TableCell>
                    <TableCell className="hidden md:table-cell">
                      <span className="text-sm">
                        {ticket.assignee?.name ?? "—"}
                      </span>
                    </TableCell>
                    <TableCell className="hidden xl:table-cell">
                      <span className="text-sm">{ticket.sprint?.name ?? "—"}</span>
                    </TableCell>
                    <TableCell className="hidden text-sm sm:table-cell">
                      {formatDateTime(ticket.created_at)}
                    </TableCell>
                    <TableCell className="hidden text-sm lg:table-cell">
                      {formatDateTime(ticket.updated_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
            <span>
              Página {data.page} de {data.pages} — {data.total} atendimento(s)
            </span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage(page - 1)}
              >
                Anterior
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= data.pages}
                onClick={() => setPage(page + 1)}
              >
                Próxima
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
