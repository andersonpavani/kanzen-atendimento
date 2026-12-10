import {
  ApiError,
  announceSessionExpired,
  apiFetch,
  apiUrl,
  getAccessToken,
  refreshAccessToken,
} from "@/lib/api";
import type { TicketAttachment } from "@/types";

interface UploadOptions {
  onProgress?: (percent: number) => void;
  signal?: AbortSignal;
}

function authHeaders(): Record<string, string> {
  const token = getAccessToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function parseError(status: number, body: string): Promise<ApiError> {
  try {
    const data = JSON.parse(body) as { detail?: unknown };
    if (typeof data.detail === "string") return new ApiError(status, data.detail);
    if (Array.isArray(data.detail)) {
      const message = data.detail
        .map((item) => (item && typeof item === "object" && "msg" in item ? String(item.msg) : ""))
        .filter(Boolean)
        .join("; ");
      return new ApiError(status, message || `Erro ${status}`);
    }
  } catch {
    // corpo não-JSON
  }
  return new ApiError(status, `Erro ${status}`);
}

/** Envia arquivos com progresso e cancelamento (XHR é a única API com upload progress). */
export function uploadAttachments(
  ticketId: string,
  files: File[],
  options: UploadOptions = {},
): Promise<TicketAttachment[]> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    files.forEach((file) => form.append("files", file, file.name));

    const send = (allowRefresh: boolean) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", apiUrl(`/tickets/${ticketId}/attachments`));
      xhr.withCredentials = true;
      Object.entries(authHeaders()).forEach(([key, value]) => xhr.setRequestHeader(key, value));

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && options.onProgress) {
          options.onProgress(Math.round((event.loaded / event.total) * 100));
        }
      };

      xhr.onload = () => {
        if (xhr.status === 401 && allowRefresh) {
          void refreshAccessToken().then((token) => {
            if (token) send(false);
            else {
              announceSessionExpired();
              reject(new ApiError(401, "Sessão expirada. Faça login novamente."));
            }
          });
          return;
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as TicketAttachment[]);
          } catch {
            reject(new ApiError(xhr.status, "Resposta inválida do servidor."));
          }
          return;
        }
        void parseError(xhr.status, xhr.responseText).then(reject);
      };

      xhr.onerror = () => reject(new ApiError(0, "Falha de rede durante o upload."));
      xhr.onabort = () => reject(new DOMException("Upload cancelado.", "AbortError"));

      if (options.signal) {
        if (options.signal.aborted) {
          xhr.abort();
          return;
        }
        options.signal.addEventListener("abort", () => xhr.abort(), { once: true });
      }

      xhr.send(form);
    };

    send(true);
  });
}

async function fetchAttachmentBlob(
  ticketId: string,
  attachmentId: string,
  mode: "view" | "download",
  allowRefresh = true,
): Promise<Blob> {
  const response = await fetch(apiUrl(`/tickets/${ticketId}/attachments/${attachmentId}/${mode}`), {
    headers: authHeaders(),
    credentials: "include",
  });

  if (response.status === 401 && allowRefresh) {
    const token = await refreshAccessToken();
    if (token) return fetchAttachmentBlob(ticketId, attachmentId, mode, false);
    announceSessionExpired();
  }
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw await parseError(response.status, body);
  }
  return response.blob();
}

export const attachmentsService = {
  async list(ticketId: string): Promise<TicketAttachment[]> {
    return apiFetch<TicketAttachment[]>(`/tickets/${ticketId}/attachments`);
  },

  async get(ticketId: string, attachmentId: string): Promise<TicketAttachment> {
    return apiFetch<TicketAttachment>(`/tickets/${ticketId}/attachments/${attachmentId}`);
  },

  async remove(ticketId: string, attachmentId: string): Promise<void> {
    return apiFetch<void>(`/tickets/${ticketId}/attachments/${attachmentId}`, {
      method: "DELETE",
    });
  },

  upload: uploadAttachments,

  viewBlob(ticketId: string, attachmentId: string): Promise<Blob> {
    return fetchAttachmentBlob(ticketId, attachmentId, "view");
  },

  downloadBlob(ticketId: string, attachmentId: string): Promise<Blob> {
    return fetchAttachmentBlob(ticketId, attachmentId, "download");
  },
};
