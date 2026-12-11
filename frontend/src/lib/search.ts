/** Utilitários de pesquisa no frontend: dobra de acentos e destaque de termos. */

export interface FoldedText {
  folded: string;
  /** Para cada caractere dobrado, o índice no texto original. */
  map: number[];
}

/** Dobra caixa e acentos (NFKD) preservando o mapa para o texto original. */
export function foldWithMap(value: string): FoldedText {
  const folded: string[] = [];
  const map: number[] = [];
  for (let index = 0; index < value.length; index += 1) {
    const char = value[index]!;
    const base = char
      .normalize("NFKD")
      .replace(/\p{Diacritic}/gu, "")
      .toLowerCase();
    for (const item of base || char.toLowerCase()) {
      folded.push(item);
      map.push(index);
    }
  }
  return { folded: folded.join(""), map };
}

export function fold(value: string): string {
  return foldWithMap(value).folded;
}

export interface HighlightPart {
  text: string;
  match: boolean;
}

interface Range {
  start: number;
  end: number;
}

function mergeRanges(ranges: Range[]): Range[] {
  if (ranges.length === 0) return [];
  const sorted = [...ranges].sort((a, b) => a.start - b.start || a.end - b.end);
  const merged: Range[] = [sorted[0]!];
  for (const range of sorted.slice(1)) {
    const last = merged[merged.length - 1]!;
    if (range.start <= last.end) {
      last.end = Math.max(last.end, range.end);
    } else {
      merged.push({ ...range });
    }
  }
  return merged;
}

/**
 * Divide o texto em partes destacadas/não destacadas para o termo pesquisado.
 * Considera acentos, caixa e termos separados por espaço. Funciona também com
 * trechos (`…`) devolvidos pelo backend.
 */
export function highlightParts(text: string, term: string): HighlightPart[] {
  const tokens = term
    .trim()
    .split(/\s+/)
    .map(fold)
    .filter((token) => token.length > 0);
  if (!text || tokens.length === 0) return [{ text, match: false }];

  const { folded, map } = foldWithMap(text);
  const ranges: Range[] = [];
  for (const token of tokens) {
    let from = 0;
    while (from <= folded.length - token.length) {
      const position = folded.indexOf(token, from);
      if (position < 0) break;
      const start = map[position]!;
      const end = map[position + token.length - 1]! + 1;
      ranges.push({ start, end });
      from = position + Math.max(token.length, 1);
    }
  }

  const merged = mergeRanges(ranges);
  if (merged.length === 0) return [{ text, match: false }];

  const parts: HighlightPart[] = [];
  let cursor = 0;
  for (const range of merged) {
    if (range.start > cursor) {
      parts.push({ text: text.slice(cursor, range.start), match: false });
    }
    parts.push({ text: text.slice(range.start, range.end), match: true });
    cursor = range.end;
  }
  if (cursor < text.length) {
    parts.push({ text: text.slice(cursor), match: false });
  }
  return parts;
}
