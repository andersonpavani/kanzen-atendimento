/**
 * Combobox de pesquisa (Popover + lista filtrada).
 *
 * Usado para cliente, solicitante (com sugestões do backend) e para escolher
 * um atendimento ao criar vínculos. Funciona com opções locais ou assíncronas
 * (`onSearchChange` envia a palavra-chave para a API).
 */
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Check, ChevronsUpDown, X } from "lucide-react";
import { cn } from "cn";

import { Spinner } from "@/components/spinner";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export interface ComboboxOption {
  value: string;
  label: string;
  description?: string;
}

interface ComboboxProps {
  options: ComboboxOption[];
  value?: string | null;
  /** Rótulo da opção selecionada quando ela não está na lista carregada. */
  selectedLabel?: string | null;
  onChange: (value: string | null) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  emptyText?: string;
  loading?: boolean;
  disabled?: boolean;
  allowClear?: boolean;
  onSearchChange?: (query: string) => void;
  id?: string;
  className?: string;
}

export function Combobox({
  options,
  value = null,
  selectedLabel = null,
  onChange,
  placeholder = "Selecione...",
  searchPlaceholder = "Pesquisar...",
  emptyText = "Nenhum resultado encontrado.",
  loading = false,
  disabled = false,
  allowClear = false,
  onSearchChange,
  id,
  className,
}: ComboboxProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const selected = useMemo(
    () => options.find((option) => option.value === value) ?? null,
    [options, value],
  );
  const displayLabel = selected?.label ?? selectedLabel ?? "";

  const visible = useMemo(() => {
    if (onSearchChange) return options; // filtragem acontece no servidor
    const term = query.trim().toLowerCase();
    if (!term) return options;
    return options.filter(
      (option) =>
        option.label.toLowerCase().includes(term) ||
        (option.description ?? "").toLowerCase().includes(term),
    );
  }, [options, query, onSearchChange]);

  // Reinicia a pesquisa ao abrir/fechar (evento, não efeito).
  function handleOpenChange(next: boolean) {
    setOpen(next);
    setQuery("");
    setActiveIndex(0);
  }

  function select(option: ComboboxOption) {
    onChange(option.value);
    setOpen(false);
    setQuery("");
    setActiveIndex(0);
  }

  const safeIndex = Math.min(activeIndex, Math.max(visible.length - 1, 0));

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex(Math.min(safeIndex + 1, visible.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex(Math.max(safeIndex - 1, 0));
    } else if (event.key === "Enter") {
      const option = visible[safeIndex];
      if (open && option) {
        event.preventDefault();
        select(option);
      }
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className={cn("relative", className)}>
      <Popover open={open} onOpenChange={handleOpenChange}>
        <div className="relative">
          <PopoverTrigger asChild>
            <button
              type="button"
              id={id}
              disabled={disabled}
              className="border-input placeholder:text-muted-foreground flex h-9 w-full items-center rounded-md border bg-transparent px-3 py-1 text-sm shadow-xs transition-colors outline-none focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-[3px] disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span
                className={cn(
                  "flex-1 truncate text-left",
                  !displayLabel && "text-muted-foreground",
                )}
              >
                {displayLabel || placeholder}
              </span>
              <ChevronsUpDown className="size-4 shrink-0 text-muted-foreground" />
            </button>
          </PopoverTrigger>

          {allowClear && displayLabel && !disabled && (
            <button
              type="button"
              aria-label="Limpar seleção"
              className="absolute top-1/2 right-8 -translate-y-1/2 rounded-md p-0.5 text-muted-foreground hover:text-foreground"
              onClick={() => onChange(null)}
            >
              <X className="size-3.5" />
            </button>
          )}
        </div>

        <PopoverContent
          className="w-[var(--radix-popover-trigger-width)] p-0"
          align="start"
          onOpenAutoFocus={(event) => {
            event.preventDefault();
            inputRef.current?.focus();
          }}
        >
          <div className="border-b p-2">
            <Input
              ref={inputRef}
              value={query}
              placeholder={searchPlaceholder}
              className="h-8"
              onChange={(event) => {
                setQuery(event.target.value);
                setActiveIndex(0);
                onSearchChange?.(event.target.value);
              }}
              onKeyDown={handleKeyDown}
            />
          </div>

          <div className="max-h-64 overflow-y-auto p-1">
            {loading && (
              <div className="flex items-center justify-center gap-2 py-6 text-sm text-muted-foreground">
                <Spinner className="size-4" /> Carregando...
              </div>
            )}

            {!loading && visible.length === 0 && (
              <p className="px-2 py-6 text-center text-sm text-muted-foreground">{emptyText}</p>
            )}

            {!loading &&
              visible.map((option, index) => (
                <button
                  key={option.value}
                  type="button"
                  className={cn(
                    "flex w-full items-start gap-2 rounded-md px-2 py-1.5 text-left text-sm outline-none",
                    index === safeIndex && "bg-accent",
                  )}
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => select(option)}
                >
                  <Check
                    className={cn(
                      "mt-0.5 size-4 shrink-0",
                      option.value === value ? "opacity-100" : "opacity-0",
                    )}
                  />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate">{option.label}</span>
                    {option.description && (
                      <span className="block truncate text-xs text-muted-foreground">
                        {option.description}
                      </span>
                    )}
                  </span>
                </button>
              ))}
          </div>
        </PopoverContent>
      </Popover>
    </div>
  );
}
