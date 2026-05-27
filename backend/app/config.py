"""Configuracion centralizada de DelMat usando pydantic-settings.

Lee variables de entorno y aplica defaults seguros. Falla rapido en produccion
si faltan secretos criticos (JWT, base de datos, Orthanc).
"""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


INSECURE_DEFAULT_SECRETS = {"change-me-in-production", "change-me", "secret", ""}


class Settings(BaseSettings):
    """Configuracion runtime cargada desde variables de entorno."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore")

    # Entorno
    delmat_env: str = Field(default="development", description="development | staging | production")

    # Base de datos
    database_url: str = Field(default="sqlite:///./delmat_runtime.db")

    # Cache / colas
    redis_url: str = Field(default="redis://localhost:6379/0")

    # Almacenamiento
    file_storage_path: str = Field(default="./backend/storage")

    # JWT / Seguridad
    jwt_secret: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    jwt_expire_minutes: int = Field(
        default=60 * 8,
        description="DEPRECATED: legacy single-token TTL. Nuevo codigo usa access_token_minutes + refresh_token_days.",
    )
    bcrypt_rounds: int = Field(default=12)

    # Tokens partidos (access corto + refresh largo en cookie httpOnly).
    # Cuando la app activa el flujo de refresh, los endpoints emiten access
    # tokens con `access_token_minutes` y guardan el refresh en cookie con
    # `refresh_token_days` de validez. Hasta que se complete el corte, el
    # endpoint /api/auth/login legacy puede seguir usando jwt_expire_minutes.
    access_token_minutes: int = Field(default=15, description="TTL del access token cuando hay refresh token activo")
    refresh_token_days: int = Field(default=7, description="TTL del refresh token guardado en cookie httpOnly")
    cookie_secure: bool = Field(default=True, description="Set-Cookie Secure para cookies de refresh (false en dev local http)")
    cookie_samesite: str = Field(default="lax", description="SameSite del cookie de refresh: lax | strict | none")

    # CORS - lista separada por coma
    allowed_origins_raw: str = Field(default="http://localhost:5173,http://127.0.0.1:5173", alias="DELMAT_ALLOWED_ORIGINS")

    # Rate limiting + lockout suave para login.
    # `login_rate_limit_per_minute` corta IPs que martillan en 60s (slowapi).
    # `lockout_*` cuenta fallos bad_password por email y aplica cooldown sin
    # bloquear la cuenta permanentemente (evita DOS de cuenta).
    login_rate_limit_per_minute: int = Field(default=10, description="Maximo intentos de login por IP por minuto")
    lockout_consecutive_failures: int = Field(default=10, description="Fallos bad_password por email antes de cooldown")
    lockout_window_minutes: int = Field(default=60, description="Ventana de observacion para contar fallos")
    lockout_cooldown_minutes: int = Field(default=15, description="Tiempo de pausa tras superar el umbral")

    # PACS - Orthanc
    orthanc_url: str = Field(default="")
    orthanc_username: str = Field(default="")
    orthanc_password: str = Field(default="")
    orthanc_viewer_path: str = Field(default="/app/explorer.html#study?uuid=")

    # AI Gateway
    ai_gateway_url: str = Field(default="")
    ai_gateway_token: str = Field(default="", description="Bearer compartido para llamar al AI gateway")
    medgemma_endpoint: str = Field(default="")
    medgemma_model_version: str = Field(default="demo-adapter")

    # Keycloak / SSO
    keycloak_issuer: str = Field(default="")

    # Monitoreo
    sentry_dsn: str = Field(default="")

    # ----------------------------------------------------------------------
    # Validators
    # ----------------------------------------------------------------------

    @field_validator("delmat_env")
    @classmethod
    def normalize_env(cls, value: str) -> str:
        return (value or "development").strip().lower()

    @field_validator("jwt_algorithm")
    @classmethod
    def allowed_algorithm(cls, value: str) -> str:
        allowed = {"HS256", "HS384", "HS512", "RS256"}
        normalized = (value or "HS256").upper()
        if normalized not in allowed:
            raise ValueError(f"jwt_algorithm '{value}' no soportado. Use uno de {sorted(allowed)}")
        return normalized

    @field_validator("cookie_samesite")
    @classmethod
    def allowed_samesite(cls, value: str) -> str:
        allowed = {"lax", "strict", "none"}
        normalized = (value or "lax").strip().lower()
        if normalized not in allowed:
            raise ValueError(f"cookie_samesite '{value}' no soportado. Use uno de {sorted(allowed)}")
        return normalized

    @field_validator("access_token_minutes")
    @classmethod
    def positive_access_ttl(cls, value: int) -> int:
        if value < 1:
            raise ValueError("access_token_minutes debe ser >= 1")
        return value

    @field_validator("refresh_token_days")
    @classmethod
    def positive_refresh_ttl(cls, value: int) -> int:
        if value < 1:
            raise ValueError("refresh_token_days debe ser >= 1")
        return value

    # ----------------------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------------------

    @property
    def is_production(self) -> bool:
        return self.delmat_env in {"production", "prod"}

    @property
    def is_test(self) -> bool:
        return self.delmat_env in {"test", "testing"}

    @property
    def allowed_origins(self) -> List[str]:
        return [origin.strip() for origin in self.allowed_origins_raw.split(",") if origin.strip()]

    @property
    def effective_jwt_secret(self) -> str:
        """Devuelve el JWT secret asegurando que sea seguro."""
        secret = (self.jwt_secret or "").strip()
        if self.is_production and secret.lower() in INSECURE_DEFAULT_SECRETS:
            raise RuntimeError(
                "JWT_SECRET no esta configurado o usa un valor inseguro en produccion. "
                "Defina una cadena aleatoria de >= 32 caracteres."
            )
        if not secret:
            # Solo en dev/test, generar un secreto efimero (no persistente)
            secret = secrets.token_urlsafe(48)
        if len(secret) < 16 and self.is_production:
            raise RuntimeError("JWT_SECRET debe tener al menos 16 caracteres en produccion.")
        return secret

    def require_production_secrets(self) -> list[str]:
        """Devuelve lista de claves criticas faltantes en produccion."""
        missing: list[str] = []
        if not self.is_production:
            return missing
        if not self.database_url or self.database_url.startswith("sqlite"):
            missing.append("DATABASE_URL (debe apuntar a PostgreSQL en produccion)")
        if not self.jwt_secret or self.jwt_secret.lower() in INSECURE_DEFAULT_SECRETS:
            missing.append("JWT_SECRET")
        if not self.file_storage_path:
            missing.append("FILE_STORAGE_PATH")
        if not self.orthanc_url:
            missing.append("ORTHANC_URL")
        if not self.orthanc_username:
            missing.append("ORTHANC_USERNAME")
        if not self.orthanc_password:
            missing.append("ORTHANC_PASSWORD")
        return missing


@lru_cache
def get_settings() -> Settings:
    """Devuelve singleton de Settings (cacheado)."""
    return Settings()


def reset_settings_cache() -> None:
    """Invalida la cache (util en tests)."""
    get_settings.cache_clear()
