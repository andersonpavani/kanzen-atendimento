/** Utilitários do documento rich text (JSON do Tiptap). */
import type { RichTextDoc, RichTextNode } from "@/types";

/** Extrai o texto puro de um documento Tiptap (para resumos e prévias). */
export function richTextToPlainText(node: RichTextDoc | null | undefined): string {
  if (!node) return "";
  const parts: string[] = [];

  function walk(current: RichTextNode) {
    if (current.text) parts.push(current.text);
    current.content?.forEach(walk);
  }

  walk(node);
  return parts.join(" ").replace(/\s+/g, " ").trim();
}

/** Documento vazio (parágrafo sem texto) usado para redefinir o editor. */
export const EMPTY_DOC: RichTextDoc = { type: "doc", content: [{ type: "paragraph" }] };

/** Remove marcações e mantém apenas o conteúdo textual (resumo de card). */
export function truncatePlainText(text: string, maxLength = 180): string {
  if (text.length <= maxLength) return text;
  return `${text.slice(0, maxLength).trimEnd()}…`;
}
