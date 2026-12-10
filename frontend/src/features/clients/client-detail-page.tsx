/** Detalhe do cliente: dados cadastrais + histórico de atendimentos. */
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Building2, Search, Ticket as TicketIcon, X } from "lucide-react";

import { clientsService } from "@/services/clients.service";
import { ticketsService, type ClientTicketListParams } from "@/services/tickets.service";
import { ApiError } from "@/lib/api";
import { LABEL_ORDER, labelName } from "@/lib/labels";
import { formatCnpj, formatDateTime } from "@/lib/utils";
import { useDebounced } from "@/lib/use-debounced";
import type { TicketLabel, TicketStatus } from "@/types";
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
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

function HistorySection({ clientId }: { clientId: string }) {
  const [search, setSearch] = useState("");
  const [label, setLabel] = useState("all");
  const [status, setStatus] = useState("all");
  const [sort, setSort] = useState("-created_at");
  const [includeCancelled, setIncludeCancelled] = useState(true);
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounced(search);

  const params: ClientTicketListParams = {
    page,
    limit: 10,
    search: debouncedSearch.trim() || undefined,
    label: label === "all" ? undefined : (label as TicketLabel),
    status: status === "all" ? undefined : (status as TicketStatus),
    include_cancelled: includeCancelled,
    sort,
  };

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["client-tickets", clientId, params],
    queryFn: () => ticketsService.clientTickets(clientId, params),
  });

  const hasFilters =
    debouncedSearch.trim() !== "" || label !== "all" || status !== "all" || sort !== "-created_at";

  return (
    <section className="space-y-4 rounded-lg border bg-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <TicketIcon className="size-4 text-primary" />
            Histórico de atendimentos
          </h2>
          <p className="text-sm text-muted-foreground">
            Pesquisa, filtros, ordenação e acesso direto a cada atendimento.
          </p>
        </div>

        <label className="flex items-center gap-2 text-sm">
          <Switch
            checked={includeCancelled}
            onCheckedChange={(value) => {
              setIncludeCancelled(value);
              setPage(1);
            }}
          />
          <span>Incluir cancelados</span>
        </label>
      </div>

      <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
        <div className="relative w-full lg:max-w-sm">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Pesquisar por número, solicitante ou descrição"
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
          <SelectTrigger className="w-full lg:w-48">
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
          value={status}
          onValueChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
        >
          <SelectTrigger className="w-full lg:w-48">
            <SelectValue placeholder="Situação" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todas as situações</SelectItem>
            <SelectItem value="BACKLOG">Backlog</SelectItem>
            <SelectItem value="TODO">A fazer</SelectItem>
            <SelectItem value="IN_PROGRESS">Em desenvolvimento</SelectItem>
            <SelectItem value="BLOCKED">Impedido</SelectItem>
            <SelectItem value="HOMOLOGATION">Em homologação</SelectItem>
            <SelectItem value="COMPLETED">Concluído</SelectItem>
            <SelectItem value="CANCELLED">Cancelado</SelectItem>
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
            <SelectItem value="-created_at">Mais recentes</SelectItem>
            <SelectItem value="created_at">Mais antigos</SelectItem>
            <SelectItem value="number">Número (crescente)</SelectItem>
            <SelectItem value="-number">Número (decrescente)</SelectItem>
          </SelectContent>
        </Select>

        {hasFilters && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSearch("");
              setLabel("all");
              setStatus("all");
              setSort("-created_at");
              setPage(1);
            }}
          >
            <X className="size-4" />
            Limpar
          </Button>
        )}
      </div>

      <div className="overflow-x-auto rounded-lg border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Número</TableHead>
              <TableHead>Solicitante</TableHead>
              <TableHead>Etiqueta</TableHead>
              <TableHead>Situação</TableHead>
              <TableHead>Responsável</TableHead>
              <TableHead>Criado em</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading &&
              Array.from({ length: 4 }).map((_, index) => (
                <TableRow key={index}>
                  <TableCell colSpan={6}>
                    <Skeleton className="h-5 w-full" />
                  </TableCell>
                </TableRow>
              ))}

            {isError && (
              <TableRow>
                <TableCell colSpan={6} className="py-8 text-center text-destructive">
                  {error instanceof ApiError ? error.message : "Erro ao carregar o histórico."}
                </TableCell>
              </TableRow>
            )}

            {data?.items.map((ticket) => (
              <TableRow key={ticket.id}>
                <TableCell>
                  <Link
                    to={`/tickets/${ticket.id}`}
                    className="font-mono text-sm font-semibold text-primary hover:underline"
                  >
                    {ticket.number}
                  </Link>
                </TableCell>
                <TableCell className="text-sm">{ticket.requester}</TableCell>
                <TableCell>
                  <LabelChip label={ticket.label} />
                </TableCell>
                <TableCell>
                  <StatusChip status={ticket.status} />
                </TableCell>
                <TableCell className="text-sm text-muted-foreground">
                  {ticket.assignee?.name ?? "—"}
                </TableCell>
                <TableCell className="text-sm text-muted-foreground">
                  {formatDateTime(ticket.created_at)}
                </TableCell>
              </TableRow>
            ))}

            {data && data.items.length === 0 && !isLoading && (
              <TableRow>
                <TableCell colSpan={6} className="py-10 text-center text-muted-foreground">
                  Nenhum atendimento encontrado para este cliente.
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>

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
    </section>
  );
}

export function ClientDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();

  const {
    data: client,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["client", id],
    queryFn: () => clientsService.get(id),
    enabled: Boolean(id),
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-72" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (isError || !client) {
    return (
      <div className="space-y-4">
        <p className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Cliente não encontrado."}
        </p>
        <Button variant="outline" onClick={() => navigate("/clients")}>
          <ArrowLeft className="size-4" />
          Voltar para clientes
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} title="Voltar">
            <ArrowLeft className="size-4" />
          </Button>
          <div>
            <h1 className="flex items-center gap-2 text-xl font-semibold">
              <Building2 className="size-5 text-primary" />
              {client.legal_name}
            </h1>
            <p className="text-sm text-muted-foreground">
              {client.trade_name ?? "Sem nome fantasia"} ·{" "}
              <span className="font-mono">{formatCnpj(client.cnpj)}</span>
            </p>
          </div>
        </div>

        <span
          className={
            client.is_active
              ? "inline-flex w-fit items-center rounded-full border border-emerald-200 bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700"
              : "inline-flex w-fit items-center rounded-full border border-red-200 bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700"
          }
        >
          {client.is_active ? "Ativo" : "Inativo"}
        </span>
      </div>

      <HistorySection clientId={client.id} />
    </div>
  );
}
