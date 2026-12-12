/**
 * Editor rich text (Tiptap) e visualização somente leitura.
 *
 * Recursos: negrito, itálico, sublinhado, cor do texto, destaque, títulos,
 * listas ordenadas/não ordenadas, links, desfazer e refazer.
 * O conteúdo é armazenado como JSON (estrutura do Tiptap) — nunca HTML bruto.
 */
import { useEffect, useRef, type ReactNode } from "react";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Highlight from "@tiptap/extension-highlight";
import { Color, TextStyle } from "@tiptap/extension-text-style";
import { Placeholder } from "@tiptap/extensions";
import {
  Bold,
  Highlighter,
  Italic,
  Link2,
  List,
  ListOrdered,
  Redo2,
  Underline,
  Undo2,
  Unlink,
} from "lucide-react";
import { cn } from "cn";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { RichTextDoc } from "@/types";

/** Cores de texto oferecidas na barra de ferramentas. */
const TEXT_COLORS = [
  { value: "#0f172a", label: "Preto" },
  { value: "#dc2626", label: "Vermelho" },
  { value: "#ea580c", label: "Laranja" },
  { value: "#ca8a04", label: "Amarelo" },
  { value: "#16a34a", label: "Verde" },
  { value: "#2563eb", label: "Azul" },
  { value: "#7c3aed", label: "Roxo" },
  { value: "#db2777", label: "Rosa" },
];

/** Cores de destaque (fundo) oferecidas na barra de ferramentas. */
const HIGHLIGHT_COLORS = [
  { value: "#fef08a", label: "Amarelo" },
  { value: "#bbf7d0", label: "Verde" },
  { value: "#bfdbfe", label: "Azul" },
  { value: "#fbcfe8", label: "Rosa" },
];

const EDITOR_CLASS =
  "min-h-40 w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-[3px] disabled:cursor-not-allowed disabled:opacity-50";

function buildExtensions() {
  return [
    StarterKit.configure({
      heading: { levels: [1, 2, 3] },
      link: {
        openOnClick: false,
        autolink: true,
        protocols: ["http", "https", "mailto", "tel"],
        HTMLAttributes: { rel: "noopener noreferrer nofollow", target: "_blank" },
      },
    }),
    TextStyle,
    Color,
    Highlight.configure({ multicolor: true }),
    Placeholder.configure({ placeholder: "Descreva o atendimento..." }),
  ];
}

function ToolbarButton({
  onClick,
  active = false,
  disabled = false,
  label,
  children,
}: {
  onClick: () => void;
  active?: boolean;
  disabled?: boolean;
  label: string;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={active}
      disabled={disabled}
      onMouseDown={(event) => event.preventDefault()}
      onClick={onClick}
      className={cn(
        "inline-flex size-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:opacity-40",
        active && "bg-accent text-accent-foreground",
      )}
    >
      {children}
    </button>
  );
}

function ColorMenu({
  colors,
  onPick,
  label,
}: {
  colors: { value: string; label: string }[];
  onPick: (value: string) => void;
  label: string;
}) {
  return (
    <div className="group relative">
      <button
        type="button"
        title={label}
        aria-label={label}
        onMouseDown={(event) => event.preventDefault()}
        className="inline-flex size-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
      >
        <span className="flex flex-col items-center leading-none" aria-hidden>
          <span className="text-[10px] font-bold">A</span>
          <span className="mt-0.5 h-1 w-4 rounded-md" style={{ backgroundColor: "#2563eb" }} />
        </span>
      </button>
      <div className="invisible absolute top-full left-0 z-20 pt-1 group-hover:visible group-focus-within:visible">
        <div className="flex gap-1 rounded-md border bg-popover p-1 shadow-md">
          {colors.map((color) => (
            <button
              key={color.value}
              type="button"
              title={color.label}
              aria-label={`${label}: ${color.label}`}
              className="size-5 rounded-md border border-black/10"
              style={{ backgroundColor: color.value }}
              onClick={() => onPick(color.value)}
            />
          ))}
        </div>
      </div>
    </div>
  );
}

interface RichTextEditorProps {
  value: RichTextDoc | null;
  onChange: (value: RichTextDoc) => void;
  disabled?: boolean;
  id?: string;
  placeholder?: string;
  className?: string;
}

export function RichTextEditor({
  value,
  onChange,
  disabled = false,
  className,
}: RichTextEditorProps) {
  const changeRef = useRef(onChange);
  useEffect(() => {
    changeRef.current = onChange;
  }, [onChange]);

  const editor = useEditor({
    extensions: buildExtensions(),
    editable: !disabled,
    content: value ?? undefined,
    editorProps: { attributes: { class: EDITOR_CLASS } },
    onUpdate: ({ editor: current }) => {
      changeRef.current(current.getJSON() as RichTextDoc);
    },
  });

  // Sincroniza mudanças externas (troca de atendimento / carregamento).
  useEffect(() => {
    if (!editor || !value) return;
    const current = JSON.stringify(editor.getJSON());
    const next = JSON.stringify(value);
    if (current !== next) {
      editor.commands.setContent(value, { emitUpdate: false });
    }
  }, [editor, value]);

  useEffect(() => {
    editor?.setEditable(!disabled);
  }, [editor, disabled]);

  if (!editor) {
    return <div className={cn(EDITOR_CLASS, "animate-pulse", className)} aria-hidden />;
  }

  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex flex-wrap items-center gap-0.5 rounded-md border bg-muted/40 p-1">
        <ToolbarButton
          label="Negrito"
          active={editor.isActive("bold")}
          onClick={() => editor.chain().focus().toggleBold().run()}
        >
          <Bold className="size-4" />
        </ToolbarButton>
        <ToolbarButton
          label="Itálico"
          active={editor.isActive("italic")}
          onClick={() => editor.chain().focus().toggleItalic().run()}
        >
          <Italic className="size-4" />
        </ToolbarButton>
        <ToolbarButton
          label="Sublinhado"
          active={editor.isActive("underline")}
          onClick={() => editor.chain().focus().toggleUnderline().run()}
        >
          <Underline className="size-4" />
        </ToolbarButton>

        <span className="mx-1 h-5 w-px bg-border" aria-hidden />

        <ColorMenu
          label="Cor do texto"
          colors={TEXT_COLORS}
          onPick={(color) => editor.chain().focus().setColor(color).run()}
        />
        <ToolbarButton
          label="Remover cor do texto"
          disabled={!editor.isActive("textStyle")}
          onClick={() => editor.chain().focus().unsetColor().run()}
        >
          <span className="text-[10px] font-bold text-muted-foreground">A×</span>
        </ToolbarButton>

        <ColorMenu
          label="Destaque"
          colors={HIGHLIGHT_COLORS}
          onPick={(color) => editor.chain().focus().setHighlight({ color }).run()}
        />
        <ToolbarButton
          label="Destaque"
          active={editor.isActive("highlight")}
          onClick={() => editor.chain().focus().toggleHighlight().run()}
        >
          <Highlighter className="size-4" />
        </ToolbarButton>

        <span className="mx-1 h-5 w-px bg-border" aria-hidden />

        <Select
          value={
            editor.isActive("heading", { level: 1 })
              ? "1"
              : editor.isActive("heading", { level: 2 })
                ? "2"
                : editor.isActive("heading", { level: 3 })
                  ? "3"
                  : "paragraph"
          }
          onValueChange={(next) => {
            if (next === "paragraph") {
              editor.chain().focus().setParagraph().run();
            } else {
              editor
                .chain()
                .focus()
                .setHeading({ level: Number(next) as 1 | 2 | 3 })
                .run();
            }
          }}
        >
          <SelectTrigger className="h-8 w-36 text-xs">
            <SelectValue placeholder="Texto" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="paragraph">Texto normal</SelectItem>
            <SelectItem value="1">Título 1</SelectItem>
            <SelectItem value="2">Título 2</SelectItem>
            <SelectItem value="3">Título 3</SelectItem>
          </SelectContent>
        </Select>

        <ToolbarButton
          label="Lista não ordenada"
          active={editor.isActive("bulletList")}
          onClick={() => editor.chain().focus().toggleBulletList().run()}
        >
          <List className="size-4" />
        </ToolbarButton>
        <ToolbarButton
          label="Lista ordenada"
          active={editor.isActive("orderedList")}
          onClick={() => editor.chain().focus().toggleOrderedList().run()}
        >
          <ListOrdered className="size-4" />
        </ToolbarButton>

        <span className="mx-1 h-5 w-px bg-border" aria-hidden />

        <ToolbarButton
          label="Inserir link"
          active={editor.isActive("link")}
          onClick={() => {
            if (editor.isActive("link")) {
              editor.chain().focus().unsetLink().run();
              return;
            }
            const href = window.prompt("URL do link:", "https://");
            if (!href) return;
            if (/^(https?:|mailto:|tel:|\/|#)/i.test(href)) {
              editor.chain().focus().setLink({ href }).run();
            } else {
              window.alert("Use um endereço http(s), mailto:, tel:, / ou #.");
            }
          }}
        >
          <Link2 className="size-4" />
        </ToolbarButton>
        <ToolbarButton
          label="Remover link"
          disabled={!editor.isActive("link")}
          onClick={() => editor.chain().focus().unsetLink().run()}
        >
          <Unlink className="size-4" />
        </ToolbarButton>

        <span className="mx-1 h-5 w-px bg-border" aria-hidden />

        <ToolbarButton
          label="Desfazer"
          disabled={!editor.can().undo()}
          onClick={() => editor.chain().focus().undo().run()}
        >
          <Undo2 className="size-4" />
        </ToolbarButton>
        <ToolbarButton
          label="Refazer"
          disabled={!editor.can().redo()}
          onClick={() => editor.chain().focus().redo().run()}
        >
          <Redo2 className="size-4" />
        </ToolbarButton>
      </div>

      <EditorContent editor={editor} />
    </div>
  );
}

/** Renderização segura do conteúdo (sem edição) — usado na tela de detalhes. */
export function RichTextView({
  content,
  className,
}: {
  content: RichTextDoc | null;
  className?: string;
}) {
  const editor = useEditor({
    editable: false,
    extensions: buildExtensions(),
    content: content ?? undefined,
    editorProps: { attributes: { class: cn("tiptap-readonly", className) } },
  });

  useEffect(() => {
    if (!editor || editor.isDestroyed || !content) return;
    const current = JSON.stringify(editor.getJSON());
    if (current !== JSON.stringify(content) && !editor.isDestroyed) {
      editor.commands.setContent(content, { emitUpdate: false });
    }
  }, [editor, content]);

  // O React StrictMode desmonta/monta o efeito do Tiptap; durante essa janela
  // o editor pode ter sido destruído. Nunca acessar `commands` nesse estado.
  if (!editor || editor.isDestroyed) {
    return <div className="min-h-8 animate-pulse rounded-md bg-muted" aria-hidden />;
  }

  return <EditorContent editor={editor} />;
}
