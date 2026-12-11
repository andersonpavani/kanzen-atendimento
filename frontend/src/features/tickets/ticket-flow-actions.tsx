/** Ações de fluxo do atendimento (backlog ⇄ Sprint, conclusão e reabertura). */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  ArrowRightLeft,
  CheckCircle2,
  FolderInput,
  FolderOutput,
  Layers,
  RotateCcw,
} from "lucide-react";

import { ticketsService } from "@/services/tickets.service";
import { ApiError } from "@/lib/api";
import type { Ticket, TicketReopenInput } from "@/types";
import { Button } from "@/components/ui/button";
import { SprintPickerDialog } from "@/features/sprints/sprint-picker-dialog";
import { ReopenDialog } from "@/features/tickets/reopen-dialog";

type PickerMode = "enter" | "transfer" | null;

export function TicketFlowActions({ ticket }: { ticket: Ticket }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [picker, setPicker] = useState<PickerMode>(null);
  const [pickerError, setPickerError] = useState<string | null>(null);
  const [reopenOpen, setReopenOpen] = useState(false);
  const [reopenError, setReopenError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function invalidateAll() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["ticket", ticket.id] }),
      queryClient.invalidateQueries({ queryKey: ["backlog"] }),
      queryClient.invalidateQueries({ queryKey: ["sprints"] }),
      queryClient.invalidateQueries({ queryKey: ["sprint-board"] }),
    ]);
  }

  const enterSprint = useMutation({
    mutationFn: (sprintId: string) => ticketsService.moveToSprint(ticket.id, sprintId),
    onSuccess: async (updated) => {
      await invalidateAll();
      setPicker(null);
      setPickerError(null);
      toast.success("Atendimento movido para a Sprint.", {
        action: updated.sprint
          ? {
              label: "Abrir quadro",
              onClick: () => navigate(`/sprints/${updated.sprint!.id}`),
            }
          : undefined,
      });
    },
    onError: (err) => {
      setPickerError(err instanceof ApiError ? err.message : "Erro ao mover para a Sprint.");
    },
  });

  const transferSprint = useMutation({
    mutationFn: (sprintId: string) => ticketsService.transferSprint(ticket.id, sprintId),
    onSuccess: async (updated) => {
      await invalidateAll();
      setPicker(null);
      setPickerError(null);
      toast.success("Atendimento transferido de Sprint.", {
        action: updated.sprint
          ? {
              label: "Abrir quadro",
              onClick: () => navigate(`/sprints/${updated.sprint!.id}`),
            }
          : undefined,
      });
    },
    onError: (err) => {
      setPickerError(err instanceof ApiError ? err.message : "Erro ao transferir entre Sprints.");
    },
  });

  const backToBacklog = useMutation({
    mutationFn: () => ticketsService.moveToBacklog(ticket.id),
    onSuccess: async () => {
      await invalidateAll();
      setActionError(null);
      toast.success("Atendimento retornado ao backlog.");
    },
    onError: (err) => {
      setActionError(err instanceof ApiError ? err.message : "Erro ao retornar ao backlog.");
    },
  });

  const complete = useMutation({
    mutationFn: () => ticketsService.complete(ticket.id),
    onSuccess: async () => {
      await invalidateAll();
      setActionError(null);
      toast.success("Atendimento concluído.");
    },
    onError: (err) => {
      setActionError(err instanceof ApiError ? err.message : "Erro ao concluir o atendimento.");
    },
  });

  const reopen = useMutation({
    mutationFn: (input: TicketReopenInput) => ticketsService.reopen(ticket.id, input),
    onSuccess: async (updated) => {
      await invalidateAll();
      setReopenOpen(false);
      setReopenError(null);
      toast.success("Atendimento reaberto.", {
        action:
          updated.sprint && updated.sprint.status === "OPEN"
            ? {
                label: "Abrir quadro",
                onClick: () => navigate(`/sprints/${updated.sprint!.id}`),
              }
            : undefined,
      });
    },
    onError: (err) => {
      setReopenError(err instanceof ApiError ? err.message : "Erro ao reabrir o atendimento.");
    },
  });

  const isCancelled = ticket.status === "CANCELLED";
  const isCompleted = ticket.status === "COMPLETED";
  const inBacklog = ticket.location === "BACKLOG";
  const sprintOpen = ticket.sprint?.status === "OPEN";
  const canBackToBacklog = !inBacklog && !isCompleted && (sprintOpen || isCancelled);
  const canComplete = !inBacklog && !isCompleted && !isCancelled && sprintOpen;

  return (
    <section className="space-y-3 rounded-md border bg-card p-4">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
        Fluxo do atendimento
      </h2>

      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="inline-flex items-center gap-1.5 text-muted-foreground">
          <Layers className="size-4" />
          {ticket.sprint ? ticket.sprint.name : "Backlog"}
        </span>
        <span className="text-muted-foreground">·</span>
        <span className="text-muted-foreground">
          {ticket.sprint ? ticket.status : "Sem fila operacional"}
        </span>
      </div>

      {isCancelled && (
        <p className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          Atendimento cancelado. Ele não participa do fluxo do Kanban; se estiver em uma Sprint,
          pode ser retirado para permitir o encerramento, preservando a situação cancelada.
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {inBacklog && !isCancelled && (
          <Button
            size="sm"
            onClick={() => {
              setPickerError(null);
              setPicker("enter");
            }}
          >
            <FolderInput className="size-4" />
            Mover para Sprint
          </Button>
        )}

        {!inBacklog && !isCompleted && !isCancelled && (
          <>
            <Button
              size="sm"
              variant="outline"
              disabled={backToBacklog.isPending}
              onClick={() => backToBacklog.mutate()}
            >
              <FolderOutput className="size-4" />
              {backToBacklog.isPending ? "Retornando..." : "Voltar ao backlog"}
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={!sprintOpen}
              onClick={() => {
                setPickerError(null);
                setPicker("transfer");
              }}
            >
              <ArrowRightLeft className="size-4" />
              Transferir de Sprint
            </Button>
            <Button
              size="sm"
              disabled={!canComplete || complete.isPending}
              onClick={() => complete.mutate()}
            >
              <CheckCircle2 className="size-4" />
              {complete.isPending ? "Concluindo..." : "Concluir atendimento"}
            </Button>
          </>
        )}

        {canBackToBacklog && isCancelled && (
          <Button
            size="sm"
            variant="outline"
            disabled={backToBacklog.isPending}
            onClick={() => backToBacklog.mutate()}
          >
            <FolderOutput className="size-4" />
            {backToBacklog.isPending ? "Retirando..." : "Retirar da Sprint"}
          </Button>
        )}

        {isCompleted && (
          <Button
            size="sm"
            onClick={() => {
              setReopenError(null);
              setReopenOpen(true);
            }}
          >
            <RotateCcw className="size-4" />
            Reabrir atendimento
          </Button>
        )}
      </div>

      {actionError && <p className="text-sm text-destructive">{actionError}</p>}

      <SprintPickerDialog
        key={`picker-${picker ?? "none"}`}
        open={picker !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPicker(null);
            setPickerError(null);
          }
        }}
        title={picker === "transfer" ? "Transferir de Sprint" : "Mover para Sprint"}
        description={
          picker === "transfer"
            ? "Escolha outra Sprint aberta. O atendimento recomeça em A fazer e preserva o responsável."
            : "Escolha uma Sprint aberta. O atendimento entra em A fazer e preserva o responsável."
        }
        confirmLabel={picker === "transfer" ? "Transferir" : "Mover"}
        pending={enterSprint.isPending || transferSprint.isPending}
        error={pickerError}
        excludeSprintId={picker === "transfer" ? ticket.sprint?.id : null}
        onConfirm={(sprintId) =>
          picker === "transfer" ? transferSprint.mutate(sprintId) : enterSprint.mutate(sprintId)
        }
      />

      <ReopenDialog
        key={`reopen-${reopenOpen}-${ticket.id}`}
        open={reopenOpen}
        ticketNumber={ticket.number}
        pending={reopen.isPending}
        error={reopenError}
        onCancel={() => {
          if (!reopen.isPending) {
            setReopenOpen(false);
            setReopenError(null);
          }
        }}
        onConfirm={(input) => reopen.mutate(input)}
      />
    </section>
  );
}
