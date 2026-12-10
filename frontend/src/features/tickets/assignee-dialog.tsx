/** Modal obrigatório ao mover um atendimento sem responsável para Em desenvolvimento. */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Loader2, UserRound } from "lucide-react";

import { usersService } from "@/services/users.service";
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

interface AssigneeDialogProps {
  open: boolean;
  ticketNumber?: string;
  pending?: boolean;
  error?: string | null;
  onCancel: () => void;
  onConfirm: (assigneeId: string) => void;
}

export function AssigneeDialog({
  open,
  ticketNumber,
  pending = false,
  error,
  onCancel,
  onConfirm,
}: AssigneeDialogProps) {
  const [selected, setSelected] = useState("");

  function handleOpenChange(next: boolean) {
    if (!next && !pending) {
      setSelected("");
      onCancel();
    }
  }

  const {
    data,
    isLoading,
    isError,
    error: queryError,
  } = useQuery({
    queryKey: ["users", "active", { limit: 100, sort: "name" }],
    queryFn: () => usersService.list({ limit: 100, is_active: true, sort: "name" }),
    enabled: open,
  });

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Selecionar responsável</DialogTitle>
          <DialogDescription>
            {ticketNumber ? `O atendimento ${ticketNumber}` : "O atendimento"} precisa de um
            responsável para entrar em <strong>Em desenvolvimento</strong>. A atribuição e a
            movimentação serão registradas na mesma operação.
          </DialogDescription>
        </DialogHeader>

        {isLoading && (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="size-4 animate-spin" />
            Carregando usuários ativos...
          </div>
        )}

        {isError && (
          <p className="text-sm text-destructive">
            {queryError instanceof ApiError ? queryError.message : "Erro ao carregar os usuários."}
          </p>
        )}

        {!isLoading && !isError && (data?.items.length ?? 0) === 0 && (
          <p className="rounded-md border border-dashed p-4 text-sm text-muted-foreground">
            Nenhum usuário ativo disponível para assumir o atendimento.
          </p>
        )}

        {(data?.items.length ?? 0) > 0 && (
          <div className="space-y-2">
            <Select value={selected} onValueChange={setSelected}>
              <SelectTrigger className="w-full">
                <SelectValue placeholder="Selecione um usuário ativo" />
              </SelectTrigger>
              <SelectContent>
                {data?.items.map((user) => (
                  <SelectItem key={user.id} value={user.id}>
                    <UserRound className="size-4" />
                    {user.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {error && <p className="text-sm text-destructive">{error}</p>}
          </div>
        )}

        <DialogFooter>
          <Button variant="outline" onClick={onCancel} disabled={pending}>
            Cancelar
          </Button>
          <Button disabled={!selected || pending} onClick={() => selected && onConfirm(selected)}>
            {pending && <Loader2 className="size-4 animate-spin" />}
            {pending ? "Movendo..." : "Atribuir e mover"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
