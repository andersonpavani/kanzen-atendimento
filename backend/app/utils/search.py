"""Utilidades de pesquisa textual compartilhadas pelos serviços.

A pesquisa é *accent-insensitive* e *case-insensitive*: o PostgreSQL possui a
extensão `unaccent` e a função imutável `kanzen_unaccent()` (criada pela
migration `0007`), usada tanto nas expressões de consulta quanto nos índices
GIN/trigram. Manter a mesma expressão dos dois lados é o que garante o uso do
índice.
"""

from __future__ import annotations

import unicodedata
from typing import Any

from sqlalchemy import func


def normalize_term(value: str) -> str:
    """Remove espaços excedentes (inclusive quebras de linha)."""
    return " ".join(value.split())


def escape_like(value: str) -> str:
    """Escapa curingas de `LIKE`/`ILIKE` para que sejam tratados como texto."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_like(column: Any, term: str) -> Any:
    """Compara a coluna com `term` sem diferenciar caixa nem acentos.

    A expressão `kanzen_unaccent(lower(coluna))` é idêntica à usada nos índices
    GIN/trigram, portanto consultas com `%texto%` ainda podem usar o índice.
    """
    escaped = escape_like(normalize_term(term))
    pattern = f"%{escaped}%"
    return func.kanzen_unaccent(func.lower(column)).like(
        func.kanzen_unaccent(func.lower(pattern)), escape="\\"
    )


def search_prefix(column: Any, term: str) -> Any:
    """Variante de prefixo (usada para priorizar números exatos/iniciais)."""
    escaped = escape_like(normalize_term(term))
    return func.kanzen_unaccent(func.lower(column)).like(
        func.kanzen_unaccent(func.lower(f"{escaped}%")), escape="\\"
    )


def only_digits(value: str) -> str:
    """Mantém apenas dígitos (pesquisa de CNPJ com ou sem máscara)."""
    return "".join(ch for ch in value if ch.isdigit())


def fold_text(value: str) -> tuple[str, list[int]]:
    """Dobra caixa e acentos preservando o mapa para o texto original.

    Retorna o texto dobrado e, para cada caractere dobrado, o índice do
    caractere original. É usado para destacar o trecho correspondente da
    descrição sem alterar o conteúdo exibido.
    """
    folded: list[str] = []
    mapping: list[int] = []
    for index, char in enumerate(value):
        decomposed = unicodedata.normalize("NFKD", char)
        base = "".join(item for item in decomposed if not unicodedata.combining(item))
        base = (base or char).lower()
        for item in base:
            folded.append(item)
            mapping.append(index)
    return "".join(folded), mapping


def build_snippet(text: str, term: str, *, limit: int = 180) -> str:
    """Extrai um trecho da descrição ao redor do termo pesquisado.

    Quando o termo não aparece na descrição (por exemplo, a busca encontrou o
    número ou o cliente), devolve o início do texto como contexto.
    """
    clean = " ".join((text or "").split())
    if not clean:
        return ""

    folded_text, mapping = fold_text(clean)
    folded_term = fold_text(term)[0]
    position = folded_text.find(folded_term) if folded_term else -1

    if position < 0:
        snippet = clean[:limit]
        return f"{snippet}…" if len(clean) > limit else snippet

    match_start = mapping[position]
    match_end = mapping[position + len(folded_term) - 1] + 1
    start = max(0, match_start - 60)
    end = min(len(clean), max(match_end + 60, start + limit))
    snippet = clean[start:end]
    if start > 0:
        snippet = f"…{snippet}"
    if end < len(clean):
        snippet = f"{snippet}…"
    return snippet


__all__ = [
    "build_snippet",
    "escape_like",
    "fold_text",
    "normalize_term",
    "only_digits",
    "search_like",
    "search_prefix",
]
