"""Validação e sanitização do conteúdo Rich Text (Tiptap → JSON).

A descrição é persistida como JSONB (estrutura JSON do Tiptap) — nunca como
HTML. Antes de gravar, o documento é percorrido e **somente** nós, marcas e
atributos previstos são aceitos; qualquer coisa fora da lista é rejeitada com
`ValueError` (HTTP 422). Isso impede HTML/JS arbitrário e garante que o
renderizador do frontend só encontre tipos de nó que conhece.
"""

import json
import re
from typing import Any

# Limites de proteção contra payloads abusivos.
MAX_DESCRIPTION_BYTES = 400_000
MAX_DEPTH = 40

# --- Nós suportados -------------------------------------------------------
NODES: dict[str, set[str]] = {
    "doc": {"content"},
    "paragraph": {"content"},
    "heading": {"attrs", "content"},
    "text": {"text", "marks"},
    "bulletList": {"content"},
    "orderedList": {"attrs", "content"},
    "listItem": {"content"},
    "blockquote": {"content"},
    "hardBreak": set(),
    "codeBlock": {"attrs", "content"},
    "horizontalRule": set(),
}

NODE_ATTRS: dict[str, set[str]] = {
    "heading": {"level"},
    # Tiptap 3 (extensão List): `start` e `type` (estilo de numeração).
    "orderedList": {"start", "type"},
    "codeBlock": {"language"},
}

# --- Marcas suportadas ----------------------------------------------------
MARKS: dict[str, set[str]] = {
    "bold": set(),
    "italic": set(),
    "underline": set(),
    "strike": set(),
    "code": set(),
    "textStyle": {"color"},
    "highlight": {"color"},
    # O Tiptap inclui `target`, `rel`, `class` e `title` (mesmo nulos) no JSON.
    "link": {"href", "target", "rel", "class", "title"},
}

MARK_ATTRS: dict[str, set[str]] = {
    "textStyle": {"color"},
    "highlight": {"color"},
    "link": {"href", "target", "rel", "class", "title"},
}

ALLOWED_KEYS = {"type", "attrs", "content", "marks", "text"}

_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
# Protocolos absolutos permitidos ou caminhos internos (`/`), nunca `//host`.
_HREF_RE = re.compile(r"^(?:https?:|mailto:|tel:)[^\s\"'<>]+$|^/(?!/)[^\s\"'<>]*$|^#[^\s\"'<>]*$")


def _validate_href(href: Any) -> None:
    if not isinstance(href, str) or not href.strip():
        raise ValueError("Link inválido na descrição.")
    if href != href.strip():
        raise ValueError("Link com espaços nas extremidades na descrição.")
    if not _HREF_RE.match(href):
        raise ValueError("Link com protocolo não permitido na descrição.")


def _validate_color(color: Any, *, field: str) -> None:
    if color is None:
        return
    if not isinstance(color, str) or not _COLOR_RE.match(color):
        raise ValueError(f"Cor inválida ({field}) na descrição.")


def _validate_marks(marks: Any) -> None:
    if marks is None:
        return
    if not isinstance(marks, list):
        raise ValueError("Formatação inválida na descrição.")
    for mark in marks:
        if not isinstance(mark, dict) or not isinstance(mark.get("type"), str):
            raise ValueError("Formatação inválida na descrição.")
        mtype = mark["type"]
        if mtype not in MARKS:
            raise ValueError(f"Formatação não suportada na descrição: {mtype}.")
        unknown = set(mark) - ALLOWED_KEYS
        if unknown:
            raise ValueError(f"Atributo não suportado na formatação: {sorted(unknown)}.")
        attrs = mark.get("attrs")
        if attrs is not None:
            if not isinstance(attrs, dict):
                raise ValueError("Atributos de formatação inválidos.")
            extra = set(attrs) - MARK_ATTRS[mtype]
            if extra:
                raise ValueError(f"Atributo não suportado na formatação: {sorted(extra)}.")
            if mtype == "link":
                _validate_href(attrs.get("href"))
                for optional in ("target", "rel", "class", "title"):
                    value = attrs.get(optional)
                    if value is not None and (not isinstance(value, str) or len(value) > 200):
                        raise ValueError("Atributo de link inválido na descrição.")
            if "color" in attrs:
                _validate_color(attrs.get("color"), field=mtype)


def _validate_node(node: Any, *, depth: int) -> None:
    if depth > MAX_DEPTH:
        raise ValueError("Descrição com estrutura profunda demais.")
    if not isinstance(node, dict) or not isinstance(node.get("type"), str):
        raise ValueError("Descrição em formato inválido.")
    ntype = node["type"]
    if ntype not in NODES:
        raise ValueError(f"Bloco não suportado na descrição: {ntype}.")
    unknown = set(node) - ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Atributo não suportado na descrição: {sorted(unknown)}.")

    attrs = node.get("attrs")
    if attrs is not None:
        if not isinstance(attrs, dict):
            raise ValueError("Atributos inválidos na descrição.")
        extra = set(attrs) - NODE_ATTRS.get(ntype, set())
        if extra:
            raise ValueError(f"Atributo não suportado na descrição: {sorted(extra)}.")
        if ntype == "heading":
            level = attrs.get("level")
            if level not in (1, 2, 3):
                raise ValueError("Nível de título não suportado (use 1, 2 ou 3).")
        if ntype == "orderedList":
            start = attrs.get("start")
            if start is not None and (not isinstance(start, int) or start < 1):
                raise ValueError("Numeração de lista inválida.")
            list_type = attrs.get("type")
            if list_type is not None and (not isinstance(list_type, str) or len(list_type) > 20):
                raise ValueError("Estilo de numeração de lista inválido.")
        if (
            ntype == "codeBlock"
            and attrs.get("language") is not None
            and (not isinstance(attrs["language"], str) or len(attrs["language"]) > 40)
        ):
            raise ValueError("Linguagem de bloco de código inválida.")

    if ntype == "text":
        text = node.get("text")
        if not isinstance(text, str):
            raise ValueError("Texto inválido na descrição.")
        _validate_marks(node.get("marks"))
    elif "text" in node:
        raise ValueError("Texto não permitido neste bloco da descrição.")
    elif node.get("marks"):
        raise ValueError("Formatação não permitida neste bloco da descrição.")

    content = node.get("content")
    if content is None:
        # Bloco sem filhos é estruturalmente válido; a obrigatoriedade do
        # conteúdo textual é verificada por `richtext_has_text`.
        return
    if not isinstance(content, list):
        raise ValueError("Estrutura de descrição inválida.")
    for child in content:
        _validate_node(child, depth=depth + 1)


def validate_richtext(value: Any) -> dict[str, Any]:
    """Valida e devolve o documento Tiptap; lança `ValueError` se inválido."""
    if not isinstance(value, dict):
        raise ValueError("Descrição deve ser um objeto JSON.")
    if value.get("type") != "doc":
        raise ValueError("Descrição em formato inválido.")
    unknown = set(value) - ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Atributo não suportado na descrição: {sorted(unknown)}.")
    _validate_node(value, depth=0)

    try:
        size = len(json.dumps(value, ensure_ascii=False))
    except (TypeError, ValueError) as exc:  # pragma: no cover - defensivo
        raise ValueError("Descrição não serializável.") from exc
    if size > MAX_DESCRIPTION_BYTES:
        raise ValueError("Descrição muito longa.")
    return value


def iter_text_nodes(doc: dict[str, Any]) -> Any:
    """Percorre o documento e gera o texto de cada nó de texto (ordem do documento)."""
    stack = [doc]
    while stack:
        node = stack.pop()
        if not isinstance(node, dict):
            continue
        if node.get("type") == "text" and isinstance(node.get("text"), str):
            yield node["text"]
        content = node.get("content")
        if isinstance(content, list):
            stack.extend(reversed(content))


def richtext_has_text(doc: dict[str, Any]) -> bool:
    """Indica se há algum texto não vazio na descrição."""
    return any(text.strip() for text in iter_text_nodes(doc))


def richtext_to_text(doc: dict[str, Any]) -> str:
    """Extrai o texto puro do documento (útil para testes e auditoria)."""
    return " ".join(text for text in iter_text_nodes(doc) if text.strip())
