/** Rota de edição de atendimento. */
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { ticketsService } from "@/services/tickets.service";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

import { TicketForm } from "./ticket-form";

export function EditTicketPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();

  const {
    data: ticket,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["ticket", id],
    queryFn: () => ticketsService.get(id),
    enabled: Boolean(id),
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (isError || !ticket) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <p className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
          {error instanceof ApiError ? error.message : "Atendimento não encontrado."}
        </p>
        <Button variant="outline" onClick={() => navigate("/backlog")}>
          Voltar ao backlog
        </Button>
      </div>
    );
  }

  return <TicketForm ticket={ticket} />;
}
