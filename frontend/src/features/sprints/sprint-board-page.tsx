/** Quadro Kanban de uma Sprint com cinco filas fixas e drag-and-drop (dnd-kit). */
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  closestCorners,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  GripVertical,
  Layers,
  Loader2,
  RotateCcw,
  Settings,
  UserRound,
} from "lucide-react";

import { sprintsService } from "@/services/sprints.service";
import { ticketsService } from "@/services/tickets.service";
import { useAuth } from "@/features/auth/auth-context";
import { ApiError } from "@/lib/api";
import {
  BOARD_COLUMN_NAMES,
  BOARD_STATUSES,
  SPRINT_STATUS_CHIP,
  SPRINT_STATUS_NAMES,
} from "@/lib/labels";
import { formatDateTime } from "@/lib/utils";
import { RichTextCardDescription } from "@/components/rich-text-preview";
import type {
  BoardStatus,
  SprintBoard,
  Ticket,
  TicketMoveInput,
  TicketReopenInput,
} from "@/types";
import { LabelChip } from "@/components/chips";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { AssigneeDialog } from "@/features/tickets/assignee-dialog";
import { ReopenDialog } from "@/features/tickets/reopen-dialog";

const BOARD_STATUS_SET = new Set<string>(BOARD_STATUSES);

function isBoardStatus(value: string): value is BoardStatus {
  return BOARD_STATUS_SET.has(value);
}

/** Aplica a movimentação no cache antes da resposta do backend. */
function optimisticMove(
  board: SprintBoard,
  ticketId: string,
  payload: TicketMoveInput,
): SprintBoard {
  const moving = board.columns
    .flatMap((column) => column.tickets)
    .find((ticket) => ticket.id === ticketId);
  if (!moving) return board;

  const sourceStatus = moving.status;
  const targetStatus = payload.target_status;
  const columns = board.columns.map((column) => ({
    ...column,
    tickets: column.tickets.filter((ticket) => ticket.id !== ticketId),
  }));

  const target = columns.find((column) => column.status === targetStatus);
  if (!target) return board;

  let index = target.tickets.length;
  if (payload.after_ticket_id) {
    const found = target.tickets.findIndex((ticket) => ticket.id === payload.after_ticket_id);
    if (found >= 0) index = found;
  } else if (payload.before_ticket_id) {
    const found = target.tickets.findIndex((ticket) => ticket.id === payload.before_ticket_id);
    if (found >= 0) index = found + 1;
  }

  target.tickets.splice(index, 0, { ...moving, status: targetStatus });

  const completedDelta =
    (targetStatus === "COMPLETED" ? 1 : 0) - (sourceStatus === "COMPLETED" ? 1 : 0);

  return {
    ...board,
    columns,
    sprint: {
      ...board.sprint,
      completed_tickets_count: Math.max(
        0,
        board.sprint.completed_tickets_count + completedDelta,
      ),
    },
  };
}

function SprintStatusBadge({ status }: { status: "OPEN" | "CLOSED" }) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        SPRINT_STATUS_CHIP[status],
      )}
    >
      {SPRINT_STATUS_NAMES[status]}
    </span>
  );
}

function TicketCardBody({ ticket }: { ticket: Ticket }) {
  return (
    <>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-mono text-sm font-semibold text-primary">{ticket.number}</p>
          <p className="truncate text-sm font-medium">
            {ticket.client.trade_name || ticket.client.legal_name}
          </p>
        </div>
        <LabelChip label={ticket.label} showName={false} />
      </div>
      <p className="mt-2 truncate text-xs text-muted-foreground">
        <span className="font-medium text-foreground">Solicitante:</span> {ticket.requester}
      </p>
      <RichTextCardDescription
        content={ticket.description}
        className="mt-1"
        previewClassName="line-clamp-2 text-xs"
        hint={false}
      />
      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1">
          <UserRound className="size-3.5" />
          {ticket.assignee ? ticket.assignee.name : "Sem responsável"}
        </span>
        <span className="inline-flex items-center gap-1">
          <CalendarDays className="size-3.5" />
          {formatDateTime(ticket.created_at)}
        </span>
      </div>
    </>
  );
}

function SortableTicketCard({
  ticket,
  readOnly,
  busy,
  onReopen,
}: {
  ticket: Ticket;
  readOnly: boolean;
  busy: boolean;
  onReopen: (ticket: Ticket) => void;
}) {
  const navigate = useNavigate();
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: ticket.id,
    data: { ticket },
    disabled: readOnly || busy,
  });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  return (
    <article
      ref={setNodeRef}
      style={style}
      role="link"
      tabIndex={0}
      onClick={() => navigate(`/tickets/${ticket.id}`)}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          navigate(`/tickets/${ticket.id}`);
        }
      }}
      className={cn(
        "group relative cursor-pointer rounded-md border bg-card p-3 shadow-sm outline-none transition-shadow hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring/50",
        isDragging && "opacity-50",
      )}
    >
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <TicketCardBody ticket={ticket} />
        </div>
        {!readOnly && (
          <button
            type="button"
            aria-label={`Mover ${ticket.number}`}
            className="mt-0.5 cursor-grab touch-none rounded-md p-1 text-muted-foreground opacity-60 hover:bg-muted hover:opacity-100 active:cursor-grabbing"
            onClick={(event) => event.stopPropagation()}
            {...attributes}
            {...listeners}
          >
            <GripVertical className="size-4" />
          </button>
        )}
      </div>

      {ticket.status === "COMPLETED" && !readOnly && (
        <div className="mt-2 flex justify-end border-t pt-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={(event) => {
              event.stopPropagation();
              onReopen(ticket);
            }}
          >
            <RotateCcw className="size-3.5" />
            Reabrir
          </Button>
        </div>
      )}
    </article>
  );
}

function BoardColumn({
  status,
  tickets,
  readOnly,
  busy,
  onReopen,
}: {
  status: BoardStatus;
  tickets: Ticket[];
  readOnly: boolean;
  busy: boolean;
  onReopen: (ticket: Ticket) => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: `column:${status}` });

  return (
    <section
      className={cn(
        "flex w-72 shrink-0 flex-col rounded-md border bg-muted/20 lg:w-auto",
        isOver && "border-primary/60 bg-primary/5",
      )}
    >
      <header className="flex items-center justify-between gap-2 border-b px-3 py-2">
        <h2 className="text-sm font-semibold">{BOARD_COLUMN_NAMES[status]}</h2>
        <span className="rounded-md bg-background px-2 py-0.5 text-xs text-muted-foreground">
          {tickets.length}
        </span>
      </header>

      <div
        ref={setNodeRef}
        className="flex max-h-[calc(100vh-19rem)] min-h-24 flex-1 flex-col gap-2 overflow-y-auto p-2"
      >
        <SortableContext
          items={tickets.map((ticket) => ticket.id)}
          strategy={verticalListSortingStrategy}
        >
          {tickets.map((ticket) => (
            <SortableTicketCard
              key={ticket.id}
              ticket={ticket}
              readOnly={readOnly}
              busy={busy}
              onReopen={onReopen}
            />
          ))}
        </SortableContext>

        {tickets.length === 0 && (
          <div className="flex flex-1 items-center justify-center rounded-md border border-dashed p-4 text-center text-xs text-muted-foreground">
            {readOnly ? "Nenhum card." : "Arraste um card para cá."}
          </div>
        )}
      </div>
    </section>
  );
}

function BoardCardPreview({ ticket }: { ticket: Ticket }) {
  return (
    <article className="w-72 cursor-grabbing rounded-md border bg-card p-3 shadow-lg">
      <TicketCardBody ticket={ticket} />
    </article>
  );
}

export function SprintBoardPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  const [activeId, setActiveId] = useState<string | null>(null);
  const [pendingAssignment, setPendingAssignment] = useState<{
    ticket: Ticket;
    payload: TicketMoveInput;
  } | null>(null);
  const [assignmentError, setAssignmentError] = useState<string | null>(null);
  const [reopening, setReopening] = useState<Ticket | null>(null);
  const [reopenError, setReopenError] = useState<string | null>(null);

  const {
    data: board,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["sprint-board", id],
    queryFn: () => sprintsService.board(id),
    enabled: Boolean(id),
  });

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const allTickets = useMemo(
    () =>
      new Map<string, Ticket>(
        (board?.columns ?? []).flatMap((column) =>
          column.tickets.map((ticket) => [ticket.id, ticket] as const),
        ),
      ),
    [board],
  );

  const activeTicket = activeId ? allTickets.get(activeId) : undefined;
  const readOnly = board?.sprint.status === "CLOSED";

  const moveMutation = useMutation({
    mutationFn: ({ ticketId, payload }: { ticketId: string; payload: TicketMoveInput }) =>
      ticketsService.move(ticketId, payload),
    onMutate: async ({ ticketId, payload }) => {
      // Atualização otimista: o card vai para a fila de destino antes da
      // resposta do servidor, evitando a animação de "voltar e depois ir".
      const previousBoard = queryClient.getQueryData<SprintBoard>(["sprint-board", id]);
      if (previousBoard) {
        queryClient.setQueryData(
          ["sprint-board", id],
          optimisticMove(previousBoard, ticketId, payload),
        );
      }
      await queryClient.cancelQueries({ queryKey: ["sprint-board", id] });
      return { previousBoard };
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["sprint-board", id] });
      await queryClient.invalidateQueries({ queryKey: ["sprint", id] });
      await queryClient.invalidateQueries({ queryKey: ["sprints"] });
      await queryClient.invalidateQueries({ queryKey: ["ticket"] });
      await queryClient.invalidateQueries({ queryKey: ["backlog"] });
      setPendingAssignment(null);
      setAssignmentError(null);
      toast.success("Card movimentado.");
    },
    onError: async (err, _variables, context) => {
      if (context?.previousBoard) {
        queryClient.setQueryData(["sprint-board", id], context.previousBoard);
      }
      const message = err instanceof ApiError ? err.message : "Não foi possível movimentar o card.";
      if (pendingAssignment) {
        setAssignmentError(message);
      } else {
        toast.error(message);
      }
      await queryClient.invalidateQueries({ queryKey: ["sprint-board", id] });
    },
  });

  const reopenMutation = useMutation({
    mutationFn: ({ ticketId, input }: { ticketId: string; input: TicketReopenInput }) =>
      ticketsService.reopen(ticketId, input),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["sprint-board", id] });
      await queryClient.invalidateQueries({ queryKey: ["sprint", id] });
      await queryClient.invalidateQueries({ queryKey: ["sprints"] });
      await queryClient.invalidateQueries({ queryKey: ["ticket"] });
      await queryClient.invalidateQueries({ queryKey: ["backlog"] });
      setReopening(null);
      setReopenError(null);
      toast.success("Atendimento reaberto.");
    },
    onError: (err) => {
      setReopenError(
        err instanceof ApiError ? err.message : "Não foi possível reabrir o atendimento.",
      );
    },
  });

  function columnTickets(status: BoardStatus, excludeId?: string): Ticket[] {
    const column = board?.columns.find((item) => item.status === status);
    return (column?.tickets ?? []).filter((ticket) => ticket.id !== excludeId);
  }

  function buildPayload(
    ticket: Ticket,
    targetStatus: BoardStatus,
    overTicketId: string | null,
  ): TicketMoveInput {
    const targetTickets = columnTickets(targetStatus, ticket.id);

    if (overTicketId) {
      const overIndex = targetTickets.findIndex((item) => item.id === overTicketId);
      if (overIndex >= 0) {
        if (ticket.status === targetStatus) {
          const current = board?.columns
            .find((column) => column.status === targetStatus)
            ?.tickets.findIndex((item) => item.id === ticket.id);
          const originalIndex = current ?? -1;
          if (originalIndex >= 0 && originalIndex <= overIndex) {
            // Movendo para baixo (inclusive uma posição): entra depois do card
            // sobreposto. A lista de destino já exclui o card em movimento.
            return {
              target_status: targetStatus,
              before_ticket_id: targetTickets[overIndex]!.id,
              after_ticket_id: targetTickets[overIndex + 1]?.id ?? null,
            };
          }
        }
        return {
          target_status: targetStatus,
          before_ticket_id: targetTickets[overIndex - 1]?.id ?? null,
          after_ticket_id: targetTickets[overIndex]!.id,
        };
      }
    }

    return {
      target_status: targetStatus,
      before_ticket_id: targetTickets.at(-1)?.id ?? null,
      after_ticket_id: null,
    };
  }

  function onDragStart(event: DragStartEvent) {
    setActiveId(String(event.active.id));
  }

  function onDragEnd(event: DragEndEvent) {
    setActiveId(null);
    const { active, over } = event;
    if (!over || readOnly) return;

    const ticket = allTickets.get(String(active.id));
    if (!ticket) return;

    const overId = String(over.id);
    let targetStatus: BoardStatus;
    let overTicketId: string | null = null;

    if (overId.startsWith("column:")) {
      const value = overId.slice("column:".length);
      if (!isBoardStatus(value)) return;
      targetStatus = value;
    } else {
      const overTicket = allTickets.get(overId);
      if (!overTicket || !isBoardStatus(overTicket.status)) return;
      targetStatus = overTicket.status;
      overTicketId = overTicket.id;
    }

    if (ticket.status === targetStatus && overTicketId === ticket.id) return;

    if (ticket.status === "COMPLETED" && targetStatus !== "COMPLETED") {
      toast.info("Atendimentos concluídos devem ser reabertos antes de voltar ao fluxo.");
      return;
    }

    const payload = buildPayload(ticket, targetStatus, overTicketId);

    if (targetStatus === "IN_PROGRESS" && !ticket.assignee) {
      setAssignmentError(null);
      setPendingAssignment({ ticket, payload });
      return;
    }

    moveMutation.mutate({ ticketId: ticket.id, payload });
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-80" />
        <div className="grid gap-3 lg:grid-cols-5">
          {BOARD_STATUSES.map((status) => (
            <Skeleton key={status} className="h-72 w-full" />
          ))}
        </div>
      </div>
    );
  }

  if (isError || !board) {
    return (
      <div className="space-y-4">
        <p className="rounded-md border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Sprint não encontrada."}
        </p>
        <Button variant="outline" onClick={() => navigate("/sprints")}>
          <ArrowLeft className="size-4" />
          Voltar para Sprints
        </Button>
      </div>
    );
  }

  const busy = moveMutation.isPending;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <Button variant="ghost" size="icon" onClick={() => navigate("/sprints")} title="Voltar">
            <ArrowLeft className="size-4" />
          </Button>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="flex items-center gap-2 text-xl font-semibold">
                <Layers className="size-5 text-primary" />
                {board.sprint.name}
              </h1>
              <SprintStatusBadge status={board.sprint.status} />
            </div>
            {board.sprint.description && (
              <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
                {board.sprint.description}
              </p>
            )}
            <p className="mt-1 text-xs text-muted-foreground">
              {board.sprint.tickets_count} atendimento(s) · {board.sprint.completed_tickets_count}{" "}
              concluído(s)
              {board.sprint.closed_at
                ? ` · Encerrada em ${formatDateTime(board.sprint.closed_at)}`
                : ""}
            </p>
          </div>
        </div>

        {isAdmin && (
          <Button variant="outline" onClick={() => navigate("/sprints")}>
            <Settings className="size-4" />
            Gerenciar Sprint
          </Button>
        )}
      </div>

      {readOnly && (
        <div className="rounded-md border bg-muted/40 p-3 text-sm text-muted-foreground">
          Esta Sprint está encerrada. O quadro permanece disponível apenas para consulta.
        </div>
      )}

      {busy && (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="size-4 animate-spin" />
          Confirmando movimentação no servidor...
        </div>
      )}

      <DndContext
        sensors={sensors}
        collisionDetection={closestCorners}
        onDragStart={onDragStart}
        onDragEnd={onDragEnd}
      >
        <div className="flex gap-3 overflow-x-auto pb-2 lg:grid lg:grid-cols-5 lg:overflow-visible">
          {BOARD_STATUSES.map((status) => (
            <BoardColumn
              key={status}
              status={status}
              tickets={columnTickets(status)}
              readOnly={readOnly}
              busy={busy}
              onReopen={(ticket) => {
                setReopenError(null);
                setReopening(ticket);
              }}
            />
          ))}
        </div>

        <DragOverlay>
          {activeTicket ? <BoardCardPreview ticket={activeTicket} /> : null}
        </DragOverlay>
      </DndContext>

      {board.sprint.status === "OPEN" && (
        <p className="text-xs text-muted-foreground">
          Arraste pelo ícone <GripVertical className="inline size-3.5" /> para mover ou reordenar os
          cards. Abra o card para ver os detalhes.{" "}
          <Link to="/tickets/new" className="text-primary underline-offset-4 hover:underline">
            Criar atendimento
          </Link>
          .
        </p>
      )}

      <AssigneeDialog
        key={`assignee-${pendingAssignment?.ticket.id ?? "none"}`}
        open={pendingAssignment !== null}
        ticketNumber={pendingAssignment?.ticket.number}
        pending={moveMutation.isPending}
        error={assignmentError}
        onCancel={() => {
          if (!moveMutation.isPending) {
            setPendingAssignment(null);
            setAssignmentError(null);
          }
        }}
        onConfirm={(assigneeId) => {
          if (!pendingAssignment) return;
          setAssignmentError(null);
          moveMutation.mutate({
            ticketId: pendingAssignment.ticket.id,
            payload: { ...pendingAssignment.payload, assignee_id: assigneeId },
          });
        }}
      />

      <ReopenDialog
        key={`reopen-${reopening?.id ?? "none"}`}
        open={reopening !== null}
        ticketNumber={reopening?.number}
        pending={reopenMutation.isPending}
        error={reopenError}
        onCancel={() => {
          if (!reopenMutation.isPending) {
            setReopening(null);
            setReopenError(null);
          }
        }}
        onConfirm={(input) => {
          if (!reopening) return;
          setReopenError(null);
          reopenMutation.mutate({ ticketId: reopening.id, input });
        }}
      />

      {board.sprint.status === "CLOSED" && (
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <CheckCircle2 className="size-3.5" />
          Sprint encerrada — somente consulta.
        </p>
      )}
    </div>
  );
}
