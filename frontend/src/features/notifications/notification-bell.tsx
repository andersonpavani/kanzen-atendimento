/** Central de notificações: sino, contador, lista e entrega em tempo real. */
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bell, Check, CheckCheck, WifiOff } from "lucide-react";

import { notificationsService, notificationsWebSocketUrl } from "@/services/notifications.service";
import { useAuth } from "@/features/auth/auth-context";
import { ApiError, getAccessToken, refreshAccessToken } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import type { Notification, NotificationSocketMessage, Page, UnreadCount } from "@/types";

const RECENT_KEY = ["notifications", "recent"] as const;
const UNREAD_KEY = ["notifications", "unread-count"] as const;
const HEARTBEAT_MS = 25_000;

type ConnectionStatus = "connecting" | "open" | "closed";

export function NotificationBell() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { expireSession } = useAuth();
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<ConnectionStatus>("connecting");
  const socketRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<number | null>(null);
  const heartbeatTimer = useRef<number | null>(null);
  const attempts = useRef(0);

  const unreadQuery = useQuery({
    queryKey: UNREAD_KEY,
    queryFn: () => notificationsService.unreadCount(),
  });

  const recentQuery = useQuery({
    queryKey: RECENT_KEY,
    queryFn: () => notificationsService.list({ page: 1, limit: 20 }),
    enabled: open,
  });

  const unread = unreadQuery.data?.count ?? 0;

  const stopHeartbeat = useCallback(() => {
    if (heartbeatTimer.current !== null) {
      window.clearInterval(heartbeatTimer.current);
      heartbeatTimer.current = null;
    }
  }, []);

  const applyNotification = useCallback(
    (notification: Notification) => {
      const current = queryClient.getQueryData<Page<Notification>>(RECENT_KEY);
      if (current?.items.some((item) => item.id === notification.id)) return;

      queryClient.setQueryData<Page<Notification>>(RECENT_KEY, (previous) => {
        if (!previous) {
          return {
            items: [notification],
            page: 1,
            limit: 20,
            total: 1,
            pages: 1,
          };
        }
        const items = [notification, ...previous.items].slice(0, 20);
        return { ...previous, items, total: previous.total + 1 };
      });
      queryClient.setQueryData<UnreadCount>(UNREAD_KEY, (previous) => ({
        count: (previous?.count ?? 0) + 1,
      }));

      toast.info(notification.title, { description: notification.message });

      if (notification.type === "TICKET_NEW_COMMENT") {
        void queryClient.invalidateQueries({ queryKey: ["comments"] });
        void queryClient.invalidateQueries({ queryKey: ["events"] });
      }
      if (notification.type === "TICKET_ASSIGNED") {
        void queryClient.invalidateQueries({ queryKey: ["ticket"] });
        void queryClient.invalidateQueries({ queryKey: ["backlog"] });
        void queryClient.invalidateQueries({ queryKey: ["sprint-board"] });
      }
    },
    [queryClient],
  );

  useEffect(() => {
    let disposed = false;

    const scheduleReconnect = () => {
      if (disposed) return;
      const attempt = attempts.current++;
      const delay = Math.min(30_000, 1_000 * 2 ** Math.min(attempt, 5));
      const jitter = Math.random() * 400;
      reconnectTimer.current = window.setTimeout(() => void connect(), delay + jitter);
    };

    const connect = async () => {
      if (disposed) return;
      setStatus("connecting");
      const token = getAccessToken() ?? (await refreshAccessToken());
      if (disposed) return;
      if (!token) {
        setStatus("closed");
        scheduleReconnect();
        return;
      }

      const socket = new WebSocket(notificationsWebSocketUrl());
      socketRef.current = socket;

      socket.onopen = () => {
        socket.send(JSON.stringify({ type: "auth", token }));
      };

      socket.onmessage = (event) => {
        let message: NotificationSocketMessage;
        try {
          message = JSON.parse(String(event.data)) as NotificationSocketMessage;
        } catch {
          return;
        }

        if (message.type === "auth_ok") {
          attempts.current = 0;
          setStatus("open");
          stopHeartbeat();
          heartbeatTimer.current = window.setInterval(() => {
            if (socket.readyState === WebSocket.OPEN) {
              socket.send(JSON.stringify({ type: "ping" }));
            }
          }, HEARTBEAT_MS);
          // Sincronização após (re)conexão: fecha a janela de corrida entre a
          // consulta inicial e o estabelecimento do WebSocket.
          void queryClient.invalidateQueries({ queryKey: ["notifications"] });
          return;
        }

        if (message.type === "notification") {
          applyNotification(message.notification);
        }
      };

      socket.onclose = (event) => {
        stopHeartbeat();
        socketRef.current = null;
        setStatus("closed");
        // 4403 = origem inválida ou usuário desativado: a sessão local não é
        // mais utilizável. Sessão expirada (4408) reconecta com refresh.
        if (event.code === 4403) {
          expireSession();
          return;
        }
        if (!disposed) scheduleReconnect();
      };

      socket.onerror = () => {
        socket.close();
      };
    };

    void connect();

    return () => {
      disposed = true;
      stopHeartbeat();
      if (reconnectTimer.current !== null) {
        window.clearTimeout(reconnectTimer.current);
        reconnectTimer.current = null;
      }
      socketRef.current?.close();
      socketRef.current = null;
    };
  }, [applyNotification, expireSession, queryClient, stopHeartbeat]);

  const markReadMutation = useMutation({
    mutationFn: (notificationId: string) => notificationsService.markRead(notificationId),
    onSuccess: (notification) => {
      queryClient.setQueryData<Page<Notification>>(RECENT_KEY, (previous) =>
        previous
          ? {
              ...previous,
              items: previous.items.map((item) =>
                item.id === notification.id ? notification : item,
              ),
            }
          : previous,
      );
      queryClient.setQueryData<UnreadCount>(UNREAD_KEY, (previous) => ({
        count: Math.max(0, (previous?.count ?? 0) - 1),
      }));
    },
    onError: (error) => {
      toast.error(
        error instanceof ApiError ? error.message : "Erro ao marcar a notificação como lida.",
      );
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () => notificationsService.markAllRead(),
    onSuccess: () => {
      queryClient.setQueryData<UnreadCount>(UNREAD_KEY, { count: 0 });
      void queryClient.invalidateQueries({ queryKey: RECENT_KEY });
    },
    onError: (error) => {
      toast.error(
        error instanceof ApiError ? error.message : "Erro ao marcar as notificações como lidas.",
      );
    },
  });

  const handleOpenChange = (next: boolean) => {
    setOpen(next);
    if (next) {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    }
  };

  const handleNotificationClick = (notification: Notification) => {
    if (!notification.is_read) {
      markReadMutation.mutate(notification.id);
    }
    if (notification.ticket_id) {
      setOpen(false);
      navigate(`/tickets/${notification.ticket_id}`);
    }
  };

  return (
    <Popover open={open} onOpenChange={handleOpenChange}>
      <PopoverTrigger asChild>
        <button
          className="relative flex size-9 cursor-pointer items-center justify-center rounded-md text-sidebar-foreground/80 outline-none ring-white/30 hover:bg-white/10 hover:text-white focus-visible:ring-2"
          aria-label={unread > 0 ? `Notificações (${unread} não lidas)` : "Notificações"}
        >
          <Bell className="size-4" />
          {unread > 0 && (
            <span className="absolute -top-0.5 -right-0.5 flex min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-semibold leading-4 text-white">
              {unread > 99 ? "99+" : unread}
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[380px] max-w-[calc(100vw-2rem)] p-0">
        <div className="flex items-center justify-between gap-2 border-b px-4 py-3">
          <div>
            <p className="text-sm font-semibold">Notificações</p>
            {status !== "open" && (
              <p className="flex items-center gap-1 text-xs text-amber-600">
                <WifiOff className="size-3" />
                {status === "connecting" ? "Conectando..." : "Reconectando..."}
              </p>
            )}
          </div>
          <Button
            variant="ghost"
            size="sm"
            disabled={unread === 0 || markAllMutation.isPending}
            onClick={() => markAllMutation.mutate()}
          >
            <CheckCheck className="size-4" />
            Marcar todas
          </Button>
        </div>

        <div className="max-h-96 overflow-y-auto">
          {recentQuery.isLoading && (
            <div className="space-y-2 p-4">
              {Array.from({ length: 3 }).map((_, index) => (
                <Skeleton key={index} className="h-14 w-full" />
              ))}
            </div>
          )}

          {recentQuery.isError && (
            <p className="p-4 text-sm text-destructive">
              {recentQuery.error instanceof ApiError
                ? recentQuery.error.message
                : "Erro ao carregar as notificações."}
            </p>
          )}

          {recentQuery.data && recentQuery.data.items.length === 0 && (
            <div className="flex flex-col items-center gap-1 px-4 py-10 text-center">
              <Bell className="size-6 text-muted-foreground" />
              <p className="text-sm font-medium">Nenhuma notificação.</p>
              <p className="text-xs text-muted-foreground">
                Você será avisado sobre atribuições e novos comentários.
              </p>
            </div>
          )}

          {recentQuery.data && recentQuery.data.items.length > 0 && (
            <ul className="divide-y">
              {recentQuery.data.items.map((notification) => (
                <li key={notification.id}>
                  <div
                    className={`flex items-start gap-2 px-4 py-3 transition-colors hover:bg-muted/60 ${
                      notification.is_read ? "" : "bg-primary/5"
                    }`}
                  >
                    <button
                      className="min-w-0 flex-1 text-left"
                      onClick={() => handleNotificationClick(notification)}
                    >
                      <p className="flex items-center gap-2 text-sm font-medium">
                        {!notification.is_read && (
                          <span className="size-2 shrink-0 rounded-full bg-primary" />
                        )}
                        <span className="truncate">{notification.title}</span>
                      </p>
                      <p className="mt-0.5 text-sm text-muted-foreground">{notification.message}</p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {formatDateTime(notification.created_at)}
                      </p>
                    </button>
                    {!notification.is_read && (
                      <Button
                        variant="ghost"
                        size="icon"
                        title="Marcar como lida"
                        disabled={markReadMutation.isPending}
                        onClick={() => markReadMutation.mutate(notification.id)}
                      >
                        <Check className="size-4" />
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}
