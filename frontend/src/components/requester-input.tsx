/**
 * Campo de solicitante com sugestões do histórico do cliente.
 *
 * Não existe cadastro próprio de contatos: as sugestões vêm dos atendimentos
 * anteriores da mesma empresa (busca parcial, sem diferenciar maiúsculas).
 * O usuário pode selecionar uma sugestão ou digitar um nome novo.
 */
import { useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, UserRound } from "lucide-react";

import { ticketsService } from "@/services/tickets.service";
import { Input } from "@/components/ui/input";
import { Popover, PopoverAnchor, PopoverContent } from "@/components/ui/popover";
import { useDebounced } from "@/lib/use-debounced";

interface RequesterInputProps {
  clientId?: string | null;
  value: string;
  onChange: (value: string) => void;
  id?: string;
  placeholder?: string;
  disabled?: boolean;
}

export function RequesterInput({
  clientId,
  value,
  onChange,
  id,
  placeholder = "Nome do solicitante",
  disabled = false,
}: RequesterInputProps) {
  const [open, setOpen] = useState(false);
  const anchorRef = useRef<HTMLDivElement>(null);
  const debouncedValue = useDebounced(value, 250);

  const { data, isLoading: loading } = useQuery({
    queryKey: ["requesters", clientId, debouncedValue],
    queryFn: () =>
      ticketsService.requesters(clientId!, {
        q: debouncedValue.trim() || undefined,
        limit: 10,
      }),
    enabled: Boolean(clientId) && open,
  });

  const visible = useMemo(() => {
    const suggestions = data?.items ?? [];
    const term = value.trim().toLowerCase();
    if (!term) return suggestions;
    return suggestions.filter((item) => item.toLowerCase().includes(term));
  }, [data, value]);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <div className="relative">
        <PopoverAnchor asChild>
          <div ref={anchorRef} className="relative">
            <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              id={id}
              value={value}
              disabled={disabled}
              placeholder={placeholder}
              className="pl-9"
              autoComplete="off"
              aria-expanded={open}
              aria-autocomplete="list"
              onChange={(event) => {
                onChange(event.target.value);
                setOpen(true);
              }}
              onClick={() => setOpen(true)}
              onFocus={() => setOpen(true)}
            />
          </div>
        </PopoverAnchor>
      </div>

      <PopoverContent
        className="w-[var(--radix-popover-trigger-width)] p-0"
        align="start"
        onOpenAutoFocus={(event) => event.preventDefault()}
        onInteractOutside={(event) => {
          // O clique que dá foco ao input não pode ser interpretado como
          // clique fora (o anchor não é o Trigger do Radix).
          const target = event.target as Node | null;
          if (target && anchorRef.current?.contains(target)) {
            event.preventDefault();
          }
        }}
      >
        <div className="border-b px-3 py-2 text-xs text-muted-foreground">
          {clientId
            ? "Solicitantes usados neste cliente"
            : "Selecione um cliente para ver sugestões"}
        </div>

        <div className="max-h-56 overflow-y-auto p-1">
          {loading && (
            <p className="px-2 py-4 text-center text-sm text-muted-foreground">Carregando...</p>
          )}

          {!loading && clientId && visible.length === 0 && (
            <p className="px-2 py-4 text-center text-sm text-muted-foreground">
              Nenhuma sugestão — informe um nome novo.
            </p>
          )}

          {!loading &&
            visible.map((item) => (
              <button
                key={item}
                type="button"
                className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => {
                  onChange(item);
                  setOpen(false);
                }}
              >
                <UserRound className="size-3.5 text-muted-foreground" />
                <span className="truncate">{item}</span>
              </button>
            ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}
