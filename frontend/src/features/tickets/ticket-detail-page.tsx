/** Detalhe do atendimento: dados, relacionamentos e linha do tempo. */
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Ban, Calendar, Link2, Pencil, Plus, Trash2, UserRound } from "lucide-react";

import { ticketsService } from "@/services/tickets.service";
import { commentsService } from "@/services/comments.service";
import { attachmentsService } from "@/services/attachments.service";
import { ApiError } from "@/lib/api";
import { LOCATION_NAMES, SPRINT_STATUS_NAMES, labelName } from "@/lib/labels";
import { richTextToPlainText, truncatePlainText } from "@/lib/richtext";
import { recordRecentTicket } from "@/lib/recent-tickets";
import { toTimelineEntry } from "@/lib/timeline";
import { formatDateTime } from "@/lib/utils";
import type { RelatedTicket, Ticket } from "@/types";
import { LabelChip, StatusChip } from "@/components/chips";
import { Combobox, type ComboboxOption } from "@/components/combobox";
import { RichTextView } from "@/components/rich-text-editor";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { TicketFlowActions } from "@/features/tickets/ticket-flow-actions";
import { CommentsSection } from "@/features/tickets/comments-section";
import { AttachmentsSection } from "@/features/tickets/attachments-section";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";

function InfoItem({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 text-sm">{value}</dd>
    </div>
  );
}

function CancelDialog({
  open,
  onOpenChange,
  ticket,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  ticket: Ticket;
}) {
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => ticketsService.cancel(ticket.id, reason),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["ticket", ticket.id] });
      await queryClient.invalidateQueries({ queryKey: ["backlog"] });
      await queryClient.invalidateQueries({ queryKey: ["events", ticket.id] });
      await queryClient.invalidateQueries({ queryKey: ["sprint-board"] });
      await queryClient.invalidateQueries({ queryKey: ["sprints"] });
      toast.success("Atendimento cancelado.");
      setReason("");
      setError(null);
      onOpenChange(false);
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Erro ao cancelar o atendimento.");
    },
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        onOpenChange(next);
        if (!next) setError(null);
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Cancelar {ticket.number}</DialogTitle>
          <DialogDescription>
            O atendimento será mantido no histórico com status cancelado. A justificativa é
            obrigatória e ficará registrada na linha do tempo.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-2">
          <Label htmlFor="cancel-reason">Justificativa *</Label>
          <Textarea
            id="cancel-reason"
            value={reason}
            placeholder="Explique o motivo do cancelamento"
            onChange={(event) => setReason(event.target.value)}
          />
          {error && <p className="text-sm text-destructive">{error}</p>}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Voltar
          </Button>
          <Button
            variant="destructive"
            disabled={mutation.isPending || reason.trim().length === 0}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending ? "Cancelando..." : "Confirmar cancelamento"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function RelationsSection({ ticket }: { ticket: Ticket }) {
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<RelatedTicket | null>(null);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["relations", ticket.id],
    queryFn: () => ticketsService.relations(ticket.id),
  });

  const { data: results, isLoading: searching } = useQuery({
    queryKey: ["tickets", "combo", { search }],
    queryFn: () => ticketsService.list({ search: search.trim(), limit: 10 }),
    enabled: adding && search.trim().length >= 2,
  });

  const options: ComboboxOption[] = (results?.items ?? [])
    .filter((item) => item.id !== ticket.id)
    .map((item) => ({
      value: item.id,
      label: `${item.number} — ${item.client.legal_name}`,
      description: truncatePlainText(richTextToPlainText(item.description), 80),
    }));

  const addMutation = useMutation({
    mutationFn: (targetId: string) => ticketsService.addRelation(ticket.id, targetId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["relations", ticket.id] });
      await queryClient.invalidateQueries({ queryKey: ["events", ticket.id] });
      toast.success("Relacionamento criado.");
      setAdding(false);
      setSearch("");
      setSelected(null);
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : "Erro ao criar relacionamento.");
    },
  });

  const removeMutation = useMutation({
    mutationFn: (relationId: string) => ticketsService.removeRelation(ticket.id, relationId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["relations", ticket.id] });
      await queryClient.invalidateQueries({ queryKey: ["events", ticket.id] });
      toast.success("Relacionamento removido.");
      setConfirming(null);
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : "Erro ao remover relacionamento.");
    },
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          Vínculos são bidirecionais e podem envolver atendimentos de outros clientes.
        </p>
        <Button
          size="sm"
          variant={adding ? "outline" : "default"}
          onClick={() => setAdding(!adding)}
        >
          {adding ? "Fechar" : <Plus className="size-4" />}
          {adding ? undefined : "Relacionar"}
        </Button>
      </div>

      {adding && (
        <div className="space-y-2 rounded-md border bg-muted/30 p-3">
          <Label htmlFor="relation-search">Pesquisar atendimento</Label>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <Combobox
              className="flex-1"
              id="relation-search"
              options={options}
              value={selected}
              loading={searching}
              placeholder="Número, cliente ou descrição"
              searchPlaceholder="Digite ao menos 2 caracteres"
              emptyText={
                search.trim().length < 2
                  ? "Digite ao menos 2 caracteres."
                  : "Nenhum atendimento encontrado."
              }
              onChange={setSelected}
              onSearchChange={setSearch}
            />
            <Button
              disabled={!selected || addMutation.isPending}
              onClick={() => selected && addMutation.mutate(selected)}
            >
              {addMutation.isPending ? "Vinculando..." : "Vincular"}
            </Button>
          </div>
        </div>
      )}

      {isLoading && <Skeleton className="h-16 w-full" />}

      {isError && (
        <p className="text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Erro ao carregar relacionamentos."}
        </p>
      )}

      {data && data.length === 0 && (
        <div className="flex flex-col items-center gap-2 rounded-md border border-dashed py-10 text-center">
          <Link2 className="size-6 text-muted-foreground" />
          <p className="text-sm font-medium">Nenhum relacionamento.</p>
          <p className="text-xs text-muted-foreground">
            Use "Relacionar" para vincular a outro atendimento.
          </p>
        </div>
      )}

      {data && data.length > 0 && (
        <ul className="divide-y rounded-md border">
          {data.map((relation) => (
            <li key={relation.relation_id} className="flex items-center gap-3 p-3">
              <Link2 className="size-4 shrink-0 text-muted-foreground" />
              <div className="min-w-0 flex-1">
                <Link
                  to={`/tickets/${relation.ticket.id}`}
                  className="font-mono text-sm font-semibold text-primary hover:underline"
                >
                  {relation.ticket.number}
                </Link>
                <p className="truncate text-sm">{relation.ticket.client.legal_name}</p>
                <p className="truncate text-xs text-muted-foreground">
                  {relation.ticket.requester} · {labelName(relation.ticket.label)}
                </p>
              </div>
              <StatusChip status={relation.ticket.status} />
              <Button
                variant="ghost"
                size="icon"
                title="Remover vínculo"
                disabled={removeMutation.isPending}
                onClick={() => setConfirming(relation)}
              >
                <Trash2 className="size-4" />
              </Button>
            </li>
          ))}
        </ul>
      )}

      <Dialog open={confirming !== null} onOpenChange={(open) => !open && setConfirming(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Remover relacionamento</DialogTitle>
            <DialogDescription>
              O vínculo com {confirming?.ticket.number} será removido. Nenhum dos atendimentos é
              excluído e a ação fica registrada na linha do tempo dos dois.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirming(null)}>
              Voltar
            </Button>
            <Button
              variant="destructive"
              disabled={removeMutation.isPending}
              onClick={() => confirming && removeMutation.mutate(confirming.relation_id)}
            >
              {removeMutation.isPending ? "Removendo..." : "Remover vínculo"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function TimelineSection({ ticket }: { ticket: Ticket }) {
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["events", ticket.id, { page }],
    queryFn: () => ticketsService.events(ticket.id, { page, limit: 20, order: "asc" }),
  });

  const entries = (data?.items ?? []).map(toTimelineEntry);

  return (
    <div className="space-y-4">
      {isLoading && (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <div key={index} className="flex gap-3">
              <Skeleton className="size-8 rounded-md" />
              <div className="flex-1 space-y-2">
                <Skeleton className="h-4 w-1/3" />
                <Skeleton className="h-4 w-2/3" />
              </div>
            </div>
          ))}
        </div>
      )}

      {isError && (
        <p className="text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Erro ao carregar a linha do tempo."}
        </p>
      )}

      {data && entries.length === 0 && (
        <p className="text-sm text-muted-foreground">Nenhum evento registrado.</p>
      )}

      {entries.length > 0 && (
        <ol className="relative space-y-5 border-l pl-6">
          {entries.map((entry) => {
            const Icon = entry.icon;
            return (
              <li key={entry.id} className="relative">
                <span className="absolute top-0.5 -left-[3.15rem] flex size-7 items-center justify-center rounded-md border bg-background text-primary">
                  <Icon className="size-3.5" />
                </span>
                <div className="rounded-md border bg-card p-3">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                    <p className="text-sm">
                      <span className="font-semibold">{entry.userName}</span>{" "}
                      <span className="text-muted-foreground">{entry.description}</span>
                    </p>
                    <time
                      className="text-xs text-muted-foreground"
                      dateTime={entry.createdAt}
                      title={entry.createdAt}
                    >
                      {formatDateTime(entry.createdAt)}
                    </time>
                  </div>
                  <p className="mt-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    {entry.title}
                  </p>
                  {entry.details.length > 0 && (
                    <ul className="mt-1 space-y-0.5 text-xs text-muted-foreground">
                      {entry.details.map((detail) => (
                        <li key={detail}>{detail}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      )}

      {data && data.pages > 1 && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>
            Página {data.page} de {data.pages}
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
    </div>
  );
}

export function TicketDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const [cancelOpen, setCancelOpen] = useState(false);

  const {
    data: ticket,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["ticket", id],
    queryFn: () => ticketsService.get(id),
    enabled: Boolean(id),
  });

  // Contadores das abas: usam as mesmas query keys das seções, então
  // compartilham o cache e são atualizados pelas invalidações existentes.
  const { data: commentsPage } = useQuery({
    queryKey: ["comments", id, { page: 1 }],
    queryFn: () => commentsService.list(id, { page: 1, limit: 20 }),
    enabled: Boolean(id),
  });
  const { data: attachments } = useQuery({
    queryKey: ["attachments", id],
    queryFn: () => attachmentsService.list(id),
    enabled: Boolean(id),
  });
  const { data: relations } = useQuery({
    queryKey: ["relations", id],
    queryFn: () => ticketsService.relations(id),
    enabled: Boolean(id),
  });

  const commentsCount = commentsPage?.total ?? 0;
  const attachmentsCount = attachments?.length ?? 0;
  const relationsCount = relations?.length ?? 0;

  // Registra o acesso para o menu de atendimentos recentes (localStorage).
  useEffect(() => {
    if (ticket) recordRecentTicket(ticket);
  }, [ticket]);

  if (isLoading) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (isError || !ticket) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <p className="rounded-md border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Atendimento não encontrado."}
        </p>
        <Button variant="outline" onClick={() => navigate("/backlog")}>
          <ArrowLeft className="size-4" />
          Voltar ao backlog
        </Button>
      </div>
    );
  }

  const isCancelled = ticket.status === "CANCELLED";

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} title="Voltar">
            <ArrowLeft className="size-4" />
          </Button>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="font-mono text-xl font-semibold text-primary">{ticket.number}</h1>
              <StatusChip status={ticket.status} />
              <LabelChip label={ticket.label} />
              <span className="text-xs text-muted-foreground">
                {LOCATION_NAMES[ticket.location]}
              </span>
            </div>
            <p className="text-sm text-muted-foreground">{ticket.client.legal_name}</p>
          </div>
        </div>

        <div className="flex gap-2">
          <Button variant="outline" onClick={() => navigate(`/tickets/${ticket.id}/edit`)}>
            <Pencil className="size-4" />
            Editar
          </Button>
          {!isCancelled && (
            <Button variant="destructive" onClick={() => setCancelOpen(true)}>
              <Ban className="size-4" />
              Cancelar
            </Button>
          )}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <section className="space-y-4 rounded-md border bg-card p-4 lg:col-span-2">
          <div>
            <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
              Descrição
            </h2>
            <div className="mt-2">
              <RichTextView content={ticket.description} />
            </div>
          </div>

          <Separator />

          <dl className="grid gap-4 sm:grid-cols-2">
            <InfoItem label="Solicitante" value={ticket.requester} />
            <InfoItem
              label="Responsável"
              value={
                <span className="inline-flex items-center gap-1.5">
                  <UserRound className="size-3.5 text-muted-foreground" />
                  {ticket.assignee ? ticket.assignee.name : "Não atribuído"}
                </span>
              }
            />
            <InfoItem label="Cliente" value={ticket.client.legal_name} />
            <InfoItem
              label="CNPJ"
              value={<span className="font-mono">{ticket.client.cnpj}</span>}
            />
            <InfoItem
              label="Criado por"
              value={`${ticket.created_by.name} em ${formatDateTime(ticket.created_at)}`}
            />
            <InfoItem
              label="Atualizado em"
              value={
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="size-3.5 text-muted-foreground" />
                  {formatDateTime(ticket.updated_at)}
                </span>
              }
            />
            {ticket.completed_at && (
              <InfoItem label="Concluído em" value={formatDateTime(ticket.completed_at)} />
            )}
            {isCancelled && (
              <InfoItem
                label="Cancelado por"
                value={`${ticket.cancelled_by?.name ?? "—"} em ${
                  ticket.cancelled_at ? formatDateTime(ticket.cancelled_at) : "—"
                }`}
              />
            )}
            {isCancelled && ticket.cancellation_reason && (
              <InfoItem
                label="Justificativa do cancelamento"
                value={<span className="text-destructive">{ticket.cancellation_reason}</span>}
              />
            )}
          </dl>
        </section>

        <section className="space-y-3 rounded-md border bg-card p-4">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Resumo
          </h2>
          <dl className="space-y-3">
            <InfoItem label="Etiqueta" value={labelName(ticket.label)} />
            <InfoItem label="Situação" value={<StatusChip status={ticket.status} />} />
            <InfoItem label="Localização" value={LOCATION_NAMES[ticket.location]} />
            <InfoItem
              label="Sprint"
              value={
                ticket.sprint
                  ? `${ticket.sprint.name} (${SPRINT_STATUS_NAMES[ticket.sprint.status]})`
                  : "—"
              }
            />
            <InfoItem label="Número" value={<span className="font-mono">{ticket.number}</span>} />
            <InfoItem
              label="Sequência"
              value={`${ticket.sequence_number}º de ${ticket.sequence_year}`}
            />
            <InfoItem
              label="Relacionamentos"
              value={
                <span className="inline-flex items-center gap-1.5">
                  <Link2 className="size-3.5 text-muted-foreground" />
                  Consulte na aba própria
                </span>
              }
            />
          </dl>
        </section>
      </div>

      <TicketFlowActions ticket={ticket} />

      <section className="rounded-md border bg-card p-4">
        <Tabs defaultValue="timeline">
          <TabsList className="max-w-full overflow-x-auto">
            <TabsTrigger value="timeline">Linha do tempo</TabsTrigger>
            <TabsTrigger value="comments">
              Comentários
              {commentsCount > 0 && (
                <span
                  data-testid="tab-count-comments"
                  className="rounded-md bg-primary/10 px-1.5 py-0.5 text-[11px] leading-none font-semibold tabular-nums text-primary"
                >
                  {commentsCount}
                </span>
              )}
            </TabsTrigger>
            <TabsTrigger value="attachments">
              Anexos
              {attachmentsCount > 0 && (
                <span
                  data-testid="tab-count-attachments"
                  className="rounded-md bg-primary/10 px-1.5 py-0.5 text-[11px] leading-none font-semibold tabular-nums text-primary"
                >
                  {attachmentsCount}
                </span>
              )}
            </TabsTrigger>
            <TabsTrigger value="relations">
              Relacionamentos
              {relationsCount > 0 && (
                <span
                  data-testid="tab-count-relations"
                  className="rounded-md bg-primary/10 px-1.5 py-0.5 text-[11px] leading-none font-semibold tabular-nums text-primary"
                >
                  {relationsCount}
                </span>
              )}
            </TabsTrigger>
          </TabsList>
          <TabsContent value="timeline" className="mt-4">
            <TimelineSection ticket={ticket} />
          </TabsContent>
          <TabsContent value="comments" className="mt-4">
            <CommentsSection ticket={ticket} />
          </TabsContent>
          <TabsContent value="attachments" className="mt-4">
            <AttachmentsSection ticket={ticket} />
          </TabsContent>
          <TabsContent value="relations" className="mt-4">
            <RelationsSection ticket={ticket} />
          </TabsContent>
        </Tabs>
      </section>

      <CancelDialog open={cancelOpen} onOpenChange={setCancelOpen} ticket={ticket} />
    </div>
  );
}
