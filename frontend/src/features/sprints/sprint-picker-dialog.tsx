/** Diálogo reutilizável para escolher uma Sprint aberta. */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";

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

interface SprintPickerDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  confirmLabel?: string;
  pending?: boolean;
  error?: string | null;
  excludeSprintId?: string | null;
  onConfirm: (sprintId: string) => void;
}

export function SprintPickerDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = "Confirmar",
  pending = false,
  error,
  excludeSprintId,
  onConfirm,
}: SprintPickerDialogProps) {
  const [selected, setSelected] = useState("");

  function handleOpenChange(next: boolean) {
    if (!next) setSelected("");
    onOpenChange(next);
  }

  const {
    data,
    isLoading,
    isError,
    error: queryError,
  } = useQuery({
    queryKey: ["sprints", "open", { limit: 100 }],
    queryFn: () => sprintsService.list({ status: "OPEN", limit: 100, sort: "name" }),
    enabled: open,
  });

  const options = (data?.items ?? []).filter((sprint) => sprint.id !== excludeSprintId);

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>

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

        {!isLoading && !isError && options.length === 0 && (
          <p className="rounded-md border border-dashed p-4 text-sm text-muted-foreground">
            Nenhuma Sprint aberta disponível. Peça a um administrador para criar uma Sprint.
          </p>
        )}

        {options.length > 0 && (
          <div className="space-y-2">
            <Select value={selected} onValueChange={setSelected}>
              <SelectTrigger className="w-full">
                <SelectValue placeholder="Selecione uma Sprint" />
              </SelectTrigger>
              <SelectContent>
                {options.map((sprint) => (
                  <SelectItem key={sprint.id} value={sprint.id}>
                    {sprint.name} — {sprint.tickets_count} atendimento(s)
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {error && <p className="text-sm text-destructive">{error}</p>}
          </div>
        )}

        <DialogFooter>
          <Button variant="outline" onClick={() => handleOpenChange(false)} disabled={pending}>
            Cancelar
          </Button>
          <Button disabled={!selected || pending} onClick={() => selected && onConfirm(selected)}>
            {pending && <Loader2 className="size-4 animate-spin" />}
            {pending ? "Processando..." : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
