/** Seção de comentários do atendimento (separada da linha do tempo). */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { MessageSquare, Pencil, Trash2 } from "lucide-react";

import { commentsService } from "@/services/comments.service";
import { ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { useAuth } from "@/features/auth/auth-context";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import type { Ticket, TicketComment } from "@/types";

const PAGE_SIZE = 20;

export function CommentsSection({ ticket }: { ticket: Ticket }) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [page, setPage] = useState(1);
  const [content, setContent] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<TicketComment | null>(null);
  const [editContent, setEditContent] = useState("");
  const [deleting, setDeleting] = useState<TicketComment | null>(null);

  const {
    data,
    isLoading,
    isError,
    error: queryError,
  } = useQuery({
    queryKey: ["comments", ticket.id, { page }],
    queryFn: () => commentsService.list(ticket.id, { page, limit: PAGE_SIZE }),
  });

  const invalidate = async () => {
    await queryClient.invalidateQueries({ queryKey: ["comments", ticket.id] });
    await queryClient.invalidateQueries({ queryKey: ["events", ticket.id] });
  };

  const createMutation = useMutation({
    mutationFn: () => commentsService.create(ticket.id, { content: content.trim() }),
    onSuccess: async () => {
      setContent("");
      setError(null);
      await invalidate();
      toast.success("Comentário publicado.");
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Erro ao publicar o comentário.");
    },
  });

  const updateMutation = useMutation({
    mutationFn: () => commentsService.update(editing!.id, { content: editContent.trim() }),
    onSuccess: async () => {
      setEditing(null);
      setEditContent("");
      await invalidate();
      toast.success("Comentário atualizado.");
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : "Erro ao editar o comentário.");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (commentId: string) => commentsService.remove(commentId),
    onSuccess: async () => {
      setDeleting(null);
      await invalidate();
      toast.success("Comentário excluído.");
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : "Erro ao excluir o comentário.");
    },
  });

  return (
    <div className="space-y-4">
      <div className="space-y-2 rounded-md border bg-muted/30 p-3">
        <Textarea
          value={content}
          maxLength={10_000}
          placeholder="Escreva um comentário para os demais operadores..."
          onChange={(event) => setContent(event.target.value)}
          disabled={createMutation.isPending}
        />
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs text-muted-foreground">
            {content.length}/10000 · visível apenas na seção de comentários
          </span>
          <Button
            disabled={createMutation.isPending || content.trim().length === 0}
            onClick={() => createMutation.mutate()}
          >
            <MessageSquare className="size-4" />
            {createMutation.isPending ? "Enviando..." : "Comentar"}
          </Button>
        </div>
        {error && <p className="text-sm text-destructive">{error}</p>}
      </div>

      {isLoading && (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-24 w-full" />
          ))}
        </div>
      )}

      {isError && (
        <p className="text-sm text-destructive">
          {queryError instanceof ApiError ? queryError.message : "Erro ao carregar os comentários."}
        </p>
      )}

      {data && data.items.length === 0 && (
        <div className="flex flex-col items-center gap-2 rounded-md border border-dashed py-10 text-center">
          <MessageSquare className="size-6 text-muted-foreground" />
          <p className="text-sm font-medium">Nenhum comentário ainda.</p>
          <p className="text-xs text-muted-foreground">
            Use o campo acima para iniciar a conversa sobre este atendimento.
          </p>
        </div>
      )}

      {data && data.items.length > 0 && (
        <ul className="space-y-3">
          {data.items.map((comment) => {
            const isAuthor = comment.user.id === user?.id;
            return (
              <li key={comment.id} className="rounded-md border bg-card p-3">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                  <p className="text-sm font-semibold">
                    {comment.user.name}
                    {isAuthor && (
                      <span className="ml-1 text-xs font-normal text-muted-foreground">(você)</span>
                    )}
                  </p>
                  <time
                    className="text-xs text-muted-foreground"
                    dateTime={comment.created_at}
                    title={comment.created_at}
                  >
                    {formatDateTime(comment.created_at)}
                    {comment.is_edited && " · editado"}
                  </time>
                </div>
                <p className="mt-2 text-sm whitespace-pre-wrap">{comment.content}</p>
                {isAuthor && (
                  <div className="mt-2 flex justify-end gap-1">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setEditing(comment);
                        setEditContent(comment.content);
                      }}
                    >
                      <Pencil className="size-3.5" />
                      Editar
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-destructive hover:text-destructive"
                      onClick={() => setDeleting(comment)}
                    >
                      <Trash2 className="size-3.5" />
                      Excluir
                    </Button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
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

      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Editar comentário</DialogTitle>
            <DialogDescription>
              A edição fica registrada na linha do tempo do atendimento.
            </DialogDescription>
          </DialogHeader>
          <Textarea
            value={editContent}
            maxLength={10_000}
            onChange={(event) => setEditContent(event.target.value)}
          />
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditing(null)}>
              Voltar
            </Button>
            <Button
              disabled={updateMutation.isPending || editContent.trim().length === 0}
              onClick={() => updateMutation.mutate()}
            >
              {updateMutation.isPending ? "Salvando..." : "Salvar"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={deleting !== null} onOpenChange={(open) => !open && setDeleting(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Excluir comentário</DialogTitle>
            <DialogDescription>
              O comentário deixará de aparecer na conversa, mas o conteúdo permanece preservado na
              auditoria. Esta ação não pode ser desfeita pela interface.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleting(null)}>
              Voltar
            </Button>
            <Button
              variant="destructive"
              disabled={deleteMutation.isPending}
              onClick={() => deleting && deleteMutation.mutate(deleting.id)}
            >
              {deleteMutation.isPending ? "Excluindo..." : "Excluir comentário"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
