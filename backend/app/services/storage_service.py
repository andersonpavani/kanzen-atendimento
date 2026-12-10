"""Abstração de armazenamento de anexos (Fase 4).

A primeira implementação grava em disco local, em volume persistente. A
interface (`StorageBackend`) permite substituir por S3 ou serviço compatível
sem alterar as regras de negócio.

Segurança:
* as chaves físicas são geradas pelo backend (nunca pelo usuário);
* toda chave é validada e resolvida dentro do diretório raiz;
* arquivos temporários ficam em `.staging` e são promovidos de forma atômica;
* nada é servido diretamente pelo servidor web — o acesso passa pela API
  autenticada.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from contextlib import suppress
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Protocol

from app.core.config import get_settings


class StorageError(Exception):
    """Falha de armazenamento (arquivo ausente, chave inválida, IO)."""


def generate_storage_key(ticket_id: uuid.UUID, extension: str) -> str:
    """Chave física aleatória e organizada por atendimento.

    O nome original nunca participa do caminho físico. A chave é opaca e não
    pode ser escolhida pelo usuário.
    """
    suffix = f".{extension.lower().lstrip('.')}" if extension else ""
    ticket_hex = ticket_id.hex
    return f"{ticket_hex[:2]}/{ticket_hex}/{uuid.uuid4().hex}{suffix}"


class StorageBackend(Protocol):
    """Contrato mínimo de armazenamento de arquivos."""

    def create_temp_path(self) -> Path: ...

    def remove_temp(self, path: Path) -> None: ...

    def save_path(self, source_path: Path, key: str) -> None: ...

    def save(self, source: BinaryIO, key: str) -> int: ...

    def open(self, key: str) -> BinaryIO: ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...


class LocalStorage:
    """Armazenamento local em volume persistente."""

    STAGING_DIR = ".staging"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()
        self.staging = self.root / self.STAGING_DIR
        self.root.mkdir(parents=True, exist_ok=True, mode=0o750)
        self.staging.mkdir(parents=True, exist_ok=True, mode=0o700)

    # -- caminhos -----------------------------------------------------------
    def _resolve(self, key: str) -> Path:
        if not key or "\x00" in key or "\\" in key:
            raise StorageError("Chave de armazenamento inválida.")
        pure = PurePosixPath(key)
        if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
            raise StorageError("Chave de armazenamento inválida.")
        if pure.parts[0] == self.STAGING_DIR:
            raise StorageError("Chave de armazenamento inválida.")
        candidate = (self.root / Path(*pure.parts)).resolve()
        if not candidate.is_relative_to(self.root):
            raise StorageError("Chave de armazenamento inválida.")
        if candidate.is_relative_to(self.staging):
            raise StorageError("Chave de armazenamento inválida.")
        return candidate

    @staticmethod
    def generate_key(ticket_id: uuid.UUID, extension: str) -> str:
        """Gera chave física aleatória, organizada por atendimento."""
        return generate_storage_key(ticket_id, extension)

    # -- temporários --------------------------------------------------------
    def create_temp_path(self) -> Path:
        fd, name = tempfile.mkstemp(prefix="upload-", suffix=".part", dir=self.staging)
        os.close(fd)
        return Path(name)

    def remove_temp(self, path: Path) -> None:
        with suppress(OSError):
            path.unlink(missing_ok=True)

    # -- operações ----------------------------------------------------------
    def save_path(self, source_path: Path, key: str) -> None:
        destination = self._resolve(key)
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o750)
        if destination.exists():
            # Nunca sobrescreve um arquivo existente.
            raise StorageError("Já existe um arquivo com esta chave.")
        try:
            os.replace(source_path, destination)
        except OSError:
            # Sistemas de arquivos diferentes (fallback): copia e remove.
            temp_destination = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")
            try:
                shutil.copyfile(source_path, temp_destination)
                os.replace(temp_destination, destination)
                source_path.unlink(missing_ok=True)
            finally:
                temp_destination.unlink(missing_ok=True)

    def save(self, source: BinaryIO, key: str) -> int:
        destination = self._resolve(key)
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o750)
        if destination.exists():
            raise StorageError("Já existe um arquivo com esta chave.")
        temp_destination = self.staging / f"save-{uuid.uuid4().hex}.part"
        size = 0
        try:
            with temp_destination.open("wb") as output:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)
                    size += len(chunk)
            os.replace(temp_destination, destination)
        finally:
            temp_destination.unlink(missing_ok=True)
        return size

    def open(self, key: str) -> BinaryIO:
        path = self._resolve(key)
        try:
            return path.open("rb")
        except FileNotFoundError as exc:
            raise StorageError("Arquivo não encontrado no armazenamento.") from exc

    def delete(self, key: str) -> None:
        path = self._resolve(key)
        path.unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()


@lru_cache
def get_storage() -> StorageBackend:
    """Retorna o backend configurado (singleton por processo)."""
    settings = get_settings()
    return LocalStorage(settings.attachments_dir)


def clear_storage_cache() -> None:
    """Limpa o cache do backend (testes)."""
    get_storage.cache_clear()


__all__ = [
    "LocalStorage",
    "StorageBackend",
    "StorageError",
    "clear_storage_cache",
    "generate_storage_key",
    "get_storage",
]
