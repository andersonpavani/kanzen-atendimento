"""Testes unitários da sanitização de rich text (Tiptap JSON)."""

import pytest

from app.utils.richtext import (
    MAX_DEPTH,
    richtext_has_text,
    richtext_to_text,
    validate_richtext,
)


def doc(*content: dict) -> dict:
    return {"type": "doc", "content": list(content)}


def paragraph(text: str, **extra) -> dict:
    node = {"type": "paragraph", "content": [{"type": "text", "text": text}]}
    node.update(extra)
    return node


def test_accepts_minimal_document():
    value = doc(paragraph("Olá"))
    assert validate_richtext(value) is value


def test_rejects_non_object():
    with pytest.raises(ValueError):
        validate_richtext("doc")


def test_rejects_wrong_root_type():
    with pytest.raises(ValueError):
        validate_richtext({"type": "paragraph"})


def test_rejects_unknown_node():
    with pytest.raises(ValueError):
        validate_richtext(doc({"type": "iframe", "attrs": {"src": "x"}}))


def test_rejects_unknown_attribute():
    with pytest.raises(ValueError):
        validate_richtext(doc(paragraph("Olá", onclick="alert(1)")))


def test_rejects_html_payload_as_text_is_allowed_but_escaped_by_renderer():
    """O texto pode conter `<`, mas nunca é interpretado como HTML (render JSON)."""
    value = doc(paragraph("<script>alert(1)</script>"))
    assert validate_richtext(value)
    assert richtext_to_text(value) == "<script>alert(1)</script>"


def test_accepts_heading_levels_1_to_3():
    for level in (1, 2, 3):
        value = doc(
            {
                "type": "heading",
                "attrs": {"level": level},
                "content": [{"type": "text", "text": "T"}],
            }
        )
        assert validate_richtext(value)


def test_rejects_heading_level_out_of_range():
    with pytest.raises(ValueError):
        validate_richtext(
            doc(
                {
                    "type": "heading",
                    "attrs": {"level": 4},
                    "content": [{"type": "text", "text": "T"}],
                }
            )
        )


def test_accepts_tiptap_ordered_list_attrs():
    """Tiptap 3 usa `start` e `type` (não `order`)."""
    value = doc(
        {
            "type": "orderedList",
            "attrs": {"start": 1, "type": None},
            "content": [
                {
                    "type": "listItem",
                    "content": [paragraph("primeiro")],
                }
            ],
        }
    )
    assert validate_richtext(value)


def test_rejects_invalid_ordered_list_start():
    with pytest.raises(ValueError):
        validate_richtext(
            doc(
                {
                    "type": "orderedList",
                    "attrs": {"start": 0},
                    "content": [{"type": "listItem", "content": [paragraph("x")]}],
                }
            )
        )


def test_accepts_bullet_list():
    value = doc(
        {
            "type": "bulletList",
            "content": [{"type": "listItem", "content": [paragraph("item")]}],
        }
    )
    assert validate_richtext(value)


def test_accepts_allowed_marks():
    value = doc(
        {
            "type": "paragraph",
            "content": [
                {
                    "type": "text",
                    "text": "formatado",
                    "marks": [
                        {"type": "bold"},
                        {"type": "italic"},
                        {"type": "underline"},
                        {"type": "strike"},
                        {"type": "code"},
                        {"type": "textStyle", "attrs": {"color": "#2563eb"}},
                        {"type": "highlight", "attrs": {"color": "#fef08a"}},
                    ],
                }
            ],
        }
    )
    assert validate_richtext(value)


def test_accepts_tiptap_link_with_default_attrs():
    """O Tiptap grava href/target/rel/class/title no JSON do link."""
    value = doc(
        {
            "type": "paragraph",
            "content": [
                {
                    "type": "text",
                    "text": "site",
                    "marks": [
                        {
                            "type": "link",
                            "attrs": {
                                "href": "https://kanzen.dev",
                                "target": "_blank",
                                "rel": "noopener noreferrer nofollow",
                                "class": None,
                                "title": None,
                            },
                        }
                    ],
                }
            ],
        }
    )
    assert validate_richtext(value)


@pytest.mark.parametrize(
    "href",
    [
        "https://exemplo.com",
        "http://exemplo.com",
        "mailto:a@b.com",
        "tel:+551199999999",
        "/interno",
        "#ancora",
    ],
)
def test_accepts_allowed_link_protocols(href: str):
    value = doc(
        {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "x", "marks": [{"type": "link", "attrs": {"href": href}}]}
            ],
        }
    )
    assert validate_richtext(value)


@pytest.mark.parametrize(
    "href",
    [
        "javascript:alert(1)",
        "data:text/html;base64,PHNjcmlwdD4=",
        "vbscript:x",
        "ftp://x",
        "//evil.com",
        " https://x",
    ],
)
def test_rejects_unsafe_links(href: str):
    value = doc(
        {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "x", "marks": [{"type": "link", "attrs": {"href": href}}]}
            ],
        }
    )
    with pytest.raises(ValueError):
        validate_richtext(value)


@pytest.mark.parametrize("color", ["red", "rgb(1,2,3)", "#12", "#12345", "javascript:x"])
def test_rejects_invalid_colors(color: str):
    value = doc(
        {
            "type": "paragraph",
            "content": [
                {
                    "type": "text",
                    "text": "x",
                    "marks": [{"type": "highlight", "attrs": {"color": color}}],
                }
            ],
        }
    )
    with pytest.raises(ValueError):
        validate_richtext(value)


def test_accepts_short_hex_colors():
    for color in ("#fff", "#ffff", "#ffffff", "#ffffffff"):
        value = doc(
            {
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": "x",
                        "marks": [{"type": "textStyle", "attrs": {"color": color}}],
                    }
                ],
            }
        )
        assert validate_richtext(value)


def test_rejects_unknown_mark():
    value = doc(
        {
            "type": "paragraph",
            "content": [{"type": "text", "text": "x", "marks": [{"type": "blink"}]}],
        }
    )
    with pytest.raises(ValueError):
        validate_richtext(value)


def test_rejects_text_on_block_node():
    with pytest.raises(ValueError):
        validate_richtext(doc({"type": "paragraph", "text": "x"}))


def test_rejects_marks_on_block_node():
    with pytest.raises(ValueError):
        validate_richtext(doc({"type": "paragraph", "marks": [{"type": "bold"}]}))


def test_accepts_code_block_and_hard_break():
    value = doc(
        {
            "type": "codeBlock",
            "attrs": {"language": "python"},
            "content": [{"type": "text", "text": "print(1)"}],
        },
        {"type": "paragraph", "content": [{"type": "text", "text": "a"}, {"type": "hardBreak"}]},
        {"type": "horizontalRule"},
        {"type": "blockquote", "content": [paragraph("citação")]},
    )
    assert validate_richtext(value)


def test_rejects_excessive_depth():
    node: dict = {"type": "text", "text": "fundo"}
    for _ in range(MAX_DEPTH + 2):
        node = {"type": "paragraph", "content": [node]}
    with pytest.raises(ValueError):
        validate_richtext({"type": "doc", "content": [node]})


def test_rejects_oversized_document():
    value = doc(paragraph("x" * 400_001))
    with pytest.raises(ValueError):
        validate_richtext(value)


def test_has_text_ignores_whitespace():
    assert not richtext_has_text(doc({"type": "paragraph"}))
    assert not richtext_has_text(doc(paragraph("   \n ")))
    assert richtext_has_text(doc(paragraph("conteúdo")))


def test_to_text_concatenates_in_document_order():
    value = doc(paragraph("primeiro"), paragraph("segundo"))
    assert richtext_to_text(value) == "primeiro segundo"
