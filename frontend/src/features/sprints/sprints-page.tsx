/** Listagem e gerenciamento de Sprints (criação/edição/encerramento restritos a ADMIN). */
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CalendarDays,
  CheckCircle2,
  Layers,
  Lock,
  LockOpen,
  Pencil,
  Plus,
  Search,
  Trash2,
  UserRound,
} from "lucide-react";

import { sprintsService } from "@/services/sprints.service";
import { useAuth } from "@/features/auth/auth-context";
import { ApiError } from "@/lib/api";
import { SPRINT_STATUS_CHIP, SPRINT_STATUS_NAMES } from "@/lib/labels";
import { formatDateTime } from "@/lib/utils";
import type { Sprint, SprintStatus } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils";

function SprintStatusBadge({ status }: { status: SprintStatus }) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium",
        SPRINT_STATUS_CHIP[status],
      )}
    >
      {status === "OPEN" ? <LockOpen className="size-3" /> : <Lock className="size-3" />}
      {SPRINT_STATUS_NAMES[status]}
    </span>
  );
}

function SprintFormDialog({
  open,
  onOpenChange,
  sprint,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  sprint: Sprint | null;
}) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(sprint?.name ?? "");
  const [description, setDescription] = useState(sprint?.description ?? "");
  const [error, setError] = useState<string | null>(null);
  const isEdit = sprint !== null;

  const mutation = useMutation({
    mutationFn: () =>
      isEdit
        ? sprintsService.update(sprint.id, {
            name: name.trim(),
            description: description.trim() || null,
          })
        : sprintsService.create({ name: name.trim(), description: description.trim() || null }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["sprints"] });
      toast.success(isEdit ? "Sprint atualizada." : "Sprint criada.");
      onOpenChange(false);
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Erro ao salvar a Sprint.");
    },
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{isEdit ? "Editar Sprint" : "Nova Sprint"}</DialogTitle>
          <DialogDescription>
            {isEdit
              ? "Somente Sprints abertas podem ser editadas. Datas planejadas não fazem parte desta versão."
              : "A Sprint será criada aberta e receberá um quadro Kanban próprio."}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="sprint-name">Nome *</Label>
            <Input
              id="sprint-name"
              value={name}
              maxLength={150}
              placeholder="Ex.: Sprint 12 — Outubro"
              onChange={(event) => setName(event.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="sprint-description">Descrição</Label>
            <Textarea
              id="sprint-description"
              value={description}
              maxLength={5000}
              placeholder="Objetivo ou observações da Sprint (opcional)"
              onChange={(event) => setDescription(event.target.value)}
            />
          </div>
          {error && <p className="text-sm text-destructive">{error}</p>}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancelar
          </Button>
          <Button
            disabled={mutation.isPending || name.trim().length === 0}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending ? "Salvando..." : isEdit ? "Salvar alterações" : "Criar Sprint"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function CloseSprintDialog({
  sprint,
  onOpenChange,
}: {
  sprint: Sprint | null;
  onOpenChange: (open: boolean) => void;
}) {
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const { data: board, isLoading } = useQuery({
    queryKey: ["sprint-board", sprint?.id],
    queryFn: () => sprintsService.board(sprint!.id),
    enabled: sprint !== null,
  });

  const mutation = useMutation({
    mutationFn: () => sprintsService.close(sprint!.id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["sprints"] });
      await queryClient.invalidateQueries({ queryKey: ["sprint-board", sprint?.id] });
      await queryClient.invalidateQueries({ queryKey: ["ticket"] });
      toast.success("Sprint encerrada.");
      setError(null);
      onOpenChange(false);
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Erro ao encerrar a Sprint.");
    },
  });

  const pending = board?.pending_tickets ?? [];
  const canClose = !isLoading && pending.length === 0;

  return (
    <Dialog
      open={sprint !== null}
      onOpenChange={(open) => {
        if (!open) {
          setError(null);
          onOpenChange(false);
        }
      }}
    >
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Encerrar Sprint</DialogTitle>
          <DialogDescription>
            O encerramento é definitivo nesta versão. Atendimentos concluídos permanecem na Sprint;
            todos os demais precisam ser transferidos manualmente antes.
          </DialogDescription>
        </DialogHeader>

        {isLoading && <Skeleton className="h-24 w-full" />}

        {!isLoading && pending.length === 0 && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
            <p className="flex items-center gap-2 font-medium">
              <CheckCircle2 className="size-4" />
              Nenhuma pendência encontrada.
            </p>
            <p className="mt-1">
              Todos os atendimentos associados estão concluídos. A Sprint pode ser encerrada.
            </p>
          </div>
        )}

        {!isLoading && pending.length > 0 && (
          <div className="space-y-3">
            <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
              A Sprint não pode ser encerrada enquanto houver atendimentos não concluídos (incluindo
              cancelados). Transfira os {pending.length} atendimento(s) abaixo para o backlog ou
              para outra Sprint aberta.
            </p>
            <ul className="max-h-64 divide-y overflow-y-auto rounded-lg border">
              {pending.map((ticket) => (
                <li key={ticket.id} className="flex items-center gap-3 p-3 text-sm">
                  <Link
                    to={`/tickets/${ticket.id}`}
                    className="font-mono font-semibold text-primary underline-offset-4 hover:underline"
                  >
                    {ticket.number}
                  </Link>
                  <span className="min-w-0 flex-1 truncate">{ticket.client.legal_name}</span>
                  <span className="text-xs text-muted-foreground">{ticket.status}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {error && <p className="text-sm text-destructive">{error}</p>}

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Voltar
          </Button>
          <Button disabled={!canClose || mutation.isPending} onClick={() => mutation.mutate()}>
            {mutation.isPending ? "Encerrando..." : "Encerrar Sprint"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function DeleteSprintDialog({
  sprint,
  onOpenChange,
}: {
  sprint: Sprint | null;
  onOpenChange: (open: boolean) => void;
}) {
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => sprintsService.remove(sprint!.id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["sprints"] });
      toast.success("Sprint excluída.");
      setError(null);
      onOpenChange(false);
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Erro ao excluir a Sprint.");
    },
  });

  return (
    <Dialog
      open={sprint !== null}
      onOpenChange={(open) => {
        if (!open) {
          setError(null);
          onOpenChange(false);
        }
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Excluir Sprint</DialogTitle>
          <DialogDescription>
            A Sprint só pode ser excluída quando não possuir atendimentos associados. A operação
            fica registrada na auditoria e não exclui atendimentos.
          </DialogDescription>
        </DialogHeader>
        {error && <p className="text-sm text-destructive">{error}</p>}
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancelar
          </Button>
          <Button
            variant="destructive"
            disabled={mutation.isPending || (sprint?.tickets_count ?? 0) > 0}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending ? "Excluindo..." : "Excluir Sprint"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function SprintsPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  const [status, setStatus] = useState<"ALL" | SprintStatus>("ALL");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Sprint | null>(null);
  const [closing, setClosing] = useState<Sprint | null>(null);
  const [deleting, setDeleting] = useState<Sprint | null>(null);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["sprints", { status, search, page }],
    queryFn: () =>
      sprintsService.list({
        status: status === "ALL" ? undefined : status,
        search: search.trim() || undefined,
        page,
        limit: 12,
        sort: "-created_at",
      }),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold">
            <Layers className="size-5 text-primary" />
            Sprints
          </h1>
          <p className="text-sm text-muted-foreground">
            Cada Sprint possui um quadro Kanban independente com cinco filas fixas.
          </p>
        </div>
        {isAdmin && (
          <Button
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            <Plus className="size-4" />
            Nova Sprint
          </Button>
        )}
      </div>

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <div className="relative w-full sm:max-w-sm">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Pesquisar pelo nome ou descrição"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
          />
        </div>
        <Select
          value={status}
          onValueChange={(value) => {
            setStatus(value as "ALL" | SprintStatus);
            setPage(1);
          }}
        >
          <SelectTrigger className="w-full sm:w-48">
            <SelectValue placeholder="Situação" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todas as situações</SelectItem>
            <SelectItem value="OPEN">Abertas</SelectItem>
            <SelectItem value="CLOSED">Encerradas</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {isError && (
        <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Erro ao carregar as Sprints."}
        </div>
      )}

      {isLoading && (
        <div className="space-y-2">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-16 w-full" />
          ))}
        </div>
      )}

      {!isLoading && data && data.items.length === 0 && (
        <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed py-16 text-center">
          <Layers className="size-8 text-muted-foreground" />
          <p className="font-medium">Nenhuma Sprint encontrada.</p>
          <p className="text-sm text-muted-foreground">
            {isAdmin
              ? "Crie a primeira Sprint para organizar os atendimentos."
              : "Aguarde um administrador criar uma Sprint."}
          </p>
        </div>
      )}

      {!isLoading && data && data.items.length > 0 && (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Nome</TableHead>
                <TableHead>Situação</TableHead>
                <TableHead className="text-center">Atendimentos</TableHead>
                <TableHead className="text-center">Concluídos</TableHead>
                <TableHead>Criada por</TableHead>
                <TableHead>Criação</TableHead>
                {isAdmin && <TableHead className="text-right">Ações</TableHead>}
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((sprint) => (
                <TableRow
                  key={sprint.id}
                  className="cursor-pointer"
                  onClick={() => navigate(`/sprints/${sprint.id}`)}
                >
                  <TableCell>
                    <Link
                      to={`/sprints/${sprint.id}`}
                      className="font-medium hover:text-primary hover:underline"
                    >
                      {sprint.name}
                    </Link>
                    {sprint.description && (
                      <p className="line-clamp-1 text-xs text-muted-foreground">
                        {sprint.description}
                      </p>
                    )}
                  </TableCell>
                  <TableCell>
                    <SprintStatusBadge status={sprint.status} />
                  </TableCell>
                  <TableCell className="text-center font-mono text-sm">
                    {sprint.tickets_count}
                  </TableCell>
                  <TableCell className="text-center font-mono text-sm">
                    {sprint.completed_tickets_count}
                  </TableCell>
                  <TableCell>
                    <span className="inline-flex items-center gap-1 text-sm">
                      <UserRound className="size-3.5 text-muted-foreground" />
                      {sprint.created_by.name}
                    </span>
                  </TableCell>
                  <TableCell>
                    <span className="inline-flex items-center gap-1 text-sm text-muted-foreground">
                      <CalendarDays className="size-3.5" />
                      {formatDateTime(sprint.created_at)}
                    </span>
                  </TableCell>
                  {isAdmin && (
                    <TableCell className="text-right">
                      <div
                        className="flex justify-end gap-1"
                        onClick={(event) => event.stopPropagation()}
                      >
                        {sprint.status === "OPEN" && (
                          <>
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Editar Sprint"
                              onClick={() => {
                                setEditing(sprint);
                                setFormOpen(true);
                              }}
                            >
                              <Pencil className="size-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Encerrar Sprint"
                              onClick={() => setClosing(sprint)}
                            >
                              <Lock className="size-4" />
                            </Button>
                          </>
                        )}
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Excluir Sprint"
                          disabled={sprint.tickets_count > 0}
                          onClick={() => setDeleting(sprint)}
                        >
                          <Trash2 className="size-4" />
                        </Button>
                      </div>
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      {data && data.pages > 1 && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>
            Página {data.page} de {data.pages} — {data.total} Sprint(s)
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

      <SprintFormDialog
        key={`${formOpen}-${editing?.id ?? "new"}`}
        open={formOpen}
        onOpenChange={(open) => {
          setFormOpen(open);
          if (!open) setEditing(null);
        }}
        sprint={editing}
      />
      <CloseSprintDialog sprint={closing} onOpenChange={(open) => !open && setClosing(null)} />
      <DeleteSprintDialog sprint={deleting} onOpenChange={(open) => !open && setDeleting(null)} />
    </div>
  );
}
