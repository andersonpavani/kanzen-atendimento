"""CLI do backend.

Uso:
    python -m app.cli create-admin [--email EMAIL] [--name NAME] [--password PASSWORD]

Sem credenciais fixas: os dados podem vir de argumentos, de variáveis de ambiente
(`ADMIN_EMAIL`, `ADMIN_NAME`, `ADMIN_PASSWORD`) ou de entrada interativa segura
(senha sem eco via `getpass`). A senha nunca é impressa em logs ou na saída.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, func, or_, select, text

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole

MIN_PASSWORD_LENGTH = 4


def validate_password_strength(password: str) -> str | None:
    """Valida a senha — única exigência: tamanho mínimo. Retorna erro ou None."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"A senha deve ter pelo menos {MIN_PASSWORD_LENGTH} caracteres."
    return None


def _prompt_missing(
    name: str | None, email: str | None, password: str | None
) -> tuple[str, str, str]:
    """Preenche o que não foi informado via argumentos/variáveis de ambiente."""
    if not name:
        name = input("Nome do administrador: ").strip()
    if not email:
        email = input("E-mail do administrador: ").strip().lower()
    if not password:
        password = os.environ.get("ADMIN_PASSWORD") or ""
        if not password:
            password = getpass.getpass("Senha do administrador: ")
            confirmation = getpass.getpass("Confirmação da senha: ")
            if password != confirmation:
                print("ERRO: as senhas não coincidem.", file=sys.stderr)
                raise SystemExit(1)
    return name, email, password


def _validate_email(email: str) -> str:
    """Valida e normaliza o e-mail (mesma regra aplicada pela API)."""
    from email_validator import EmailNotValidError, validate_email

    try:
        result = validate_email(email.strip(), check_deliverability=False)
    except EmailNotValidError as exc:
        raise ValueError(f"E-mail inválido: {exc}") from exc
    return result.normalized


def cmd_create_admin(args: argparse.Namespace) -> int:
    name = args.name or os.environ.get("ADMIN_NAME") or None
    email = args.email or os.environ.get("ADMIN_EMAIL") or None
    if email:
        email = email.strip().lower()
    password = args.password or os.environ.get("ADMIN_PASSWORD") or None

    name, email, password = _prompt_missing(name, email, password)

    if not name or not email:
        print("ERRO: nome e e-mail são obrigatórios.", file=sys.stderr)
        return 1

    try:
        email = _validate_email(email)
    except ValueError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1

    error = validate_password_strength(password)
    if error:
        print(f"ERRO: {error}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        duplicated_email = db.scalar(select(User).where(User.email == email))
        if duplicated_email is not None:
            print("ERRO: e-mail já cadastrado.", file=sys.stderr)
            return 1

        admin = User(
            name=name.strip(),
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

    # Nunca imprimir a senha.
    print(f"Administrador criado com sucesso: {admin.email} (id={admin.id})")
    return 0


def cmd_purge_attachments(args: argparse.Namespace) -> int:
    """Remove arquivos físicos de anexos excluídos após o período de retenção."""
    from app.services.attachment_service import purge_attachment_files

    with SessionLocal() as db:
        removed = purge_attachment_files(
            db, retention_days=args.older_than_days, dry_run=args.dry_run
        )
    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}Arquivos físicos {'selecionados' if args.dry_run else 'removidos'}: {removed}")
    return 0


def cmd_purge_refresh_tokens(args: argparse.Namespace) -> int:
    """Remove refresh tokens revogados ou expirados há mais de N dias."""
    threshold = datetime.now(UTC) - timedelta(days=args.older_than_days)
    condition = or_(
        and_(
            RefreshToken.revoked_at.is_not(None),
            RefreshToken.revoked_at < threshold,
        ),
        RefreshToken.expires_at < threshold,
    )
    with SessionLocal() as db:
        if args.dry_run:
            removed = int(
                db.scalar(select(func.count()).select_from(RefreshToken).where(condition)) or 0
            )
        else:
            result = db.execute(delete(RefreshToken).where(condition))
            db.commit()
            removed = int(result.rowcount or 0)
    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}Refresh tokens {'selecionados' if args.dry_run else 'removidos'}: {removed}")
    return 0


INTEGRITY_CHECKS: tuple[tuple[str, str], ...] = (
    (
        "Atendimentos em desenvolvimento sem responsável",
        "SELECT count(*) FROM tickets WHERE status = 'IN_PROGRESS' AND assignee_id IS NULL",
    ),
    (
        "Atendimentos concluídos sem data/usuário de conclusão",
        "SELECT count(*) FROM tickets WHERE status = 'COMPLETED' "
        "AND (completed_at IS NULL OR completed_by_id IS NULL)",
    ),
    (
        "Atendimentos cancelados sem data/usuário/justificativa",
        "SELECT count(*) FROM tickets WHERE status = 'CANCELLED' "
        "AND (cancelled_at IS NULL OR cancelled_by_id IS NULL "
        "OR cancellation_reason IS NULL OR length(btrim(cancellation_reason)) = 0)",
    ),
    (
        "Atendimentos em Sprint sem Sprint ou posição",
        "SELECT count(*) FROM tickets WHERE location = 'SPRINT' "
        "AND (sprint_id IS NULL OR board_position IS NULL)",
    ),
    (
        "Atendimentos no backlog com Sprint ou posição",
        "SELECT count(*) FROM tickets WHERE location = 'BACKLOG' "
        "AND (sprint_id IS NOT NULL OR board_position IS NOT NULL)",
    ),
    (
        "Atendimentos com Sprint inexistente",
        "SELECT count(*) FROM tickets t LEFT JOIN sprints s ON s.id = t.sprint_id "
        "WHERE t.sprint_id IS NOT NULL AND s.id IS NULL",
    ),
    (
        "Anexos com atendimento inexistente",
        "SELECT count(*) FROM ticket_attachments a "
        "LEFT JOIN tickets t ON t.id = a.ticket_id WHERE t.id IS NULL",
    ),
    (
        "Comentários com atendimento inexistente",
        "SELECT count(*) FROM ticket_comments c "
        "LEFT JOIN tickets t ON t.id = c.ticket_id WHERE t.id IS NULL",
    ),
    (
        "Eventos de auditoria com atendimento inexistente",
        "SELECT count(*) FROM ticket_events e "
        "LEFT JOIN tickets t ON t.id = e.ticket_id WHERE t.id IS NULL",
    ),
    (
        "Notificações com usuário inexistente",
        "SELECT count(*) FROM notifications n "
        "LEFT JOIN users u ON u.id = n.user_id WHERE u.id IS NULL",
    ),
)


def cmd_check_integrity(args: argparse.Namespace) -> int:
    """Executa verificações de integridade referencial e de regras de negócio."""
    failures: list[str] = []
    with SessionLocal() as db:
        for label, query in INTEGRITY_CHECKS:
            count = int(db.scalar(text(query)) or 0)
            if count:
                failures.append(f"{label}: {count}")

        if not args.skip_attachments:
            from app.services.storage_service import StorageError, get_storage

            storage = get_storage()
            rows = db.execute(
                text(
                    "SELECT id, storage_key FROM ticket_attachments "
                    "WHERE deleted_at IS NULL AND file_removed_at IS NULL"
                )
            ).all()

            def _exists(key: str) -> bool:
                try:
                    return storage.exists(key)
                except StorageError:
                    return False

            missing = [key for _, key in rows if not _exists(key)]
            if missing:
                failures.append(f"Arquivos de anexo ausentes no volume: {len(missing)}")
                print(
                    "Dica: fora do Docker o comando lê ATTACHMENTS_DIR local. "
                    "Para verificar o volume real, execute dentro do container do backend.",
                    file=sys.stderr,
                )
                for key in missing[:10]:
                    print(f"  - chave ausente: {key}", file=sys.stderr)

    if failures:
        print("INTEGRIDADE: falhas encontradas", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print("INTEGRIDADE: ok")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="CLI do backend Kanzen")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_admin = subparsers.add_parser(
        "create-admin",
        help="Cria um administrador (pode ser executado várias vezes).",
    )
    create_admin.add_argument("--email", help="E-mail do administrador")
    create_admin.add_argument("--name", help="Nome do administrador")
    create_admin.add_argument(
        "--password",
        help="Senha do administrador (prefira variável de ambiente ou entrada interativa)",
    )
    create_admin.set_defaults(func=cmd_create_admin)

    purge = subparsers.add_parser(
        "purge-attachments",
        help="Remove arquivos físicos de anexos excluídos após o período de retenção.",
    )
    purge.add_argument(
        "--older-than-days",
        type=int,
        default=None,
        help="Retenção em dias (padrão: ATTACHMENTS_RETENTION_DAYS).",
    )
    purge.add_argument(
        "--dry-run",
        action="store_true",
        help="Somente lista quantos arquivos seriam removidos.",
    )
    purge.set_defaults(func=cmd_purge_attachments)

    purge_tokens = subparsers.add_parser(
        "purge-refresh-tokens",
        help="Remove refresh tokens revogados/expirados há mais de N dias.",
    )
    purge_tokens.add_argument(
        "--older-than-days",
        type=int,
        default=7,
        help="Idade mínima para remoção (padrão: 7 dias).",
    )
    purge_tokens.add_argument(
        "--dry-run",
        action="store_true",
        help="Somente conta quantos tokens seriam removidos.",
    )
    purge_tokens.set_defaults(func=cmd_purge_refresh_tokens)

    integrity = subparsers.add_parser(
        "check-integrity",
        help="Verifica integridade referencial, regras de ciclo de vida e arquivos de anexos.",
    )
    integrity.add_argument(
        "--skip-attachments",
        action="store_true",
        help="Não verifica a existência dos arquivos físicos no volume.",
    )
    integrity.set_defaults(func=cmd_check_integrity)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except AppError as exc:
        print(f"ERRO: {exc.message}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:  # pragma: no cover
        print("\nOperação cancelada.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
