/** Seção de anexos do atendimento (upload, visualização, download e exclusão). */
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Download,
  Eye,
  File,
  FileArchive,
  FileAudio,
  FileImage,
  FileSpreadsheet,
  FileText,
  FileVideo,
  Paperclip,
  Trash2,
  Upload,
  X,
} from "lucide-react";

import { attachmentsService } from "@/services/attachments.service";
import { ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Spinner } from "@/components/spinner";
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
import type { Ticket, TicketAttachment } from "@/types";

const CATEGORY_ICONS = {
  IMAGE: FileImage,
  PDF: FileText,
  DOCUMENT: FileText,
  SPREADSHEET: FileSpreadsheet,
  PRESENTATION: FileText,
  ARCHIVE: FileArchive,
  VIDEO: FileVideo,
  AUDIO: FileAudio,
  TEXT: FileText,
  OTHER: File,
} as const;

function formatBytes(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  if (size < 1024 * 1024 * 1024) return `${(size / (1024 * 1024)).toFixed(1)} MB`;
  return `${(size / (1024 * 1024 * 1024)).toFixed(1)} GB`;
}

function previewKind(attachment: TicketAttachment): "image" | "pdf" | "video" | "audio" | null {
  if (!attachment.inline_viewable) return null;
  switch (attachment.category) {
    case "IMAGE":
      return "image";
    case "PDF":
      return "pdf";
    case "VIDEO":
      return "video";
    case "AUDIO":
      return "audio";
    default:
      return null;
  }
}

function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export function AttachmentsSection({ ticket }: { ticket: Ticket }) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const previewUrlRef = useRef<string | null>(null);
  const previewRequest = useRef(0);

  const [selected, setSelected] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [deleting, setDeleting] = useState<TicketAttachment | null>(null);
  const [previewing, setPreviewing] = useState<TicketAttachment | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["attachments", ticket.id],
    queryFn: () => attachmentsService.list(ticket.id),
  });

  useEffect(() => {
    return () => {
      if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current);
    };
  }, []);

  const invalidate = async () => {
    await queryClient.invalidateQueries({ queryKey: ["attachments", ticket.id] });
    await queryClient.invalidateQueries({ queryKey: ["events", ticket.id] });
  };

  const deleteMutation = useMutation({
    mutationFn: (attachmentId: string) => attachmentsService.remove(ticket.id, attachmentId),
    onSuccess: async () => {
      setDeleting(null);
      await invalidate();
      toast.success("Anexo excluído.");
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : "Erro ao excluir o anexo.");
    },
  });

  const addFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    // Materializa a FileList ANTES de limpar o input. O value resetado pode
    // esvaziar a lista viva antes de o updater do React ser executado, fazendo
    // com que arquivos selecionados depois do primeiro lote desapareçam.
    const incoming = Array.from(files);
    setSelected((current) => [...current, ...incoming]);
    if (inputRef.current) inputRef.current.value = "";
  };

  const startUpload = async () => {
    if (selected.length === 0 || uploading) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setUploading(true);
    setProgress(0);
    try {
      await attachmentsService.upload(ticket.id, selected, {
        signal: controller.signal,
        onProgress: setProgress,
      });
      setSelected([]);
      await invalidate();
      toast.success("Anexo(s) enviado(s).");
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        toast.info("Upload cancelado.");
      } else {
        toast.error(err instanceof ApiError ? err.message : "Falha ao enviar os arquivos.");
      }
    } finally {
      abortRef.current = null;
      setUploading(false);
      setProgress(0);
    }
  };

  const openPreview = async (attachment: TicketAttachment) => {
    const request = ++previewRequest.current;
    setPreviewing(attachment);
    setPreviewLoading(true);
    setPreviewUrl((current) => {
      if (current) URL.revokeObjectURL(current);
      previewUrlRef.current = null;
      return null;
    });
    try {
      const blob = await attachmentsService.viewBlob(ticket.id, attachment.id);
      const url = URL.createObjectURL(blob);
      if (request !== previewRequest.current) {
        URL.revokeObjectURL(url);
        return;
      }
      previewUrlRef.current = url;
      setPreviewUrl(url);
    } catch (err) {
      if (request === previewRequest.current) {
        toast.error(err instanceof ApiError ? err.message : "Erro ao abrir o arquivo.");
        setPreviewing(null);
      }
    } finally {
      if (request === previewRequest.current) setPreviewLoading(false);
    }
  };

  const closePreview = () => {
    previewRequest.current += 1;
    setPreviewing(null);
    if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current);
    previewUrlRef.current = null;
    setPreviewUrl(null);
  };

  const download = async (attachment: TicketAttachment) => {
    try {
      const blob = await attachmentsService.downloadBlob(ticket.id, attachment.id);
      saveBlob(blob, attachment.original_filename);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Erro ao baixar o arquivo.");
    }
  };

  const kind = previewing ? previewKind(previewing) : null;

  return (
    <div className="space-y-4">
      <div className="space-y-3 rounded-lg border bg-muted/30 p-3">
        <input
          ref={inputRef}
          type="file"
          multiple
          className="hidden"
          onChange={(event) => addFiles(event.target.files)}
        />
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" disabled={uploading} onClick={() => inputRef.current?.click()}>
            <Paperclip className="size-4" />
            Selecionar arquivos
          </Button>
          <Button disabled={selected.length === 0 || uploading} onClick={() => void startUpload()}>
            <Upload className="size-4" />
            {uploading ? "Enviando..." : `Enviar ${selected.length || ""}`.trim()}
          </Button>
          {uploading && (
            <Button variant="outline" onClick={() => abortRef.current?.abort()}>
              Cancelar
            </Button>
          )}
        </div>

        {selected.length > 0 && (
          <ul className="space-y-1">
            {selected.map((file, index) => (
              <li
                key={`${file.name}-${file.size}-${index}`}
                className="flex items-center gap-2 text-sm"
              >
                <File className="size-4 shrink-0 text-muted-foreground" />
                <span className="min-w-0 flex-1 truncate">{file.name}</span>
                <span className="text-xs text-muted-foreground">{formatBytes(file.size)}</span>
                <Button
                  variant="ghost"
                  size="icon"
                  disabled={uploading}
                  title="Remover da seleção"
                  onClick={() =>
                    setSelected((current) => current.filter((_, item) => item !== index))
                  }
                >
                  <X className="size-4" />
                </Button>
              </li>
            ))}
          </ul>
        )}

        {uploading && (
          <div className="space-y-1">
            <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
              <div
                className="h-full rounded-full bg-primary transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-xs text-muted-foreground">{progress}%</p>
          </div>
        )}
        <p className="text-xs text-muted-foreground">
          Formatos comuns de imagem, PDF, documento, planilha, arquivo compactado, vídeo e áudio. O
          limite por arquivo é definido pela configuração do servidor.
        </p>
      </div>

      {isLoading && (
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-16 w-full" />
          ))}
        </div>
      )}

      {isError && (
        <p className="text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Erro ao carregar os anexos."}
        </p>
      )}

      {data && data.length === 0 && (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed py-10 text-center">
          <Paperclip className="size-6 text-muted-foreground" />
          <p className="text-sm font-medium">Nenhum anexo.</p>
          <p className="text-xs text-muted-foreground">
            Selecione um ou mais arquivos para compartilhar com a equipe.
          </p>
        </div>
      )}

      {data && data.length > 0 && (
        <ul className="divide-y rounded-lg border">
          {data.map((attachment) => {
            const Icon = CATEGORY_ICONS[attachment.category] ?? File;
            const canPreview = previewKind(attachment) !== null;
            return (
              <li key={attachment.id} className="flex flex-wrap items-center gap-3 p-3">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground">
                  <Icon className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{attachment.original_filename}</p>
                  <p className="truncate text-xs text-muted-foreground">
                    {formatBytes(attachment.file_size)} · {attachment.mime_type} ·{" "}
                    {attachment.uploaded_by.name} em {formatDateTime(attachment.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-1">
                  {canPreview && (
                    <Button
                      variant="ghost"
                      size="icon"
                      title="Visualizar"
                      onClick={() => void openPreview(attachment)}
                    >
                      <Eye className="size-4" />
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="icon"
                    title="Baixar"
                    onClick={() => void download(attachment)}
                  >
                    <Download className="size-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    title="Excluir anexo"
                    className="text-destructive hover:text-destructive"
                    onClick={() => setDeleting(attachment)}
                  >
                    <Trash2 className="size-4" />
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <Dialog open={previewing !== null} onOpenChange={(open) => !open && closePreview()}>
        <DialogContent className="flex h-[90vh] max-h-[90vh] w-[calc(100vw-1.5rem)] max-w-none flex-col overflow-hidden sm:w-[92vw] sm:max-w-[1600px] lg:w-[88vw] xl:w-[84vw]">
          <DialogHeader className="shrink-0">
            <DialogTitle className="truncate">{previewing?.original_filename}</DialogTitle>
            <DialogDescription>
              Visualização pelo navegador; a compatibilidade depende do formato e dos codecs.
            </DialogDescription>
          </DialogHeader>
          <div className="flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-md border bg-black/5">
            {previewLoading && <Spinner className="size-8" />}
            {!previewLoading && previewUrl && kind === "image" && (
              <img
                src={previewUrl}
                alt={previewing?.original_filename ?? ""}
                className="h-full max-h-full w-full object-contain"
              />
            )}
            {!previewLoading && previewUrl && kind === "pdf" && (
              <iframe
                src={previewUrl}
                title={previewing?.original_filename ?? "PDF"}
                className="h-full w-full"
              />
            )}
            {!previewLoading && previewUrl && kind === "video" && (
              <video
                src={previewUrl}
                controls
                className="h-full max-h-full w-full object-contain"
              />
            )}
            {!previewLoading && previewUrl && kind === "audio" && (
              <audio src={previewUrl} controls className="w-full p-4" />
            )}
          </div>
          <DialogFooter className="shrink-0">
            <Button variant="outline" onClick={closePreview}>
              Fechar
            </Button>
            {previewing && (
              <Button onClick={() => void download(previewing)}>
                <Download className="size-4" />
                Baixar
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={deleting !== null} onOpenChange={(open) => !open && setDeleting(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Excluir anexo</DialogTitle>
            <DialogDescription>
              {deleting?.original_filename} deixará de aparecer no atendimento. O arquivo físico
              permanece retido por um período antes da limpeza definitiva e a exclusão fica
              registrada na auditoria.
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
              {deleteMutation.isPending ? "Excluindo..." : "Excluir anexo"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
