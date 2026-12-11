/**
 * Prévia compacta de rich text para cards.
 *
 * - A prévia mantém apenas formatação inline (negrito, itálico, links, cores,
 *   destaque, código) e achata títulos/listas em uma única linha de texto.
 * - O conteúdo completo (com títulos, listas e parágrafos) é exibido em um
 *   popover somente quando aberto, evitando renderizar um editor por card.
 * - Nada é inserido via HTML: os nós do Tiptap são convertidos em elementos
 *   React, preservando a sanitização feita pelo backend.
 */
import {
  Suspense,
  lazy,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type MouseEvent,
  type ReactNode,
} from "react";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import type { RichTextDoc, RichTextNode } from "@/types";

// O renderizador Tiptap completo só é carregado quando o popover abre.
const RichTextView = lazy(() =>
  import("@/components/rich-text-editor").then((m) => ({ default: m.RichTextView })),
);

interface InlineRun {
  text: string;
  marks: NonNullable<RichTextNode["marks"]>;
}

const BLOCK_TYPES = new Set([
  "paragraph",
  "heading",
  "blockquote",
  "listItem",
  "codeBlock",
  "horizontalRule",
]);

const HEX_COLOR = /^#[0-9a-f]{3,8}$/i;

function collectRuns(
  doc: RichTextDoc | null | undefined,
  maxLength: number,
): {
  runs: InlineRun[];
  truncated: boolean;
} {
  const runs: InlineRun[] = [];
  let remaining = maxLength;
  let truncated = false;

  function push(text: string, marks: InlineRun["marks"] = []) {
    if (!text || remaining <= 0) return;
    const normalized = text.replace(/\s+/g, " ");
    if (!normalized) return;
    if (normalized.length > remaining) {
      runs.push({ text: normalized.slice(0, remaining), marks });
      remaining = 0;
      truncated = true;
      return;
    }
    runs.push({ text: normalized, marks });
    remaining -= normalized.length;
  }

  function walk(node: RichTextNode) {
    if (remaining <= 0) {
      truncated = true;
      return;
    }
    if (node.type === "text") {
      push(node.text ?? "", node.marks ?? []);
      return;
    }
    if (node.type === "hardBreak") {
      push(" ");
      return;
    }
    if (node.type === "horizontalRule") {
      push(" — ");
      return;
    }
    node.content?.forEach(walk);
    if (BLOCK_TYPES.has(node.type) && remaining > 0) {
      push(" ");
    }
  }

  if (doc) walk(doc);
  return { runs, truncated };
}

function styleForMarks(marks: InlineRun["marks"]): { className: string; style: CSSProperties } {
  let className = "";
  const style: CSSProperties = {};

  for (const mark of marks) {
    switch (mark.type) {
      case "bold":
        className += " font-semibold";
        break;
      case "italic":
        className += " italic";
        break;
      case "underline":
        className += " underline underline-offset-2";
        break;
      case "strike":
        className += " line-through";
        break;
      case "code":
        className += " rounded-md bg-muted px-1 py-0.5 font-mono text-[0.7rem]";
        break;
      case "link":
        className += " text-primary underline underline-offset-2";
        break;
      case "highlight": {
        const color = mark.attrs?.color;
        if (typeof color === "string" && HEX_COLOR.test(color)) {
          style.backgroundColor = color;
        }
        break;
      }
      case "textStyle": {
        const color = mark.attrs?.color;
        if (typeof color === "string" && HEX_COLOR.test(color)) {
          style.color = color;
        }
        break;
      }
      default:
        break;
    }
  }

  return { className: className.trim(), style };
}

export function RichTextInline({
  content,
  maxLength = 420,
  className,
}: {
  content: RichTextDoc | null | undefined;
  maxLength?: number;
  className?: string;
}) {
  const { runs, truncated } = useMemo(() => collectRuns(content, maxLength), [content, maxLength]);

  if (runs.length === 0) return null;

  return (
    <span className={className}>
      {runs.map((run, index) => {
        const { className: markClass, style } = styleForMarks(run.marks);
        const link = run.marks.find((mark) => mark.type === "link");
        const href = link?.attrs?.href;
        return (
          <span
            key={index}
            className={markClass}
            style={style}
            title={typeof href === "string" ? href : undefined}
          >
            {run.text}
          </span>
        );
      })}
      {truncated && <span aria-hidden>…</span>}
    </span>
  );
}

function stopCardNavigation(event: MouseEvent) {
  event.stopPropagation();
}

/**
 * Descrição do card: prévia inline com formatação + popover com o documento
 * completo. Abre por clique/foco no texto ou por hover (com pequeno atraso para
 * evitar popovers ao apenas atravessar a lista com o mouse).
 */
export function RichTextCardDescription({
  content,
  className,
  previewClassName,
  hint = true,
}: {
  content: RichTextDoc | null | undefined;
  className?: string;
  previewClassName?: string;
  hint?: boolean;
}): ReactNode {
  const [open, setOpen] = useState(false);
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const hoverTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pointerOnTrigger = useRef(false);
  const pointerOnContent = useRef(false);
  const openedByHover = useRef(false);

  function clearTimers() {
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
    if (hoverTimer.current) {
      clearTimeout(hoverTimer.current);
      hoverTimer.current = null;
    }
  }

  useEffect(() => clearTimers, []);

  function scheduleOpen() {
    clearTimers();
    hoverTimer.current = setTimeout(() => {
      if (pointerOnTrigger.current) {
        openedByHover.current = true;
        setOpen(true);
      }
    }, 180);
  }

  function scheduleClose() {
    clearTimers();
    closeTimer.current = setTimeout(() => {
      // Só fecha quando o ponteiro não está nem no gatilho nem no conteúdo.
      // Sem isso, o foco devolvido pelo Radix ao fechar reabre o popover e
      // cria o loop de abrir/fechar relatado.
      if (!pointerOnTrigger.current && !pointerOnContent.current) {
        setOpen(false);
      }
    }, 180);
  }

  function handleOpenChange(next: boolean) {
    setOpen(next);
    if (!next) {
      pointerOnTrigger.current = false;
      pointerOnContent.current = false;
      clearTimers();
    }
  }

  const hasText = Boolean(content);

  if (!hasText) return null;

  return (
    <Popover open={open} onOpenChange={handleOpenChange}>
      <PopoverTrigger asChild>
        <button
          type="button"
          title="Ver descrição completa"
          className={cn(
            "block w-full cursor-help rounded-md text-left outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
            className,
          )}
          onClick={(event) => {
            stopCardNavigation(event);
            openedByHover.current = false;
            setOpen(true);
          }}
          onPointerEnter={() => {
            pointerOnTrigger.current = true;
            scheduleOpen();
          }}
          onPointerLeave={() => {
            pointerOnTrigger.current = false;
            scheduleClose();
          }}
        >
          <RichTextInline
            content={content}
            className={cn(
              "block whitespace-normal text-xs text-muted-foreground",
              previewClassName,
            )}
          />
          {hint && (
            <span className="mt-0.5 inline-block text-[11px] font-medium text-primary underline-offset-4">
              Ver descrição
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent
        align="start"
        sideOffset={6}
        className="max-h-80 w-80 overflow-y-auto sm:w-96"
        onCloseAutoFocus={(event) => {
          // Aberto por hover: não devolver o foco ao gatilho, senão a descrição
          // fica com anel de foco azul mesmo sem o usuário ter clicado nela.
          if (openedByHover.current) {
            event.preventDefault();
          }
        }}
        onPointerEnter={() => {
          pointerOnContent.current = true;
          clearTimers();
        }}
        onPointerLeave={() => {
          pointerOnContent.current = false;
          scheduleClose();
        }}
        onClick={stopCardNavigation}
      >
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Descrição
        </p>
        <Suspense fallback={<div className="h-16 animate-pulse rounded-md bg-muted" />}>
          <RichTextView content={content ?? null} className="text-sm" />
        </Suspense>
      </PopoverContent>
    </Popover>
  );
}
