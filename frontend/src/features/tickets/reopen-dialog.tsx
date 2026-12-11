/** Reabertura de atendimento concluído: backlog ou A fazer de uma Sprint aberta. */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Inbox, Layers, Loader2 } from "lucide-react";

import { sprintsService } from "@/services/sprints.service";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import type { TicketReopenInput } from "@/types";

interface ReopenDialogProps {
  open: boolean;
  ticketNumber?: string;
  pending?: boolean;
  error?: string | null;
  onCancel: () => void;
  onConfirm: (input: TicketReopenInput) => void;
}

export function ReopenDialog({
  open,
  ticketNumber,
  pending = false,
  error,
  onCancel,
  onConfirm,
}: ReopenDialogProps) {
  const [target, setTarget] = useState<"BACKLOG" | "SPRINT">("BACKLOG");
  const [sprintId, setSprintId] = useState("");

  function handleOpenChange(next: boolean) {
    if (!next && !pending) {
      setTarget("BACKLOG");
      setSprintId("");
      onCancel();
    }
  }

  const {
    data,
    isLoading,
    isError,
    error: queryError,
  } = useQuery({
    queryKey: ["sprints", "open", { limit: 100 }],
    queryFn: () => sprintsService.list({ status: "OPEN", limit: 100, sort: "name" }),
    enabled: open && target === "SPRINT",
  });

  const canConfirm = target === "BACKLOG" || sprintId !== "";

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Reabrir atendimento</DialogTitle>
          <DialogDescription>
            {ticketNumber ? `O atendimento ${ticketNumber}` : "O atendimento"} voltará ao fluxo
            operacional. O responsável atual e todos os ciclos de conclusão anteriores serão
            preservados.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-2 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => setTarget("BACKLOG")}
            className={cn(
              "flex items-start gap-2 rounded-md border p-3 text-left text-sm transition-colors",
              target === "BACKLOG" ? "border-primary bg-primary/5" : "hover:bg-muted/50",
            )}
          >
            <Inbox className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            <span>
              <span className="block font-medium">Voltar ao backlog</span>
              <span className="text-xs text-muted-foreground">
                Sem Sprint e sem fila operacional.
              </span>
            </span>
          </button>
          <button
            type="button"
            onClick={() => setTarget("SPRINT")}
            className={cn(
              "flex items-start gap-2 rounded-md border p-3 text-left text-sm transition-colors",
              target === "SPRINT" ? "border-primary bg-primary/5" : "hover:bg-muted/50",
            )}
          >
            <Layers className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            <span>
              <span className="block font-medium">A fazer de uma Sprint</span>
              <span className="text-xs text-muted-foreground">Somente Sprints abertas.</span>
            </span>
          </button>
        </div>

        {target === "SPRINT" && (
          <div className="space-y-2">
            {isLoading && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="size-4 animate-spin" />
                Carregando Sprints abertas...
              </div>
            )}
            {isError && (
              <p className="text-sm text-destructive">
                {queryError instanceof ApiError
                  ? queryError.message
                  : "Erro ao carregar as Sprints abertas."}
              </p>
            )}
            {!isLoading && !isError && (data?.items.length ?? 0) === 0 && (
              <p className="rounded-md border border-dashed p-4 text-sm text-muted-foreground">
                Nenhuma Sprint aberta disponível.
              </p>
            )}
            {(data?.items.length ?? 0) > 0 && (
              <Select value={sprintId} onValueChange={setSprintId}>
                <SelectTrigger className="w-full">
                  <SelectValue placeholder="Selecione a Sprint de destino" />
                </SelectTrigger>
                <SelectContent>
                  {data?.items.map((sprint) => (
                    <SelectItem key={sprint.id} value={sprint.id}>
                      {sprint.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </div>
        )}

        {error && <p className="text-sm text-destructive">{error}</p>}

        <DialogFooter>
          <Button variant="outline" onClick={onCancel} disabled={pending}>
            Cancelar
          </Button>
          <Button
            disabled={!canConfirm || pending}
            onClick={() =>
              onConfirm(
                target === "BACKLOG"
                  ? { target: "BACKLOG" }
                  : { target: "SPRINT", sprint_id: sprintId },
              )
            }
          >
            {pending && <Loader2 className="size-4 animate-spin" />}
            {pending ? "Reabrindo..." : "Reabrir atendimento"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
