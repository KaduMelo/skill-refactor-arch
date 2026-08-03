"""Configuração da aplicação, lida do ambiente.

`python-dotenv` já estava em `requirements.txt` mas nunca era importado — a
intenção de externalizar a configuração existia e não tinha sido implementada.
Agora ela é real: nenhum segredo literal mora no código.
"""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()

_DEV_SECRET = "dev-only-insecure-secret"


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in os.getenv(name, default).split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", _DEV_SECRET))
    database_uri: str = field(
        default_factory=lambda: os.getenv("DATABASE_URI", "sqlite:///tasks.db")
    )
    host: str = field(default_factory=lambda: os.getenv("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "5000")))
    debug: bool = field(default_factory=lambda: _env_bool("DEBUG", False))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    cors_origins: tuple[str, ...] = field(default_factory=lambda: _env_list("CORS_ORIGINS", "*"))
    auth_enabled: bool = field(default_factory=lambda: _env_bool("AUTH_ENABLED", False))
    default_page_size: int = field(default_factory=lambda: int(os.getenv("DEFAULT_PAGE_SIZE", "100")))
    max_page_size: int = field(default_factory=lambda: int(os.getenv("MAX_PAGE_SIZE", "200")))
    token_ttl_seconds: int = field(default_factory=lambda: int(os.getenv("TOKEN_TTL_SECONDS", "86400")))

    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))

    def __post_init__(self) -> None:
        if self.is_production:
            if self.secret_key == _DEV_SECRET:
                raise RuntimeError("SECRET_KEY precisa ser definida quando APP_ENV=production")
            if self.debug:
                raise RuntimeError("DEBUG não pode ficar ligado quando APP_ENV=production")

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user)


def load_settings() -> Settings:
    return Settings()
