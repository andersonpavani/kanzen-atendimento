/** Acesso rápido aos atendimentos recentemente consultados (localStorage). */
import { useNavigate } from "react-router-dom";
import { Clock, History, Trash2 } from "lucide-react";

import { useRecentTickets } from "@/lib/recent-tickets";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function RecentTicketsMenu() {
  const navigate = useNavigate();
  const { items, clear } = useRecentTickets();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Atendimentos recentes"
          title="Atendimentos recentes"
          data-testid="recent-tickets-trigger"
          className="relative hover:bg-white/10 hover:text-white"
        >
          <History className="size-4" />
          {items.length > 0 && (
            <span className="absolute top-1.5 right-1.5 size-1.5 rounded-full bg-primary" />
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80">
        <DropdownMenuLabel className="flex items-center justify-between gap-2">
          <span>Atendimentos recentes</span>
          {items.length > 0 && (
            <button
              type="button"
              onClick={clear}
              className="inline-flex items-center gap-1 text-xs font-normal text-muted-foreground hover:text-foreground"
            >
              <Trash2 className="size-3" />
              Limpar
            </button>
          )}
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        {items.length === 0 && (
          <div className="px-2 py-6 text-center text-xs text-muted-foreground">
            Nenhum atendimento consultado recentemente.
          </div>
        )}
        {items.map((item) => (
          <DropdownMenuItem
            key={item.id}
            data-testid="recent-ticket-item"
            className="flex-col items-start gap-0.5 py-2"
            onSelect={() => navigate(`/tickets/${item.id}`)}
          >
            <span className="flex w-full items-center gap-2">
              <span className="font-mono text-xs font-semibold text-primary">{item.number}</span>
              <Clock className="ml-auto size-3 text-muted-foreground" />
              <span className="text-[10px] text-muted-foreground">
                {formatDateTime(item.viewed_at)}
              </span>
            </span>
            <span className="w-full truncate text-sm font-medium">{item.client_name}</span>
            <span className="w-full truncate text-xs text-muted-foreground">
              {item.requester}
              {item.snippet ? ` · ${item.snippet}` : ""}
            </span>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
