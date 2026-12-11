"""Configurações centralizadas da aplicação (pydantic-settings)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Raiz do repositório (backend/app/core/config.py -> 3 níveis acima).
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Configurações lidas de variáveis de ambiente (e de `.env` na raiz do projeto)."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Aplicação ---
    app_name: str = "Kanzen — Gestão de Atendimentos"
    app_version: str = "0.1.0"
    environment: Literal["development", "production", "test"] = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    # Documentação interativa (Swagger/ReDoc/OpenAPI). Em produção pode ser desligada.
    docs_enabled: bool = True

    # --- Banco de dados ---
    # Forma preferencial (fora do Docker): URL completa.
    database_url: str = Field(
        default="",
        description="URL de conexão com o PostgreSQL.",
    )
    # Forma usada pelo Docker Compose: componentes separados, para que a senha
    # com caracteres especiais (@, :, /, #, %) seja codificada corretamente em
    # vez de quebrar o parser da URL.
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "kanzen"
    postgres_password: str = "kanzen"
    postgres_db: str = "kanzen"

    # --- JWT / Autenticação ---
    secret_key: str = Field(
        min_length=32,
        description="Chave de assinatura dos tokens JWT (mínimo 32 caracteres).",
    )
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=14, ge=1, le=365)
    refresh_cookie_name: str = "kanzen_refresh"
    # Caminho do cookie restrito às rotas de autenticação.
    refresh_cookie_path: str = "/api/v1/auth"
    # Em produção o cookie é `Secure` por padrão (HTTPS obrigatório).
    # `SECURE_COOKIES=false` permite testar a imagem de produção em HTTP local.
    secure_cookies: bool | None = None

    # --- Limite de tentativas de login (proteção contra força bruta) ---
    # Tentativas malsucedidas por combinação IP + e-mail dentro da janela.
    login_rate_limit_attempts: int = Field(default=10, ge=1, le=1000)
    # Tentativas malsucedidas por IP dentro da janela (proteção distribuída por conta).
    login_rate_limit_ip_attempts: int = Field(default=60, ge=1, le=10000)
    login_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)

    # --- CORS ---
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # --- Limites de requisição ---
    # Proteção de borda contra corpos excessivos (uploads multipart).
    # Deve ser >= ATTACHMENTS_MAX_SIZE_BYTES * ATTACHMENTS_MAX_FILES_PER_REQUEST
    # quando o uso real exigir lotes grandes; o proxy reverso deve aplicar o mesmo limite.
    max_request_body_bytes: int = Field(default=120 * 1024 * 1024, ge=1024)

    # --- Anexos / armazenamento de arquivos (Fase 4) ---
    attachments_dir: str = str(ROOT_DIR / "data" / "attachments")
    # Limite por arquivo (25 MiB por padrão). Configurável por ambiente.
    attachments_max_size_bytes: int = 25 * 1024 * 1024
    attachments_max_files_per_request: int = 20
    # Retenção do arquivo físico após a exclusão lógica (dias).
    attachments_retention_days: int = 30
    # Extensões adicionais autorizadas (separadas por vírgula), além da
    # configuração central em `app.core.attachments`.
    attachments_extra_extensions: str = ""

    # --- WebSocket de notificações (Fase 4) ---
    # Tempo máximo para o cliente enviar a mensagem de autenticação inicial.
    ws_auth_timeout_seconds: float = 10.0
    # Intervalo máximo sem mensagens (heartbeat) antes de encerrar a conexão.
    ws_heartbeat_timeout_seconds: float = 75.0

    @model_validator(mode="after")
    def _build_database_url_from_components(self) -> "Settings":
        """Monta a URL do banco codificando credenciais com segurança.

        O Docker Compose não tem uma função de URL-encode para interpolar a
        senha; por isso ele envia `POSTGRES_*` separadamente e a URL é montada
        aqui com `URL.create` (que percent-encoda `@`, `:`, `/`, `#`, `%` etc.).
        """
        if not self.database_url:
            from sqlalchemy.engine import URL

            self.database_url = URL.create(
                "postgresql+psycopg",
                username=self.postgres_user,
                password=self.postgres_password,
                host=self.postgres_host,
                port=self.postgres_port,
                database=self.postgres_db,
            ).render_as_string(hide_password=False)
        return self

    @model_validator(mode="after")
    def _validate_production_settings(self) -> "Settings":
        """Impede configurações claramente inseguras em produção."""
        if self.environment != "production":
            return self
        if self.secret_key.startswith("cole-aqui") or len(set(self.secret_key)) < 8:
            raise ValueError(
                "SECRET_KEY de produção inválida. Gere uma chave forte com 'openssl rand -hex 32'."
            )
        if "*" in self.cors_origins_list:
            raise ValueError("CORS_ORIGINS não pode conter '*' em produção.")
        return self

    @property
    def attachments_extra_extensions_list(self) -> list[str]:
        return [
            item.strip().lower().lstrip(".")
            for item in self.attachments_extra_extensions.split(",")
            if item.strip()
        ]

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def refresh_cookie_secure(self) -> bool:
        """`Secure` em produção (exige HTTPS), salvo override explícito."""
        if self.secure_cookies is not None:
            return self.secure_cookies
        return self.is_production


@lru_cache
def get_settings() -> Settings:
    """Retorna as configurações carregadas (singleton por processo)."""
    return Settings()


def clear_settings_cache() -> None:
    """Limpa o cache de configurações (utilizado em testes)."""
    get_settings.cache_clear()
