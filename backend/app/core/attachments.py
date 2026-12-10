"""Configuração centralizada de formatos permitidos para anexos.

Nenhuma validação de extensão/MIME deve ficar espalhada pelo código: toda a
política vive aqui. Extensões adicionais podem ser liberadas pela variável de
ambiente `ATTACHMENTS_EXTRA_EXTENSIONS` (tratadas como binário genérico).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AttachmentCategory(StrEnum):
    IMAGE = "IMAGE"
    PDF = "PDF"
    DOCUMENT = "DOCUMENT"
    SPREADSHEET = "SPREADSHEET"
    PRESENTATION = "PRESENTATION"
    ARCHIVE = "ARCHIVE"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"
    TEXT = "TEXT"
    OTHER = "OTHER"


# Assinaturas canônicas detectáveis por magic bytes.
SIGNATURE_PNG = "png"
SIGNATURE_JPEG = "jpeg"
SIGNATURE_GIF = "gif"
SIGNATURE_WEBP = "webp"
SIGNATURE_BMP = "bmp"
SIGNATURE_TIFF = "tiff"
SIGNATURE_ICO = "ico"
SIGNATURE_PDF = "pdf"
SIGNATURE_ZIP = "zip"
SIGNATURE_OLE = "ole"
SIGNATURE_GZIP = "gzip"
SIGNATURE_BZIP2 = "bzip2"
SIGNATURE_XZ = "xz"
SIGNATURE_7Z = "7z"
SIGNATURE_RAR = "rar"
SIGNATURE_MP4 = "mp4"
SIGNATURE_MATROSKA = "matroska"
SIGNATURE_OGG = "ogg"
SIGNATURE_FLAC = "flac"
SIGNATURE_MP3 = "mp3"
SIGNATURE_WAV = "wav"
SIGNATURE_AVI = "avi"
SIGNATURE_SVG = "svg"
SIGNATURE_HTML = "html"


@dataclass(frozen=True)
class AllowedFormat:
    extension: str
    mime_type: str
    category: AttachmentCategory
    signatures: frozenset[str] = frozenset()
    # `True` apenas para tipos seguros de renderizar inline no navegador.
    inline: bool = False
    # MIME types adicionais aceitos no upload (além do canônico e octet-stream).
    extra_mimes: frozenset[str] = frozenset()


_BINARY = "application/octet-stream"

# Extensão -> formato canônico. A ordem não importa (chave é a extensão).
_FORMATS: dict[str, AllowedFormat] = {}


def _register(
    extensions: tuple[str, ...],
    mime_type: str,
    category: AttachmentCategory,
    signatures: frozenset[str] = frozenset(),
    *,
    inline: bool = False,
    extra_mimes: tuple[str, ...] = (),
) -> None:
    for extension in extensions:
        _FORMATS[extension] = AllowedFormat(
            extension=extension,
            mime_type=mime_type,
            category=category,
            signatures=signatures,
            inline=inline,
            extra_mimes=frozenset(extra_mimes),
        )


# --- Imagens ---------------------------------------------------------------
_register(("png",), "image/png", AttachmentCategory.IMAGE, frozenset({SIGNATURE_PNG}), inline=True)
_register(
    ("jpg", "jpeg"),
    "image/jpeg",
    AttachmentCategory.IMAGE,
    frozenset({SIGNATURE_JPEG}),
    inline=True,
    extra_mimes=("image/jpg",),
)
_register(("gif",), "image/gif", AttachmentCategory.IMAGE, frozenset({SIGNATURE_GIF}), inline=True)
_register(
    ("webp",), "image/webp", AttachmentCategory.IMAGE, frozenset({SIGNATURE_WEBP}), inline=True
)
_register(("bmp",), "image/bmp", AttachmentCategory.IMAGE, frozenset({SIGNATURE_BMP}), inline=True)
_register(
    ("tif", "tiff"),
    "image/tiff",
    AttachmentCategory.IMAGE,
    frozenset({SIGNATURE_TIFF}),
    inline=True,
)
_register(("ico",), "image/x-icon", AttachmentCategory.IMAGE, frozenset({SIGNATURE_ICO}))
# SVG pode conter conteúdo ativo: aceito apenas como download, nunca inline.
_register(
    ("svg",),
    "image/svg+xml",
    AttachmentCategory.IMAGE,
    frozenset({SIGNATURE_SVG}),
    inline=False,
)

# --- PDF -------------------------------------------------------------------
_register(
    ("pdf",), "application/pdf", AttachmentCategory.PDF, frozenset({SIGNATURE_PDF}), inline=True
)

# --- Documentos ------------------------------------------------------------
_register(
    ("docx",),
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    AttachmentCategory.DOCUMENT,
    frozenset({SIGNATURE_ZIP}),
)
_register(
    ("doc",),
    "application/msword",
    AttachmentCategory.DOCUMENT,
    frozenset({SIGNATURE_OLE}),
)
_register(
    ("odt",),
    "application/vnd.oasis.opendocument.text",
    AttachmentCategory.DOCUMENT,
    frozenset({SIGNATURE_ZIP}),
)
_register(("rtf",), "application/rtf", AttachmentCategory.DOCUMENT, extra_mimes=("text/rtf",))
_register(("txt",), "text/plain", AttachmentCategory.TEXT, inline=True)
_register(
    ("md",), "text/markdown", AttachmentCategory.TEXT, inline=True, extra_mimes=("text/plain",)
)
_register(("log",), "text/plain", AttachmentCategory.TEXT, inline=True)
_register(
    ("csv",),
    "text/csv",
    AttachmentCategory.TEXT,
    inline=True,
    extra_mimes=("text/plain", "application/csv"),
)
_register(
    ("tsv",),
    "text/tab-separated-values",
    AttachmentCategory.TEXT,
    inline=True,
    extra_mimes=("text/plain",),
)
_register(
    ("json",), "application/json", AttachmentCategory.TEXT, inline=True, extra_mimes=("text/plain",)
)
_register(("xml",), "application/xml", AttachmentCategory.TEXT, extra_mimes=("text/xml",))
# HTML é aceito, mas somente como download (nunca executado na origem da app).
_register(("html", "htm"), "text/html", AttachmentCategory.DOCUMENT, frozenset({SIGNATURE_HTML}))
_register(("sql",), "application/sql", AttachmentCategory.TEXT, extra_mimes=("text/plain",))
_register(
    ("yml", "yaml"),
    "application/yaml",
    AttachmentCategory.TEXT,
    extra_mimes=("text/plain", "text/yaml"),
)

# --- Planilhas -------------------------------------------------------------
_register(
    ("xlsx",),
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    AttachmentCategory.SPREADSHEET,
    frozenset({SIGNATURE_ZIP}),
)
_register(
    ("xls",),
    "application/vnd.ms-excel",
    AttachmentCategory.SPREADSHEET,
    frozenset({SIGNATURE_OLE}),
)
_register(
    ("ods",),
    "application/vnd.oasis.opendocument.spreadsheet",
    AttachmentCategory.SPREADSHEET,
    frozenset({SIGNATURE_ZIP}),
)

# --- Apresentações ---------------------------------------------------------
_register(
    ("pptx",),
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    AttachmentCategory.PRESENTATION,
    frozenset({SIGNATURE_ZIP}),
)
_register(
    ("ppt",),
    "application/vnd.ms-powerpoint",
    AttachmentCategory.PRESENTATION,
    frozenset({SIGNATURE_OLE}),
)
_register(
    ("odp",),
    "application/vnd.oasis.opendocument.presentation",
    AttachmentCategory.PRESENTATION,
    frozenset({SIGNATURE_ZIP}),
)

# --- Compactados -----------------------------------------------------------
_register(
    ("zip",),
    "application/zip",
    AttachmentCategory.ARCHIVE,
    frozenset({SIGNATURE_ZIP}),
    extra_mimes=("application/x-zip-compressed",),
)
_register(
    ("rar",),
    "application/vnd.rar",
    AttachmentCategory.ARCHIVE,
    frozenset({SIGNATURE_RAR}),
    extra_mimes=("application/x-rar-compressed",),
)
_register(
    ("7z",), "application/x-7z-compressed", AttachmentCategory.ARCHIVE, frozenset({SIGNATURE_7Z})
)
_register(
    ("gz", "tgz"),
    "application/gzip",
    AttachmentCategory.ARCHIVE,
    frozenset({SIGNATURE_GZIP}),
    extra_mimes=("application/x-gzip",),
)
_register(("bz2",), "application/x-bzip2", AttachmentCategory.ARCHIVE, frozenset({SIGNATURE_BZIP2}))
_register(("xz",), "application/x-xz", AttachmentCategory.ARCHIVE, frozenset({SIGNATURE_XZ}))
_register(("tar",), "application/x-tar", AttachmentCategory.ARCHIVE)

# --- Vídeos ----------------------------------------------------------------
_register(
    ("mp4", "m4v"), "video/mp4", AttachmentCategory.VIDEO, frozenset({SIGNATURE_MP4}), inline=True
)
_register(
    ("mov",),
    "video/quicktime",
    AttachmentCategory.VIDEO,
    frozenset({SIGNATURE_MP4}),
    inline=True,
    extra_mimes=("video/mp4",),
)
_register(
    ("webm",), "video/webm", AttachmentCategory.VIDEO, frozenset({SIGNATURE_MATROSKA}), inline=True
)
_register(("mkv",), "video/x-matroska", AttachmentCategory.VIDEO, frozenset({SIGNATURE_MATROSKA}))
_register(
    ("avi",), "video/x-msvideo", AttachmentCategory.VIDEO, frozenset({SIGNATURE_AVI}), inline=True
)
_register(("ogv",), "video/ogg", AttachmentCategory.VIDEO, frozenset({SIGNATURE_OGG}), inline=True)

# --- Áudios ----------------------------------------------------------------
_register(("mp3",), "audio/mpeg", AttachmentCategory.AUDIO, frozenset({SIGNATURE_MP3}), inline=True)
_register(
    ("wav",),
    "audio/wav",
    AttachmentCategory.AUDIO,
    frozenset({SIGNATURE_WAV}),
    inline=True,
    extra_mimes=("audio/x-wav",),
)
_register(
    ("ogg", "oga"), "audio/ogg", AttachmentCategory.AUDIO, frozenset({SIGNATURE_OGG}), inline=True
)
_register(
    ("flac",),
    "audio/flac",
    AttachmentCategory.AUDIO,
    frozenset({SIGNATURE_FLAC}),
    inline=True,
    extra_mimes=("audio/x-flac",),
)
_register(("m4a",), "audio/mp4", AttachmentCategory.AUDIO, frozenset({SIGNATURE_MP4}), inline=True)
_register(("aac",), "audio/aac", AttachmentCategory.AUDIO, inline=True)


# Formatos genéricos liberados por configuração (sem assinatura conhecida).
_EXTRA_MIME = _BINARY

ALLOWED_FORMATS: dict[str, AllowedFormat] = dict(_FORMATS)

# Extensões cujo conteúdo é considerado "ativo" e nunca deve ser renderizado
# inline na origem principal da aplicação.
ACTIVE_CONTENT_EXTENSIONS = frozenset({"svg", "html", "htm"})


def format_for_extension(
    extension: str, extra_extensions: list[str] | None = None
) -> AllowedFormat | None:
    """Retorna o formato autorizado para a extensão (sem o ponto)."""
    extension = extension.lower().lstrip(".")
    found = ALLOWED_FORMATS.get(extension)
    if found is not None:
        return found
    if extra_extensions and extension in extra_extensions:
        return AllowedFormat(
            extension=extension,
            mime_type=_EXTRA_MIME,
            category=AttachmentCategory.OTHER,
            signatures=frozenset(),
            inline=False,
        )
    return None


def accepted_upload_mimes(fmt: AllowedFormat) -> frozenset[str]:
    """MIME types aceitos no `Content-Type` declarado pelo navegador."""
    return frozenset({fmt.mime_type, *fmt.extra_mimes, _BINARY, ""})


def normalize_mime(value: str | None) -> str:
    """Normaliza o MIME declarado (minúsculo, sem parâmetros)."""
    if not value:
        return ""
    return value.split(";", 1)[0].strip().lower()


def content_signature(head: bytes) -> str | None:
    """Identifica o tipo real do arquivo pelos primeiros bytes (magic bytes)."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return SIGNATURE_PNG
    if head.startswith(b"\xff\xd8\xff"):
        return SIGNATURE_JPEG
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return SIGNATURE_GIF
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return SIGNATURE_WEBP
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return SIGNATURE_WAV
    if head[:4] == b"RIFF" and head[8:12] == b"AVI ":
        return SIGNATURE_AVI
    if head[:4] in (b"\x00\x00\x01\x00", b"\x00\x00\x02\x00"):
        return SIGNATURE_ICO
    if head[:2] == b"BM":
        return SIGNATURE_BMP
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return SIGNATURE_TIFF
    if head.startswith(b"%PDF-"):
        return SIGNATURE_PDF
    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        return SIGNATURE_ZIP
    if head[:4] == b"\xd0\xcf\x11\xe0":
        return SIGNATURE_OLE
    if head[:2] == b"\x1f\x8b":
        return SIGNATURE_GZIP
    if head[:3] == b"BZh":
        return SIGNATURE_BZIP2
    if head[:6] == b"\xfd7zXZ\x00":
        return SIGNATURE_XZ
    if head[:6] == b"7z\xbc\xaf\x27\x1c":
        return SIGNATURE_7Z
    if head[:7] == b"Rar!\x1a\x07\x00" or head[:8] == b"Rar!\x1a\x07\x01\x00":
        return SIGNATURE_RAR
    if head[4:8] == b"ftyp":
        return SIGNATURE_MP4
    if head[:4] == b"\x1aE\xdf\xa3":
        return SIGNATURE_MATROSKA
    if head[:4] == b"OggS":
        return SIGNATURE_OGG
    if head[:4] == b"fLaC":
        return SIGNATURE_FLAC
    if head[:3] == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"\xff\xf1"):
        return SIGNATURE_MP3

    # Conteúdo textual ativo: detectado apenas quando o início é textual.
    sample = head[:2048].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if sample.startswith(b"<"):
        if sample.startswith(b"<!doctype html") or b"<html" in sample:
            return SIGNATURE_HTML
        if b"<svg" in sample:
            return SIGNATURE_SVG
    return None


def validate_signature(fmt: AllowedFormat, head: bytes) -> bool:
    """Valida os magic bytes quando o formato possui assinatura conhecida.

    Formatos sem assinatura (texto puro, por exemplo) não são restringidos por
    este teste — a extensão e o MIME continuam validados.
    """
    if not fmt.signatures:
        return True
    detected = content_signature(head)
    return detected is not None and detected in fmt.signatures


__all__ = [
    "ACTIVE_CONTENT_EXTENSIONS",
    "ALLOWED_FORMATS",
    "AttachmentCategory",
    "AllowedFormat",
    "accepted_upload_mimes",
    "content_signature",
    "format_for_extension",
    "normalize_mime",
    "validate_signature",
]
