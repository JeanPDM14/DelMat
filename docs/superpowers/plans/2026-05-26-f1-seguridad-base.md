# F1 Seguridad Base — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cerrar el agujero de seguridad del backend Clinica DelMat exigiendo JWT en todos los endpoints, RBAC por permiso, aislamiento multi-org desde token, refresh tokens en cookie httpOnly, rate-limit + lockout suave en login, CORS estricto, secretos fuera del repo y validacion de payloads.

**Architecture:** Enfoque A (routers por dominio) — `main.py` se reduce a bootstrap, los handlers viven en `app/routers/{auth,system,patients,clinical,imaging,billing,admin,crm,hospitalization,terminology,reports}.py`. Cada router de dominio declara `dependencies=[Depends(get_current_user)]`; endpoints sensibles agregan `Depends(require_permission(...))`. `app/config.py` con pydantic-settings centraliza env vars y aplica fail-fast. `app/security/` paquete con passwords, tokens (access + refresh), deps, rate_limit, rbac.

**Tech Stack:** FastAPI 0.109, SQLAlchemy 2.0, Pydantic v2, pydantic-settings, python-jose (JWT), passlib[bcrypt], slowapi (rate-limit), Alembic (migracion), pytest. Frontend React + TypeScript con cambios minimos en `apiClient.ts` y un nuevo `AuthContext` en `App.tsx`.

**Spec base:** [docs/superpowers/specs/2026-05-26-f1-seguridad-base-design.md](../specs/2026-05-26-f1-seguridad-base-design.md)

---

## Mapa de archivos

### Archivos nuevos

- `backend/app/config.py` — Settings pydantic con env vars + validators
- `backend/app/security/__init__.py` — exports del paquete
- `backend/app/security/passwords.py` — hash/verify (movido desde `security.py`)
- `backend/app/security/tokens.py` — access + refresh JWT
- `backend/app/security/rbac.py` — load_effective_permissions con cache por request
- `backend/app/security/deps.py` — get_current_user, require_permission, require_super_admin, org_scope
- `backend/app/security/rate_limit.py` — slowapi limiter, key_func, helpers
- `backend/app/routers/__init__.py`
- `backend/app/routers/auth.py` — /api/auth/login, /refresh, /logout, /me
- `backend/app/routers/system.py` — /, /health, /api/system/diagnostics, /api/integrations/readiness
- `backend/app/routers/patients.py`
- `backend/app/routers/clinical.py`
- `backend/app/routers/imaging.py`
- `backend/app/routers/billing.py`
- `backend/app/routers/admin.py`
- `backend/app/routers/crm.py`
- `backend/app/routers/hospitalization.py`
- `backend/app/routers/terminology.py`
- `backend/app/routers/reports.py`
- `backend/alembic/versions/20260526_0006_security_hardening.py`
- `scripts/gen-secrets.py`
- `backend/tests/conftest.py`
- `backend/tests/test_auth_login.py`
- `backend/tests/test_auth_refresh_logout.py`
- `backend/tests/test_rbac.py`
- `backend/tests/test_multi_org.py`
- `backend/tests/test_cors.py`
- `backend/tests/test_validation.py`
- `backend/tests/test_patients_secured.py`
- `backend/tests/test_clinical_secured.py`
- `backend/tests/test_imaging_secured.py`
- `backend/tests/test_billing_secured.py`
- `backend/tests/test_admin_secured.py`
- `backend/tests/test_terminology_secured.py`
- `backend/tests/test_reports_secured.py`
- `backend/tests/test_system_endpoints.py`
- `docs/SECURITY.md`

### Archivos modificados

- `backend/app/main.py` — solo bootstrap, deja de declarar rutas
- `backend/app/models.py` — agregar `RefreshToken`, `AuthAttempt`
- `backend/app/schemas.py` — agregar `AppointmentUpdate`, `MeResponse`, `LoginResponseV2`, `RefreshResponse`, `LogoutResponse`, `RoleCodes`
- `backend/app/database.py` — sacar default inseguro
- `backend/app/seed.py` — seed idempotente de permisos + roles base
- `backend/app/crud.py` — `update_record` con lista negra; `list_records` con org_id
- `backend/app/security.py` — eliminado (movido a `security/`)
- `backend/requirements.txt` — agregar `pydantic-settings`, `slowapi`
- `backend/tests/test_api.py` — reescrito o eliminado tras migrar tests
- `frontend/src/apiClient.ts` — credentials include, refresh flow, sin multi-URL fallback
- `frontend/src/App.tsx` — AuthContext minimo, login flow, listener logout, filtrar menu por permisos
- `docker-compose.yml` — passwords obligatorios via `${VAR:?...}`
- `.env.example` — placeholders sin defaults inseguros
- `.gitignore` — confirmar (`*.pyc`, `__pycache__`, `.env` ya estan)
- `README.md` — seccion de seguridad y `docs/SECURITY.md`

---

# Phase 0 — Hygiene & Foundation

## Task 1: Limpiar artefactos y dependencias

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `.gitignore`
- Verify: ningun `.env` ni `*.pyc` rastreado por git

- [ ] **Step 1: Verificar que ningun secreto/artefacto este rastreado**

```bash
git ls-files | grep -E "\.(env|pyc)$|__pycache__" || echo "OK: ningun secreto/artefacto rastreado"
```

Expected: `OK: ningun secreto/artefacto rastreado` (el `.gitignore` actual ya cubre esto).

- [ ] **Step 2: Agregar dependencias al requirements.txt**

Modificar `backend/requirements.txt` agregando dos lineas al final:

```
slowapi==0.1.9
pydantic-settings==2.1.0
```

Estado esperado del archivo:

```
fastapi==0.109.2
uvicorn==0.27.0.post1
sqlalchemy==2.0.25
psycopg2-binary==2.9.9
pydantic==2.6.1
pydantic-settings==2.1.0
email-validator==2.1.0.post1
alembic==1.13.1
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
bcrypt<4.1
python-multipart==0.0.9
pytest==8.0.2
httpx==0.26.0
slowapi==0.1.9
```

(`pydantic-settings` ya esta — no duplicar; si ya esta solo agregar `slowapi`.)

- [ ] **Step 3: Instalar las dependencias localmente**

```bash
cd backend
pip install -r requirements.txt
```

Expected: `Successfully installed slowapi-0.1.9 ...` (si pydantic-settings ya estaba, solo slowapi instala).

- [ ] **Step 4: Commit**

```bash
git add backend/requirements.txt
git commit -m "chore(deps): add slowapi for login rate limiting"
```

---

## Task 2: `config.py` con pydantic-settings y validacion fail-fast

**Files:**
- Create: `backend/app/config.py`
- Test: `backend/tests/test_config.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_config.py`:

```python
import os
import pytest
from pydantic import ValidationError


def test_settings_requires_secure_jwt_secret(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./test.db")
    monkeypatch.setenv("JWT_SECRET", "change-me-in-production")

    from importlib import reload
    from app import config as config_module

    with pytest.raises(ValidationError, match="JWT_SECRET"):
        reload(config_module)


def test_settings_jwt_secret_min_length(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./test.db")
    monkeypatch.setenv("JWT_SECRET", "short")

    from importlib import reload
    from app import config as config_module

    with pytest.raises(ValidationError, match="32 caracteres"):
        reload(config_module)


def test_settings_load_with_valid_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./test.db")
    monkeypatch.setenv("JWT_SECRET", "a" * 32)
    monkeypatch.setenv("ALLOWED_ORIGINS", '["http://localhost:5173","https://app.example.com"]')

    from importlib import reload
    from app import config as config_module

    reload(config_module)
    assert config_module.settings.database_url == "sqlite:///./test.db"
    assert "http://localhost:5173" in config_module.settings.allowed_origins
    assert config_module.settings.access_token_minutes == 15
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend
pytest tests/test_config.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.config'`

- [ ] **Step 3: Implementar `config.py`**

Crear `backend/app/config.py`:

```python
from pydantic import Field, field_validator, ValidationInfo
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    delmat_env: str = "development"

    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    file_storage_path: str = "./backend/storage"

    jwt_secret: str
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = True
    cookie_samesite: str = "lax"

    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    rate_limit_login_ip: str = "5/minute"
    lockout_consecutive_failures: int = 10
    lockout_window_minutes: int = 60
    lockout_cooldown_minutes: int = 15

    orthanc_url: str | None = None
    orthanc_username: str | None = None
    orthanc_password: str | None = None
    orthanc_viewer_path: str | None = None
    medgemma_endpoint: str | None = None
    ai_gateway_mode: str = "mock_safe"
    medgemma_model_version: str = "demo-adapter"
    keycloak_issuer: str | None = None
    keycloak_client_id: str | None = None
    sentry_dsn: str | None = None

    google_calendar_client_id: str | None = None
    google_calendar_client_secret: str | None = None
    google_calendar_redirect_uri: str | None = None

    @field_validator("jwt_secret")
    @classmethod
    def secret_is_strong(cls, value: str) -> str:
        if not value or value.strip() in {"", "change-me-in-production"}:
            raise ValueError("JWT_SECRET es obligatorio y no puede ser el valor de ejemplo.")
        if len(value) < 32:
            raise ValueError("JWT_SECRET debe tener al menos 32 caracteres.")
        return value

    @field_validator("allowed_origins")
    @classmethod
    def no_wildcard_in_prod(cls, value: list[str], info: ValidationInfo) -> list[str]:
        env = (info.data.get("delmat_env") or "development").lower()
        if env in {"production", "prod"} and "*" in value:
            raise ValueError("allowed_origins='*' no permitido en produccion.")
        return value


settings = Settings()
```

- [ ] **Step 4: Run tests**

```bash
cd backend
pytest tests/test_config.py -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/app/config.py backend/tests/test_config.py
git commit -m "feat(config): pydantic-settings with fail-fast validators"
```

---

## Task 3: Sacar default inseguro de `database.py` y consumir `settings`

**Files:**
- Modify: `backend/app/database.py`

- [ ] **Step 1: Reemplazar contenido de `backend/app/database.py`**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings

SQLALCHEMY_DATABASE_URL = settings.database_url

engine_kwargs: dict = {}
if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(SQLALCHEMY_DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 2: Run existing tests to ensure DB still works**

```bash
cd backend
# Necesita un JWT_SECRET valido y DATABASE_URL para que se cargue Settings.
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_api.py::test_health_check -v
```

Expected: `1 passed`.

- [ ] **Step 3: Commit**

```bash
git add backend/app/database.py
git commit -m "refactor(db): consume settings.database_url, drop insecure default"
```

---

# Phase 1 — Auth core (sin enforcement aun)

## Task 4: Migrar passwords a `security/passwords.py`

**Files:**
- Create: `backend/app/security/__init__.py`
- Create: `backend/app/security/passwords.py`
- Delete: `backend/app/security.py` (al final del task)
- Test: `backend/tests/test_security_passwords.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_security_passwords.py`:

```python
from app.security.passwords import hash_password, verify_password


def test_hash_and_verify_password():
    hashed = hash_password("MyPass123!")
    assert hashed != "MyPass123!"
    assert verify_password("MyPass123!", hashed) is True
    assert verify_password("WrongPass", hashed) is False
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_security.db" pytest tests/test_security_passwords.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.security.passwords'`

- [ ] **Step 3: Crear el paquete `security/`**

Crear `backend/app/security/__init__.py` (vacio).

Crear `backend/app/security/passwords.py`:

```python
from passlib.context import CryptContext


_password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return _password_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return _password_context.verify(password, hashed_password)
```

- [ ] **Step 4: Run test**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_security.db" pytest tests/test_security_passwords.py -v
```

Expected: `1 passed`.

- [ ] **Step 5: Commit (todavia no borramos `security.py` viejo)**

```bash
git add backend/app/security/__init__.py backend/app/security/passwords.py backend/tests/test_security_passwords.py
git commit -m "feat(security): extract password hashing into security/ package"
```

---

## Task 5: `security/tokens.py` — access token

**Files:**
- Create: `backend/app/security/tokens.py`
- Test: `backend/tests/test_security_tokens.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_security_tokens.py`:

```python
import time
import pytest
from fastapi import HTTPException

from app.security.tokens import create_access_token, decode_access_token


def make_fake_user(user_id=1, organization_id=1, email="doc@delmat.local"):
    class FakeUser:
        pass
    user = FakeUser()
    user.id = user_id
    user.email = email
    user.organization_id = organization_id
    user.role_title = "medico"
    return user


def test_access_token_roundtrip():
    user = make_fake_user()
    permissions = {"patients:read", "patients:write"}
    token, expires_at = create_access_token(user, permissions, role_codes={"medico"})
    payload = decode_access_token(token)
    assert payload["sub"] == "1"
    assert payload["organization_id"] == 1
    assert set(payload["role_codes"]) == {"medico"}
    assert "permission_codes_hash" in payload


def test_access_token_rejects_invalid_signature(monkeypatch):
    user = make_fake_user()
    token, _ = create_access_token(user, set(), role_codes=set())
    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    with pytest.raises(HTTPException) as exc:
        decode_access_token(tampered)
    assert exc.value.status_code == 401


def test_access_token_rejects_expired(monkeypatch):
    from app import config
    monkeypatch.setattr(config.settings, "access_token_minutes", 0)
    user = make_fake_user()
    token, _ = create_access_token(user, set(), role_codes=set())
    time.sleep(1)
    with pytest.raises(HTTPException) as exc:
        decode_access_token(token)
    assert exc.value.status_code == 401
```

- [ ] **Step 2: Run to verify it fails**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_tokens.db" pytest tests/test_security_tokens.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.security.tokens'`

- [ ] **Step 3: Implementar `tokens.py` (solo access por ahora)**

Crear `backend/app/security/tokens.py`:

```python
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from jose import JWTError, jwt

from ..config import settings


JWT_ALGORITHM = "HS256"


def _permission_codes_hash(permissions: set[str]) -> str:
    return hashlib.sha256("|".join(sorted(permissions)).encode("utf-8")).hexdigest()[:16]


def create_access_token(user, permissions: set[str], role_codes: set[str]) -> tuple[str, datetime]:
    issued_at = datetime.now(timezone.utc)
    expires_at = issued_at + timedelta(minutes=settings.access_token_minutes)
    payload: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "organization_id": user.organization_id,
        "role_codes": sorted(role_codes),
        "permission_codes_hash": _permission_codes_hash(permissions),
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)
    return token, expires_at


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalido o expirado",
                            headers={"WWW-Authenticate": "Bearer"})
    return payload
```

- [ ] **Step 4: Run tests**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_tokens.db" pytest tests/test_security_tokens.py -v
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/security/tokens.py backend/tests/test_security_tokens.py
git commit -m "feat(security): access JWT create/decode in security/tokens"
```

---

## Task 6: Migracion Alembic 0006 — `refresh_tokens` y `auth_attempts`

**Files:**
- Create: `backend/alembic/versions/20260526_0006_security_hardening.py`

- [ ] **Step 1: Crear el archivo de migracion**

Crear `backend/alembic/versions/20260526_0006_security_hardening.py`:

```python
"""security hardening: refresh_tokens and auth_attempts

Revision ID: 20260526_0006
Revises: 20260524_0005
Create Date: 2026-05-26
"""

import sqlalchemy as sa
from alembic import op


revision = "20260526_0006"
down_revision = "20260524_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), unique=True, nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])

    op.create_table(
        "auth_attempts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("success", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("reason", sa.String(64), nullable=False),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("ix_auth_attempts_email", "auth_attempts", ["email"])
    op.create_index("ix_auth_attempts_ip", "auth_attempts", ["ip_address"])
    op.create_index("ix_auth_attempts_created", "auth_attempts", ["created_at"])
    op.create_index("ix_auth_attempts_email_created", "auth_attempts", ["email", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_attempts_email_created", table_name="auth_attempts")
    op.drop_index("ix_auth_attempts_created", table_name="auth_attempts")
    op.drop_index("ix_auth_attempts_ip", table_name="auth_attempts")
    op.drop_index("ix_auth_attempts_email", table_name="auth_attempts")
    op.drop_table("auth_attempts")

    op.drop_index("ix_refresh_tokens_expires_at", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
```

- [ ] **Step 2: Verificar la cadena de revisiones**

```bash
cd backend
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_alembic.db" alembic heads
```

Expected: `20260526_0006 (head)`.

- [ ] **Step 3: Aplicar contra una BD nueva**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_alembic_apply.db" alembic upgrade head
```

Expected: `Running upgrade ... -> 20260526_0006, security hardening...`

```bash
rm test_alembic_apply.db
```

- [ ] **Step 4: Commit**

```bash
git add backend/alembic/versions/20260526_0006_security_hardening.py
git commit -m "feat(db): alembic 0006 — refresh_tokens and auth_attempts"
```

---

## Task 7: Modelos SQLAlchemy `RefreshToken` y `AuthAttempt`

**Files:**
- Modify: `backend/app/models.py`
- Test: `backend/tests/test_models_security.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_models_security.py`:

```python
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal, engine, Base
from app.models import AuthAttempt, RefreshToken, User
from app.seed import ensure_demo_data


def test_can_insert_refresh_token_and_auth_attempt():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
        user = db.query(User).filter(User.email == "doctor@delmat.local").first()
        assert user is not None

        rt = RefreshToken(
            user_id=user.id,
            token_hash="a" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            user_agent="pytest",
            ip_address="127.0.0.1",
        )
        db.add(rt)
        db.flush()
        assert rt.id is not None

        attempt = AuthAttempt(
            email=user.email,
            ip_address="127.0.0.1",
            success=True,
            reason="ok",
            user_agent="pytest",
        )
        db.add(attempt)
        db.flush()
        assert attempt.id is not None
    finally:
        db.rollback()
        db.close()
```

- [ ] **Step 2: Verificar que falla**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_models_security.db" pytest tests/test_models_security.py -v
```

Expected: `ImportError: cannot import name 'AuthAttempt'` o `cannot import name 'RefreshToken'`

- [ ] **Step 3: Agregar modelos al final de `backend/app/models.py`**

Justo antes de la ultima linea del archivo (o donde haga sentido), agregar:

```python
class RefreshToken(Base, TimestampMixin):
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False)
    issued_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    user_agent = Column(String(255), nullable=True)
    ip_address = Column(String(64), nullable=True)


class AuthAttempt(Base, TimestampMixin):
    __tablename__ = "auth_attempts"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False, index=True)
    ip_address = Column(String(64), nullable=True, index=True)
    success = Column(Boolean, nullable=False, default=False)
    reason = Column(String(64), nullable=False)
    user_agent = Column(String(255), nullable=True)
```

(Nota: `TimestampMixin` agrega `created_at`/`updated_at`/`deleted_at`. `auth_attempts.created_at` ya viene de ahi y reemplaza la columna explicita de la migracion.)

Ajustar la migracion 0006 para que coincida exactamente con la columna `created_at` ya provista por `TimestampMixin` (la migracion ya escribe `created_at` con `server_default=CURRENT_TIMESTAMP` y `auth_attempts` no necesita updated_at/deleted_at — para simplicidad, **modificar la migracion** para incluir tambien `updated_at`/`deleted_at` consistentes con `TimestampMixin`, agregando a `op.create_table("auth_attempts", ...)` y `op.create_table("refresh_tokens", ...)`):

```python
sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
```

- [ ] **Step 4: Run tests**

```bash
rm -f test_models_security.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_models_security.db" pytest tests/test_models_security.py -v
```

Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/models.py backend/alembic/versions/20260526_0006_security_hardening.py backend/tests/test_models_security.py
git commit -m "feat(models): RefreshToken and AuthAttempt with TimestampMixin"
```

---

## Task 8: `security/tokens.py` — refresh tokens

**Files:**
- Modify: `backend/app/security/tokens.py`
- Test: `backend/tests/test_security_refresh.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_security_refresh.py`:

```python
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.database import Base, SessionLocal, engine
from app.models import RefreshToken, User
from app.security.tokens import issue_refresh_token, rotate_refresh_token, revoke_refresh_token
from app.seed import ensure_demo_data


class _FakeRequest:
    class _Client:
        host = "127.0.0.1"

    client = _Client()
    headers = {"user-agent": "pytest-agent"}


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    ensure_demo_data(session)
    yield session
    session.close()


def test_issue_and_rotate_refresh_token(db):
    user = db.query(User).filter(User.email == "doctor@delmat.local").first()
    plain1, rt1 = issue_refresh_token(db, user, _FakeRequest())
    assert plain1
    assert rt1.expires_at > datetime.now(timezone.utc)

    user2, plain2, rt2 = rotate_refresh_token(db, plain1, _FakeRequest())
    assert user2.id == user.id
    assert plain2 != plain1
    db.refresh(rt1)
    assert rt1.revoked_at is not None


def test_rotate_rejects_revoked(db):
    user = db.query(User).filter(User.email == "doctor@delmat.local").first()
    plain, rt = issue_refresh_token(db, user, _FakeRequest())
    revoke_refresh_token(db, plain)
    with pytest.raises(HTTPException) as exc:
        rotate_refresh_token(db, plain, _FakeRequest())
    assert exc.value.status_code == 401


def test_rotate_rejects_unknown_token(db):
    with pytest.raises(HTTPException) as exc:
        rotate_refresh_token(db, "no-tal-token", _FakeRequest())
    assert exc.value.status_code == 401
```

- [ ] **Step 2: Run to verify it fails**

```bash
rm -f test_med_system_master.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_security_refresh.py -v
```

Expected: `ImportError: cannot import name 'issue_refresh_token'`

- [ ] **Step 3: Agregar refresh helpers a `backend/app/security/tokens.py`**

Agregar al final del archivo (no reemplazar lo existente):

```python
import hashlib as _hashlib
import secrets as _secrets
from datetime import datetime as _datetime, timedelta as _timedelta, timezone as _timezone

from fastapi import Request as _Request
from sqlalchemy.orm import Session as _Session

from ..models import RefreshToken as _RefreshToken, User as _User


def _hash_refresh(plain: str) -> str:
    return _hashlib.sha256(plain.encode("utf-8")).hexdigest()


def issue_refresh_token(db: _Session, user: _User, request: _Request) -> tuple[str, _RefreshToken]:
    plain = _secrets.token_urlsafe(48)
    rt = _RefreshToken(
        user_id=user.id,
        token_hash=_hash_refresh(plain),
        expires_at=_datetime.now(_timezone.utc) + _timedelta(days=settings.refresh_token_days),
        user_agent=request.headers.get("user-agent", "")[:255] if hasattr(request, "headers") else "",
        ip_address=getattr(getattr(request, "client", None), "host", None),
    )
    db.add(rt)
    db.flush()
    db.commit()
    return plain, rt


def rotate_refresh_token(db: _Session, plain: str, request: _Request) -> tuple[_User, str, _RefreshToken]:
    token_hash = _hash_refresh(plain)
    rt = db.query(_RefreshToken).filter(_RefreshToken.token_hash == token_hash).first()
    if rt is None or rt.revoked_at is not None or rt.expires_at <= _datetime.now(_timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalido")
    user = db.query(_User).filter(_User.id == rt.user_id, _User.deleted_at.is_(None), _User.is_active.is_(True)).first()
    if user is None:
        rt.revoked_at = _datetime.now(_timezone.utc)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario inactivo")

    rt.revoked_at = _datetime.now(_timezone.utc)
    db.flush()
    new_plain, new_rt = issue_refresh_token(db, user, request)
    return user, new_plain, new_rt


def revoke_refresh_token(db: _Session, plain: str) -> None:
    rt = db.query(_RefreshToken).filter(_RefreshToken.token_hash == _hash_refresh(plain), _RefreshToken.revoked_at.is_(None)).first()
    if rt:
        rt.revoked_at = _datetime.now(_timezone.utc)
        db.commit()
```

- [ ] **Step 4: Run tests**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_security_refresh.py -v
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/security/tokens.py backend/tests/test_security_refresh.py
git commit -m "feat(security): refresh token issue/rotate/revoke with sha256 storage"
```

---

## Task 9: `security/rbac.py` — load_effective_permissions

**Files:**
- Create: `backend/app/security/rbac.py`
- Test: `backend/tests/test_security_rbac.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_security_rbac.py`:

```python
import pytest

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security.rbac import load_effective_permissions
from app.seed import ensure_demo_data


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    ensure_demo_data(session)
    yield session
    session.close()


def test_load_effective_permissions_for_demo_doctor(db):
    user = db.query(User).filter(User.email == "doctor@delmat.local").first()
    perms = load_effective_permissions(db, user)
    assert "patients:read" in perms
    assert isinstance(perms, set)
```

- [ ] **Step 2: Run to verify it fails**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_security_rbac.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.security.rbac'` o `AssertionError: 'patients:read' not in set()` si la seed aun no incluye permisos (eso se hace en Task 11).

- [ ] **Step 3: Implementar `rbac.py`**

Crear `backend/app/security/rbac.py`:

```python
from sqlalchemy.orm import Session

from ..models import Permission, Role, RolePermission, User, UserRole


def load_effective_permissions(db: Session, user: User) -> set[str]:
    """Devuelve el set de permission_codes que tiene el usuario via sus roles."""
    if user is None:
        return set()
    codes = (
        db.query(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .filter(UserRole.user_id == user.id)
        .filter(Permission.deleted_at.is_(None))
        .distinct()
        .all()
    )
    return {row[0] for row in codes}


def has_super_admin(role_codes: set[str]) -> bool:
    return "super_admin" in role_codes
```

(El test se verifica completo despues de Task 11 que carga los permisos base. Por ahora si la seed no los crea, el assert puede fallar — lo dejamos marcado.)

- [ ] **Step 4: Marcar test como xfail temporal y commitear**

Editar `backend/tests/test_security_rbac.py` y reemplazar el cuerpo del test por:

```python
def test_load_effective_permissions_for_demo_doctor(db):
    user = db.query(User).filter(User.email == "doctor@delmat.local").first()
    perms = load_effective_permissions(db, user)
    assert isinstance(perms, set)
    # NOTA: Tras Task 11 (seed con permisos base) el doctor debe tener 'patients:read'.
    #       Ese assert se agrega en Task 11.
```

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_security_rbac.py -v
```

Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/security/rbac.py backend/tests/test_security_rbac.py
git commit -m "feat(security): rbac.load_effective_permissions"
```

---

## Task 10: `security/deps.py` — get_current_user, require_permission, org_scope, require_super_admin

**Files:**
- Create: `backend/app/security/deps.py`
- Test: `backend/tests/test_security_deps.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_security_deps.py`:

```python
import pytest
from fastapi import FastAPI, Depends, HTTPException
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine, get_db
from app.models import User
from app.security.deps import get_current_user, require_permission, require_super_admin, org_scope
from app.security.tokens import create_access_token
from app.security.rbac import load_effective_permissions
from app.seed import ensure_demo_data


@pytest.fixture()
def app_and_user():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    ensure_demo_data(session)
    user = session.query(User).filter(User.email == "doctor@delmat.local").first()
    permissions = load_effective_permissions(session, user)
    role_codes = {ur.role.name for ur in [] if False}  # poblado tras Task 11 con seeds reales
    token, _ = create_access_token(user, permissions, role_codes=set())
    session.close()

    test_app = FastAPI()

    @test_app.get("/protected")
    def protected(current_user: User = Depends(get_current_user)):
        return {"id": current_user.id, "email": current_user.email}

    @test_app.get("/with-permission")
    def with_perm(_: None = Depends(require_permission("patients:read")),
                  current_user: User = Depends(get_current_user)):
        return {"id": current_user.id}

    @test_app.get("/super")
    def super_endpoint(_: User = Depends(require_super_admin)):
        return {"ok": True}

    @test_app.get("/with-org")
    def org_endpoint(org_id: int = Depends(org_scope)):
        return {"org_id": org_id}

    yield test_app, token, user


def test_protected_requires_token(app_and_user):
    app, token, _ = app_and_user
    client = TestClient(app)
    assert client.get("/protected").status_code == 401
    response = client.get("/protected", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


def test_invalid_token_is_rejected(app_and_user):
    app, _, _ = app_and_user
    client = TestClient(app)
    assert client.get("/protected", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_org_scope_returns_token_org_id_by_default(app_and_user):
    app, token, user = app_and_user
    client = TestClient(app)
    response = client.get("/with-org", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["org_id"] == user.organization_id
```

- [ ] **Step 2: Run to verify it fails**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_security_deps.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.security.deps'`

- [ ] **Step 3: Implementar `deps.py`**

Crear `backend/app/security/deps.py`:

```python
from typing import Callable, Optional

from fastapi import Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Role, User, UserRole
from .rbac import has_super_admin, load_effective_permissions
from .tokens import decode_access_token


_AUTH_SCHEME = "bearer"


def _extract_token(authorization: Optional[str]) -> str:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Falta cabecera Authorization",
                            headers={"WWW-Authenticate": "Bearer"})
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != _AUTH_SCHEME:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Esquema de autorizacion invalido",
                            headers={"WWW-Authenticate": "Bearer"})
    return parts[1]


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    token = _extract_token(authorization)
    payload = decode_access_token(token)
    user_id_str = payload.get("sub")
    if not user_id_str or not user_id_str.isdigit():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token sin subject valido")
    user = db.query(User).filter(User.id == int(user_id_str), User.deleted_at.is_(None), User.is_active.is_(True)).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")

    role_codes = {row[0] for row in db.query(Role.name).join(UserRole, UserRole.role_id == Role.id).filter(UserRole.user_id == user.id).all()}
    request.state.user = user
    request.state.role_codes = role_codes
    request.state.permissions = load_effective_permissions(db, user)
    return user


def require_permission(code: str) -> Callable:
    def _checker(request: Request, current_user: User = Depends(get_current_user)) -> None:
        perms = getattr(request.state, "permissions", None) or set()
        if code not in perms:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Permiso requerido: {code}")
    return _checker


def require_super_admin(request: Request, current_user: User = Depends(get_current_user)) -> User:
    role_codes = getattr(request.state, "role_codes", set()) or set()
    if not has_super_admin(role_codes):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Requiere rol super_admin")
    return current_user


def org_scope(
    request: Request,
    organization_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
) -> int:
    role_codes = getattr(request.state, "role_codes", set()) or set()
    if has_super_admin(role_codes) and organization_id is not None:
        return organization_id
    return current_user.organization_id
```

- [ ] **Step 4: Run tests**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_security_deps.py -v
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/security/deps.py backend/tests/test_security_deps.py
git commit -m "feat(security): get_current_user, require_permission, require_super_admin, org_scope"
```

---

## Task 11: Seed con permisos y roles base

**Files:**
- Modify: `backend/app/seed.py`
- Test: `backend/tests/test_seed_permissions.py`
- Modify: `backend/tests/test_security_rbac.py` (descomentar assert real)

- [ ] **Step 1: Escribir el test que falla**

Crear `backend/tests/test_seed_permissions.py`:

```python
import pytest

from app.database import Base, SessionLocal, engine
from app.models import Permission, Role, RolePermission, User, UserRole
from app.seed import ensure_demo_data


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()


def test_seed_creates_base_permissions_and_roles(db):
    ensure_demo_data(db)
    expected = {
        "patients:read", "patients:write", "patients:delete",
        "clinical:read", "clinical:write", "clinical:delete",
        "imaging:read", "imaging:write", "imaging:upload", "imaging:ai_request", "imaging:ai_review",
        "billing:read", "billing:write", "billing:cash_session", "billing:print",
        "inventory:read", "inventory:write",
        "crm:read", "crm:write",
        "hospitalization:read", "hospitalization:write", "hospitalization:discharge",
        "terminology:read", "terminology:write", "terminology:import",
        "cdss:evaluate",
        "reports:read", "reports:export",
        "admin:users", "admin:roles", "admin:permissions",
        "admin:settings", "admin:integrations", "admin:ai_runtime",
        "admin:audit_read",
        "super_admin:override_org",
    }
    codes = {p.code for p in db.query(Permission).all()}
    missing = expected - codes
    assert not missing, f"Faltan permisos: {missing}"

    role_names = {r.name for r in db.query(Role).all()}
    assert {"super_admin", "admin_clinica", "medico", "enfermero", "recepcion", "auditor"}.issubset(role_names)

    doctor = db.query(User).filter(User.email == "doctor@delmat.local").first()
    doctor_role_names = {row[0] for row in db.query(Role.name).join(UserRole).filter(UserRole.user_id == doctor.id).all()}
    assert "medico" in doctor_role_names or "admin_clinica" in doctor_role_names


def test_seed_is_idempotent(db):
    ensure_demo_data(db)
    perm_count_1 = db.query(Permission).count()
    role_count_1 = db.query(Role).count()
    ensure_demo_data(db)
    assert db.query(Permission).count() == perm_count_1
    assert db.query(Role).count() == role_count_1
```

- [ ] **Step 2: Run to verify it fails**

```bash
rm -f test_med_system_master.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_seed_permissions.py -v
```

Expected: `AssertionError: Faltan permisos: {...}`.

- [ ] **Step 3: Extender `backend/app/seed.py`**

Identificar la funcion `ensure_demo_data` y antes del `return` final agregar la siembra. Si no existe una funcion helper para upsert por codigo, agregar al inicio del archivo:

```python
_BASE_PERMISSIONS = [
    ("patients:read", "Lectura de pacientes y resumen clinico", "patients"),
    ("patients:write", "Crear/editar pacientes y subir foto", "patients"),
    ("patients:delete", "Anular paciente (soft delete)", "patients"),
    ("clinical:read", "Lectura de consultas, notas, vitales, diagnosticos", "clinical"),
    ("clinical:write", "Crear/editar consultas, notas, signos, dx", "clinical"),
    ("clinical:delete", "Anular registros clinicos", "clinical"),
    ("imaging:read", "Lectura de estudios e informes diagnosticos", "imaging"),
    ("imaging:write", "Editar estudios e informes", "imaging"),
    ("imaging:upload", "Subir DICOM/JPG/PNG/PDF", "imaging"),
    ("imaging:ai_request", "Disparar analisis IA", "imaging"),
    ("imaging:ai_review", "Revisar y aceptar/corregir analisis IA", "imaging"),
    ("billing:read", "Lectura de facturas, pagos, productos", "billing"),
    ("billing:write", "Crear/editar facturas, pagos, productos", "billing"),
    ("billing:cash_session", "Abrir/cerrar caja", "billing"),
    ("billing:print", "Imprimir tickets ESC/POS", "billing"),
    ("inventory:read", "Lectura de inventario", "billing"),
    ("inventory:write", "Editar inventario", "billing"),
    ("crm:read", "Lectura de leads, campanas, mensajes", "crm"),
    ("crm:write", "Crear leads, campanas, mensajes", "crm"),
    ("hospitalization:read", "Lectura de camas, admisiones, notas enfermeria", "hospitalization"),
    ("hospitalization:write", "Crear/editar admisiones, notas, ordenes", "hospitalization"),
    ("hospitalization:discharge", "Emitir resumenes de alta", "hospitalization"),
    ("terminology:read", "Buscar conceptos CIE-10/SNOMED/RxNorm", "terminology"),
    ("terminology:write", "Crear conceptos manuales", "terminology"),
    ("terminology:import", "Importar catalogos desde CSV/URL", "terminology"),
    ("cdss:evaluate", "Evaluar seguridad de prescripciones", "cdss"),
    ("reports:read", "Lectura del overview analitico", "reports"),
    ("reports:export", "Exportar reportes CSV", "reports"),
    ("admin:users", "Administrar usuarios", "admin"),
    ("admin:roles", "Administrar roles", "admin"),
    ("admin:permissions", "Listar permisos del sistema", "admin"),
    ("admin:settings", "Editar configuracion avanzada", "admin"),
    ("admin:integrations", "Administrar integraciones (Orthanc, Google, Keycloak)", "admin"),
    ("admin:ai_runtime", "Editar configuracion de runtime IA", "admin"),
    ("admin:audit_read", "Leer audit logs", "admin"),
    ("super_admin:override_org", "Permite pasar organization_id explicito en queries", "admin"),
]

_BASE_ROLES = {
    "super_admin": "*",
    "admin_clinica": [code for code, _, _ in _BASE_PERMISSIONS if code != "super_admin:override_org"],
    "medico": [
        "patients:read", "patients:write",
        "clinical:read", "clinical:write",
        "imaging:read", "imaging:write", "imaging:upload", "imaging:ai_request", "imaging:ai_review",
        "cdss:evaluate", "terminology:read", "reports:read",
    ],
    "enfermero": [
        "patients:read", "clinical:read",
        "hospitalization:read", "hospitalization:write",
        "terminology:read",
    ],
    "recepcion": [
        "patients:read", "patients:write", "clinical:read",
        "billing:read", "billing:write", "billing:cash_session", "billing:print",
        "crm:read", "crm:write",
    ],
    "auditor": [
        "patients:read", "clinical:read", "imaging:read",
        "billing:read", "inventory:read", "crm:read",
        "hospitalization:read", "terminology:read",
        "reports:read", "reports:export", "admin:audit_read",
    ],
}


def _ensure_permissions_and_roles(db: Session) -> None:
    from .models import Permission, Role, RolePermission, User, UserRole

    by_code: dict[str, Permission] = {}
    for code, description, module in _BASE_PERMISSIONS:
        perm = db.query(Permission).filter(Permission.code == code).first()
        if perm is None:
            perm = Permission(code=code, description=description, module=module)
            db.add(perm)
            db.flush()
        by_code[code] = perm

    role_objs: dict[str, Role] = {}
    for role_name, codes in _BASE_ROLES.items():
        role = db.query(Role).filter(Role.name == role_name).first()
        if role is None:
            role = Role(name=role_name, description=f"Rol base {role_name}", scope="organization", is_system=True)
            db.add(role)
            db.flush()
        role_objs[role_name] = role

        want_codes = list(by_code.keys()) if codes == "*" else list(codes)
        existing = {row[0] for row in db.query(Permission.code).join(RolePermission, RolePermission.permission_id == Permission.id).filter(RolePermission.role_id == role.id).all()}
        for code in want_codes:
            if code in existing:
                continue
            db.add(RolePermission(role_id=role.id, permission_id=by_code[code].id))
        db.flush()

    doctor = db.query(User).filter(User.email == "doctor@delmat.local").first()
    if doctor:
        current = {row[0] for row in db.query(Role.name).join(UserRole, UserRole.role_id == Role.id).filter(UserRole.user_id == doctor.id).all()}
        for role_name in ("medico", "admin_clinica"):
            if role_name not in current:
                db.add(UserRole(user_id=doctor.id, role_id=role_objs[role_name].id, branch_id=doctor.branch_id))
        db.flush()
    db.commit()
```

Y en la funcion `ensure_demo_data` (al final, antes del ultimo `db.commit()` o `return`), agregar:

```python
    _ensure_permissions_and_roles(db)
```

Si `from sqlalchemy.orm import Session` no esta importado en `seed.py`, agregarlo.

- [ ] **Step 4: Reactivar el assert en `test_security_rbac.py`**

Reemplazar el cuerpo del test por:

```python
def test_load_effective_permissions_for_demo_doctor(db):
    user = db.query(User).filter(User.email == "doctor@delmat.local").first()
    perms = load_effective_permissions(db, user)
    assert isinstance(perms, set)
    assert "patients:read" in perms
    assert "patients:write" in perms
    assert "clinical:write" in perms
    assert "imaging:upload" in perms
```

- [ ] **Step 5: Run tests**

```bash
rm -f test_med_system_master.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest tests/test_seed_permissions.py tests/test_security_rbac.py -v
```

Expected: `3 passed`.

- [ ] **Step 6: Commit**

```bash
git add backend/app/seed.py backend/tests/test_seed_permissions.py backend/tests/test_security_rbac.py
git commit -m "feat(seed): base permissions and roles, assign demo doctor"
```

---

## Task 12: `security/rate_limit.py` — slowapi setup

**Files:**
- Create: `backend/app/security/rate_limit.py`

- [ ] **Step 1: Implementar el modulo**

Crear `backend/app/security/rate_limit.py`:

```python
from fastapi import Request
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.responses import JSONResponse

from ..config import settings


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return get_remote_address(request)


limiter = Limiter(key_func=_client_key, default_limits=[])


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Demasiadas solicitudes. Intenta nuevamente en unos segundos.", "code": "rate_limited"},
        headers={"Retry-After": str(getattr(exc, "retry_after", 60))},
    )


__all__ = ["limiter", "rate_limit_exceeded_handler", "RateLimitExceeded"]
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/security/rate_limit.py
git commit -m "feat(security): slowapi limiter with x-forwarded-for support"
```

---

# Phase 2 — Routers `auth` y `system`

## Task 13: `routers/auth.py` — login con lockout y rate-limit

**Files:**
- Create: `backend/app/routers/__init__.py` (vacio)
- Create: `backend/app/routers/auth.py`
- Modify: `backend/app/schemas.py`
- Test: `backend/tests/test_auth_login.py`

- [ ] **Step 1: Agregar schemas en `backend/app/schemas.py`**

Agregar al final del archivo:

```python
class LoginRequestV2(BaseModel):
    email: EmailStr
    password: str


class MeUserSummary(BaseModel):
    id: int
    email: str
    full_name: str
    organization_id: int
    branch_id: Optional[int] = None
    role_title: Optional[str] = None
    role_codes: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)


class LoginResponseV2(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: MeUserSummary


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class LogoutResponse(BaseModel):
    status: str = "ok"
```

- [ ] **Step 2: Escribir el test de login**

Crear `backend/tests/test_auth_login.py`:

```python
import os
import time
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_auth_login.db")
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    return TestClient(app)


def test_login_ok_returns_access_and_sets_refresh_cookie(client):
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert "patients:read" in body["user"]["permissions"]
    assert "delmat_refresh" in response.cookies


def test_login_bad_password(client):
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "WRONG"})
    assert response.status_code == 401


def test_login_unknown_email(client):
    response = client.post("/api/auth/login", json={"email": "nope@delmat.local", "password": "WRONG"})
    assert response.status_code == 401


def test_login_ip_rate_limit_kicks_in(client):
    # 5/minute IP limit. Hacer 7 intentos malos seguidos.
    statuses = [client.post("/api/auth/login",
                            json={"email": "rate@delmat.local", "password": "x"},
                            headers={"X-Forwarded-For": "10.20.30.40"}).status_code
                for _ in range(7)]
    assert 429 in statuses
```

- [ ] **Step 3: Verificar que falla**

```bash
rm -f test_auth_login.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_auth_login.db" pytest tests/test_auth_login.py -v
```

Expected: 404 en todos los tests porque `/api/auth/login` todavia esta en `main.py` (formato viejo). Vamos a sustituirlo.

- [ ] **Step 4: Crear `backend/app/routers/__init__.py` (vacio)**

```bash
touch backend/app/routers/__init__.py
```

- [ ] **Step 5: Crear `backend/app/routers/auth.py`**

```python
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import AuthAttempt, User
from ..schemas import LoginRequestV2, LoginResponseV2, LogoutResponse, MeUserSummary, RefreshResponse
from ..security.passwords import verify_password
from ..security.rate_limit import limiter
from ..security.rbac import has_super_admin, load_effective_permissions
from ..security.tokens import (
    create_access_token,
    issue_refresh_token,
    revoke_refresh_token,
    rotate_refresh_token,
)


router = APIRouter(prefix="/api/auth", tags=["Auth"])
_REFRESH_COOKIE = "delmat_refresh"


def _log_attempt(db: Session, email: str, request: Request, success: bool, reason: str) -> None:
    db.add(AuthAttempt(
        email=email.lower().strip()[:255],
        ip_address=(request.client.host if request.client else None),
        success=success,
        reason=reason,
        user_agent=(request.headers.get("user-agent", "")[:255]),
    ))
    db.commit()


def _is_locked_out(db: Session, email: str) -> bool:
    window_start = datetime.now(timezone.utc) - timedelta(minutes=settings.lockout_window_minutes)
    bad_count = (
        db.query(AuthAttempt)
        .filter(AuthAttempt.email == email.lower().strip())
        .filter(AuthAttempt.reason == "bad_password")
        .filter(AuthAttempt.created_at >= window_start)
        .count()
    )
    return bad_count >= settings.lockout_consecutive_failures


def _user_role_codes(db: Session, user: User) -> set[str]:
    from ..models import Role, UserRole
    rows = db.query(Role.name).join(UserRole, UserRole.role_id == Role.id).filter(UserRole.user_id == user.id).all()
    return {row[0] for row in rows}


def _set_refresh_cookie(response: Response, value: str) -> None:
    response.set_cookie(
        key=_REFRESH_COOKIE,
        value=value,
        max_age=settings.refresh_token_days * 24 * 3600,
        secure=settings.cookie_secure,
        httponly=True,
        samesite=settings.cookie_samesite,
        path="/api/auth",
    )


def _delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(_REFRESH_COOKIE, path="/api/auth")


@router.post("/login", response_model=LoginResponseV2)
@limiter.limit(settings.rate_limit_login_ip)
def login(payload: LoginRequestV2, request: Request, response: Response, db: Session = Depends(get_db)):
    email_lc = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email_lc, User.deleted_at.is_(None)).first()

    role_codes = _user_role_codes(db, user) if user else set()
    if user and not has_super_admin(role_codes) and _is_locked_out(db, email_lc):
        _log_attempt(db, email_lc, request, success=False, reason="locked")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Demasiados intentos. Reintenta en {settings.lockout_cooldown_minutes} minutos.",
            headers={"Retry-After": str(settings.lockout_cooldown_minutes * 60)},
        )

    if user is None or not verify_password(payload.password, user.hashed_password):
        _log_attempt(db, email_lc, request, success=False, reason="bad_password")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales invalidas")

    if not user.is_active:
        _log_attempt(db, email_lc, request, success=False, reason="user_disabled")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario deshabilitado")

    permissions = load_effective_permissions(db, user)
    access_token, _expires = create_access_token(user, permissions, role_codes=role_codes)
    refresh_plain, _rt = issue_refresh_token(db, user, request)
    _set_refresh_cookie(response, refresh_plain)
    _log_attempt(db, email_lc, request, success=True, reason="ok")

    return LoginResponseV2(
        access_token=access_token,
        expires_in=settings.access_token_minutes * 60,
        user=MeUserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            organization_id=user.organization_id,
            branch_id=user.branch_id,
            role_title=user.role_title,
            role_codes=sorted(role_codes),
            permissions=sorted(permissions),
        ),
    )


@router.post("/refresh", response_model=RefreshResponse)
def refresh_endpoint(request: Request, response: Response, db: Session = Depends(get_db),
                    delmat_refresh: str | None = Cookie(default=None)):
    if not delmat_refresh:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sin cookie de refresh")
    user, new_plain, _rt = rotate_refresh_token(db, delmat_refresh, request)
    role_codes = _user_role_codes(db, user)
    permissions = load_effective_permissions(db, user)
    access_token, _expires = create_access_token(user, permissions, role_codes=role_codes)
    _set_refresh_cookie(response, new_plain)
    return RefreshResponse(access_token=access_token, expires_in=settings.access_token_minutes * 60)


@router.post("/logout", response_model=LogoutResponse)
def logout_endpoint(request: Request, response: Response, db: Session = Depends(get_db),
                    delmat_refresh: str | None = Cookie(default=None)):
    if delmat_refresh:
        revoke_refresh_token(db, delmat_refresh)
    _delete_refresh_cookie(response)
    return LogoutResponse(status="ok")


@router.get("/me", response_model=MeUserSummary)
def me_endpoint(request: Request, db: Session = Depends(get_db)):
    from ..security.deps import get_current_user
    current_user = get_current_user(request=request, authorization=request.headers.get("authorization"), db=db)
    role_codes = _user_role_codes(db, current_user)
    permissions = load_effective_permissions(db, current_user)
    return MeUserSummary(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        organization_id=current_user.organization_id,
        branch_id=current_user.branch_id,
        role_title=current_user.role_title,
        role_codes=sorted(role_codes),
        permissions=sorted(permissions),
    )
```

- [ ] **Step 6: Wire del router en `main.py`** (temporal — convive con el viejo)

Editar `backend/app/main.py`:

1. Reemplazar la importacion de `create_access_token, verify_password` por imports relevantes nuevos (los manejara el router) — pero **NO eliminar** la ruta `/api/auth/login` vieja todavia para evitar romper hasta despues del swap. Mejor: registrar el nuevo router con prefix distinto.

En realidad la prioridad ahora es swap atomico. Lo hacemos en este step asi:

- En `main.py`, AGREGAR justo despues de `app = FastAPI(...)`:

```python
from .security.rate_limit import limiter, rate_limit_exceeded_handler, RateLimitExceeded
from .routers import auth as auth_router

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
app.include_router(auth_router.router)
```

- ELIMINAR la ruta vieja:

```python
@app.post("/api/auth/login", response_model=schemas.LoginResponse, tags=["Auth"])
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    ...
```

(Buscar y borrar el bloque completo.)

- [ ] **Step 7: Run tests**

```bash
rm -f test_auth_login.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_auth_login.db" pytest tests/test_auth_login.py -v
```

Expected: `4 passed`.

- [ ] **Step 8: Commit**

```bash
git add backend/app/routers/__init__.py backend/app/routers/auth.py backend/app/schemas.py backend/app/main.py backend/tests/test_auth_login.py
git commit -m "feat(auth): router with login, refresh, logout, me + rate-limit + lockout"
```

---

## Task 14: Tests de refresh y logout

**Files:**
- Test: `backend/tests/test_auth_refresh_logout.py`

- [ ] **Step 1: Escribir el test**

Crear `backend/tests/test_auth_refresh_logout.py`:

```python
import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_auth_refresh.db")
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    return TestClient(app)


def _login(client):
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    assert response.status_code == 200
    return response


def test_refresh_rotates_token(client):
    login = _login(client)
    original_cookie = login.cookies.get("delmat_refresh")
    assert original_cookie

    refresh = client.post("/api/auth/refresh", cookies={"delmat_refresh": original_cookie})
    assert refresh.status_code == 200
    new_cookie = refresh.cookies.get("delmat_refresh")
    assert new_cookie and new_cookie != original_cookie

    again = client.post("/api/auth/refresh", cookies={"delmat_refresh": original_cookie})
    assert again.status_code == 401


def test_logout_invalidates_refresh(client):
    login = _login(client)
    cookie = login.cookies.get("delmat_refresh")
    logout = client.post("/api/auth/logout", cookies={"delmat_refresh": cookie})
    assert logout.status_code == 200
    refresh = client.post("/api/auth/refresh", cookies={"delmat_refresh": cookie})
    assert refresh.status_code == 401


def test_me_requires_access_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401

    login = _login(client)
    token = login.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "doctor@delmat.local"
```

- [ ] **Step 2: Run tests**

```bash
rm -f test_auth_refresh.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_auth_refresh.db" pytest tests/test_auth_refresh_logout.py -v
```

Expected: `3 passed`.

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_auth_refresh_logout.py
git commit -m "test(auth): refresh rotation, logout invalidation, /me"
```

---

# Phase 3 — Routers de dominio (autenticados)

Cada router de dominio sigue el mismo patron. Detallo el de Patients y luego doy el patron para el resto.

## Task 15: `routers/system.py` — endpoints publicos

**Files:**
- Create: `backend/app/routers/system.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_system_endpoints.py`

- [ ] **Step 1: Crear `backend/app/routers/system.py`**

```python
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import clinical_services, imaging_services, models, settings_services
from ..database import get_db


router = APIRouter(tags=["System"])


@router.get("/")
def read_root():
    return {"message": "Clinica DelMat Medical Platform API", "docs": "/docs", "health": "/health"}


@router.get("/health")
def health_check():
    return {"status": "ok"}


@router.get("/api/system/diagnostics")
def system_diagnostics(organization_id: int = 1, db: Session = Depends(get_db)):
    settings_bundle = settings_services.get_settings_bundle(db, organization_id)
    cie10_count = (
        db.query(models.TerminologyConcept)
        .filter(
            models.TerminologyConcept.system == "CIE-10",
            models.TerminologyConcept.deleted_at.is_(None),
            models.TerminologyConcept.is_active.is_(True),
        )
        .count()
    )
    patients_count = db.query(models.Patient).filter(models.Patient.deleted_at.is_(None)).count()
    users_count = db.query(models.User).filter(models.User.deleted_at.is_(None), models.User.is_active.is_(True)).count()
    appointments_count = db.query(models.Appointment).filter(models.Appointment.deleted_at.is_(None)).count()
    google = settings_bundle.get("agenda", {}).get("google_calendar", {})
    integrations = settings_bundle.get("integrations", {}).get("items", [])
    orthanc = next((item for item in integrations if "orthanc" in str(item.get("provider", "")).lower()), {})
    ai_health = imaging_services.ai_runtime_health()

    issues: list[dict[str, str]] = []
    if cie10_count < 100:
        issues.append({"severity": "warn", "code": "cie10_catalog_incomplete",
                       "message": "Catalogo CIE-10 local incompleto.", "action": "terminology"})
    if not google.get("client_id") or not google.get("has_client_secret"):
        issues.append({"severity": "warn", "code": "google_credentials_missing",
                       "message": "Google Calendar requiere credenciales.", "action": "settings:agenda"})
    if ai_health.get("status") == "safe_fallback":
        issues.append({"severity": "info", "code": "ai_safe_mode",
                       "message": "AI Gateway no conectado, modo seguro.", "action": "aiRuntime"})
    if not orthanc.get("enabled"):
        issues.append({"severity": "info", "code": "orthanc_not_enabled",
                       "message": "Orthanc no esta habilitado.", "action": "settings:integrations"})

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "api": {"status": "ok"},
        "database": {"status": "ok", "patients": patients_count, "users": users_count, "appointments": appointments_count},
        "terminology": {"status": "ready" if cie10_count else "catalog_required", "cie10_count": cie10_count},
        "google_calendar": {"status": google.get("status", "pendiente"),
                            "has_client_id": bool(google.get("client_id")),
                            "has_client_secret": bool(google.get("has_client_secret")),
                            "redirect_uri": google.get("redirect_uri")},
        "ai_gateway": ai_health,
        "orthanc": {"status": orthanc.get("status", "pendiente"),
                    "enabled": bool(orthanc.get("enabled")),
                    "base_url": orthanc.get("base_url")},
        "modules": settings_bundle.get("modules", {}),
        "issues": issues,
    }


@router.get("/api/integrations/readiness")
def get_integration_readiness(db: Session = Depends(get_db)):
    return clinical_services.integration_readiness(db)
```

- [ ] **Step 2: Test smoke**

Crear `backend/tests/test_system_endpoints.py`:

```python
import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_system.db")
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    return TestClient(app)


def test_root_and_health_are_public(client):
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/health").json()["status"] == "ok"


def test_diagnostics_is_public_in_f1(client):
    response = client.get("/api/system/diagnostics")
    assert response.status_code == 200
    assert "issues" in response.json()


def test_readiness_is_public(client):
    response = client.get("/api/integrations/readiness")
    assert response.status_code == 200
```

- [ ] **Step 3: Registrar el router en `main.py`**

En `backend/app/main.py`:

1. Importar el router: `from .routers import system as system_router`
2. Despues de `app.include_router(auth_router.router)` agregar `app.include_router(system_router.router)`
3. Eliminar de `main.py` las rutas viejas: `read_root`, `health_check`, `system_diagnostics`, `get_integration_readiness`. Buscar y borrar los bloques.

- [ ] **Step 4: Run tests**

```bash
rm -f test_system.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_system.db" pytest tests/test_system_endpoints.py -v
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/system.py backend/app/main.py backend/tests/test_system_endpoints.py
git commit -m "feat(routers): system router with public root/health/diagnostics/readiness"
```

---

## Task 16: `routers/patients.py` — patron de referencia para dominios

**Files:**
- Create: `backend/app/routers/patients.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_patients_secured.py`
- Modify: `backend/app/crud.py` (lista negra en `update_record`)

- [ ] **Step 1: Endurecer `crud.update_record` con lista negra**

Editar `backend/app/crud.py`. En la funcion `update_record(...)`, agregar al inicio del bucle de asignaciones una lista negra. Si la firma es algo como:

```python
def update_record(db, model, record_id, payload):
    ...
    for field, value in payload.items():
        setattr(record, field, value)
```

Reemplazarla por:

```python
_PROTECTED_FIELDS = {"id", "organization_id", "created_at", "deleted_at", "hashed_password"}


def update_record(db, model, record_id, payload):
    record = db.query(model).filter(model.id == record_id, getattr(model, "deleted_at", None).is_(None)).first()
    if record is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"{model.__name__} no encontrado")
    for field, value in (payload or {}).items():
        if field in _PROTECTED_FIELDS:
            continue
        if not hasattr(record, field):
            continue
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record
```

(Si la implementacion exacta difiere, mantener la logica y agregar el filtro `if field in _PROTECTED_FIELDS: continue`.)

- [ ] **Step 2: Crear `backend/app/routers/patients.py`**

```python
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from .. import clinical_services, crud, models, schemas
from ..database import get_db
from ..security.deps import get_current_user, require_permission, org_scope


router = APIRouter(prefix="/api", tags=["Patients"], dependencies=[Depends(get_current_user)])


@router.get("/patients", response_model=list[schemas.PatientRead])
def list_patients(skip: int = 0, limit: int = 100,
                  org_id: int = Depends(org_scope),
                  _: None = Depends(require_permission("patients:read")),
                  db: Session = Depends(get_db)):
    return (db.query(models.Patient)
            .filter(models.Patient.organization_id == org_id, models.Patient.deleted_at.is_(None))
            .offset(skip).limit(limit).all())


@router.post("/patients", response_model=schemas.PatientRead)
def create_patient(payload: schemas.PatientCreate,
                   org_id: int = Depends(org_scope),
                   _: None = Depends(require_permission("patients:write")),
                   db: Session = Depends(get_db)):
    data = payload.model_dump()
    data["organization_id"] = org_id
    return crud.create_patient(db, schemas.PatientCreate(**data))


@router.get("/patients/{patient_id}", response_model=schemas.PatientRead)
def get_patient(patient_id: int,
                org_id: int = Depends(org_scope),
                _: None = Depends(require_permission("patients:read")),
                db: Session = Depends(get_db)):
    patient = (db.query(models.Patient)
               .filter(models.Patient.id == patient_id, models.Patient.organization_id == org_id, models.Patient.deleted_at.is_(None))
               .first())
    if patient is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return patient


@router.patch("/patients/{patient_id}", response_model=schemas.PatientRead)
def update_patient(patient_id: int, payload: schemas.PatientUpdate,
                   org_id: int = Depends(org_scope),
                   _: None = Depends(require_permission("patients:write")),
                   db: Session = Depends(get_db)):
    # Reusa update_record con la lista negra ya activa.
    existing = (db.query(models.Patient)
                .filter(models.Patient.id == patient_id, models.Patient.organization_id == org_id, models.Patient.deleted_at.is_(None))
                .first())
    if existing is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return crud.update_record(db, models.Patient, patient_id, payload.model_dump(exclude_unset=True))


@router.post("/patients/{patient_id}/photo", response_model=schemas.PatientPhotoUploadResponse)
async def upload_patient_photo(patient_id: int,
                               file: UploadFile = File(...),
                               uploaded_by_id: int | None = Form(None),
                               org_id: int = Depends(org_scope),
                               _: None = Depends(require_permission("patients:write")),
                               db: Session = Depends(get_db)):
    patient = await clinical_services.upload_patient_photo(db, patient_id, file, uploaded_by_id)
    if patient.organization_id != org_id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return {"patient": patient, "photo_url": patient.photo_url}


@router.get("/patients/{patient_id}/summary", response_model=schemas.PatientSummary)
def get_patient_summary(patient_id: int,
                        org_id: int = Depends(org_scope),
                        _: None = Depends(require_permission("patients:read")),
                        db: Session = Depends(get_db)):
    patient = (db.query(models.Patient)
               .filter(models.Patient.id == patient_id, models.Patient.organization_id == org_id, models.Patient.deleted_at.is_(None))
               .first())
    if patient is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return crud.get_patient_summary(db, patient_id)


@router.delete("/patients/{patient_id}")
def void_patient(patient_id: int,
                 org_id: int = Depends(org_scope),
                 _: None = Depends(require_permission("patients:delete")),
                 db: Session = Depends(get_db)):
    existing = (db.query(models.Patient)
                .filter(models.Patient.id == patient_id, models.Patient.organization_id == org_id, models.Patient.deleted_at.is_(None))
                .first())
    if existing is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return crud.soft_delete_record(db, models.Patient, patient_id)


@router.get("/contacts", response_model=list[schemas.PatientContactRead])
def list_contacts(skip: int = 0, limit: int = 100,
                  _: None = Depends(require_permission("patients:read")),
                  db: Session = Depends(get_db)):
    return crud.list_records(db, models.PatientContact, skip, limit)


@router.post("/contacts", response_model=schemas.PatientContactRead)
def create_contact(payload: schemas.PatientContactCreate,
                   _: None = Depends(require_permission("patients:write")),
                   db: Session = Depends(get_db)):
    return crud.create_record(db, models.PatientContact, payload.model_dump())
```

- [ ] **Step 3: Test seguro de patients**

Crear `backend/tests/test_patients_secured.py`:

```python
import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client_and_token():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_patients_sec.db")
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    assert login.status_code == 200
    return client, login.json()["access_token"]


def test_patients_requires_auth(client_and_token):
    client, _ = client_and_token
    assert client.get("/api/patients").status_code == 401


def test_patients_list_with_token(client_and_token):
    client, token = client_and_token
    response = client.get("/api/patients", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_patients_patch_protected_field_is_ignored(client_and_token):
    client, token = client_and_token
    listing = client.get("/api/patients", headers={"Authorization": f"Bearer {token}"})
    patient_id = listing.json()[0]["id"]
    response = client.patch(
        f"/api/patients/{patient_id}",
        json={"phone": "+51 911 222 333", "organization_id": 999},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["organization_id"] == 1
    assert response.json()["phone"] == "+51 911 222 333"
```

- [ ] **Step 4: Eliminar de `main.py` las rutas viejas de patients y wirear el router**

En `backend/app/main.py`:

1. Importar: `from .routers import patients as patients_router`
2. Despues de incluir system: `app.include_router(patients_router.router)`
3. Buscar y eliminar los siguientes bloques de `main.py`:
   - `list_patients`, `create_patient`, `get_patient`, `update_patient`, `void_patient`
   - `upload_patient_photo`, `get_patient_summary`
   - `list_contacts`, `create_contact`

- [ ] **Step 5: Run tests**

```bash
rm -f test_patients_sec.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_patients_sec.db" pytest tests/test_patients_secured.py -v
```

Expected: `3 passed`.

- [ ] **Step 6: Commit**

```bash
git add backend/app/routers/patients.py backend/app/crud.py backend/app/main.py backend/tests/test_patients_secured.py
git commit -m "feat(routers): patients router with auth + RBAC + org_scope; crud blacklist"
```

---

## Task 17: `routers/clinical.py`

**Files:**
- Create: `backend/app/routers/clinical.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_clinical_secured.py`

- [ ] **Step 1: Crear router**

Crear `backend/app/routers/clinical.py` siguiendo el patron de patients. Endpoints (referencia: el spec §4.5):

| Endpoint | Permiso |
|---|---|
| GET /api/consultations, /api/clinical-notes, /api/vital-signs, /api/medical-histories, /api/allergies, /api/diagnoses, /api/prescriptions, /api/medications | clinical:read |
| POST /api/consultations, /api/clinical-notes, /api/vital-signs, /api/medical-histories, /api/allergies, /api/diagnoses, /api/prescriptions, /api/medications, /api/clinical-encounters | clinical:write |
| GET/POST /api/appointments | clinical:read / clinical:write |
| PATCH /api/appointments/{id} | clinical:write |
| POST /api/appointments/{id}/sync-google | clinical:write |
| GET/POST /api/lab-orders, /api/imaging-orders | clinical:read / clinical:write |
| POST /api/cdss/evaluate-prescription | cdss:evaluate |
| POST /api/files/upload, GET/POST /api/files | clinical:write (write) / clinical:read (read) |

Plantilla por endpoint:

```python
@router.get("/consultations", response_model=list[schemas.ConsultationRead])
def list_consultations(skip: int = 0, limit: int = 100,
                       _: None = Depends(require_permission("clinical:read")),
                       db: Session = Depends(get_db)):
    return crud.list_records(db, models.Consultation, skip, limit)


@router.post("/consultations", response_model=schemas.ConsultationRead)
def create_consultation(payload: schemas.ConsultationCreate,
                        _: None = Depends(require_permission("clinical:write")),
                        db: Session = Depends(get_db)):
    return crud.create_record(db, models.Consultation, payload.model_dump())
```

**`PATCH /api/appointments/{id}` debe usar `schemas.AppointmentUpdate` (creado en Task 25, todavia no existe).** Por ahora, en `clinical.py` poner un placeholder `payload: schemas.AppointmentCreate` y dejar un `# TODO Task 25 cambiar a AppointmentUpdate`. **Eliminar este TODO en Task 25.**

- [ ] **Step 2: Eliminar las rutas equivalentes de `main.py` y wirear el router**

`from .routers import clinical as clinical_router` + `app.include_router(clinical_router.router, prefix="/api")` (o ajustar prefix).

- [ ] **Step 3: Test smoke**

Crear `backend/tests/test_clinical_secured.py`:

```python
import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client_token():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_clinical_sec.db")
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    return client, login.json()["access_token"]


def test_consultations_requires_auth(client_token):
    client, _ = client_token
    assert client.get("/api/consultations").status_code == 401


def test_clinical_encounter_with_auth(client_token):
    client, token = client_token
    payload = {
        "patient_id": 1,
        "provider_id": 1,
        "complaint": {"chiefComplaint": "Dolor de garganta"},
        "vitals": {"height_cm": 170, "weight_kg": 70, "temperature_c": 37.8},
        "diagnosis_plan": {
            "diagnosis": "J02.9 Faringitis aguda",
            "diagnosisCode": "J02.9",
            "diagnosisSystem": "CIE-10",
            "medicationName": "Paracetamol",
            "medicationDose": "500 mg",
            "medicationFrequency": "cada 8 horas",
            "treatmentPlan": "Hidratacion",
        },
    }
    response = client.post("/api/clinical-encounters", json=payload, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["diagnosis"]["code"] == "J02.9"


def test_cdss_requires_cdss_evaluate(client_token):
    client, token = client_token
    response = client.post("/api/cdss/evaluate-prescription",
                           json={"patient_id": 1, "medication_name": "Amoxicilina 500 mg", "ingredient": "amoxicilina"},
                           headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
```

- [ ] **Step 4: Run tests**

```bash
rm -f test_clinical_sec.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_clinical_sec.db" pytest tests/test_clinical_secured.py -v
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/clinical.py backend/app/main.py backend/tests/test_clinical_secured.py
git commit -m "feat(routers): clinical router (consultations/notes/vitals/dx/appointments/files/cdss)"
```

---

## Task 18: `routers/imaging.py`

**Files:**
- Create: `backend/app/routers/imaging.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_imaging_secured.py`

Endpoints (spec §4.5):

| Endpoint | Permiso |
|---|---|
| GET /api/imaging/studies, /api/imaging/ai-analyses, /api/diagnostic-reports, /api/fhir/imaging-studies/{id}, /api/fhir/diagnostic-reports/{id} | imaging:read |
| POST /api/imaging/studies | imaging:write |
| POST /api/imaging/studies/upload | imaging:upload |
| POST /api/imaging/orthanc/sync, /api/imaging/studies/{id}/analyze | imaging:ai_request |
| POST /api/imaging/ai-analyses/{id}/review | imaging:ai_review |
| GET/POST /api/diagnostic-reports | imaging:read / imaging:write |

- [ ] **Step 1: Crear router siguiendo el patron**

(Copia los handlers de `main.py` correspondientes — cada uno gana su `Depends(require_permission(...))`.)

- [ ] **Step 2: Test secured**

```python
import os, pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client_token():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_imaging_sec.db")
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    return client, login.json()["access_token"]


def test_studies_requires_auth(client_token):
    client, _ = client_token
    assert client.get("/api/imaging/studies").status_code == 401


def test_studies_with_token(client_token):
    client, token = client_token
    response = client.get("/api/imaging/studies", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


def test_upload_demo_image(client_token):
    client, token = client_token
    response = client.post(
        "/api/imaging/studies/upload",
        data={"patient_id": "1", "organization_id": "1", "branch_id": "1", "modality": "OT",
              "study_description": "Test foto"},
        files={"file": ("demo.jpg", b"demo-image-bytes", "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
```

- [ ] **Step 3: Run, eliminar rutas viejas de `main.py`, wirear**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_imaging_sec.db" pytest tests/test_imaging_secured.py -v
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/routers/imaging.py backend/app/main.py backend/tests/test_imaging_secured.py
git commit -m "feat(routers): imaging router with read/write/upload/ai_request/ai_review"
```

---

## Task 19: `routers/billing.py`

Endpoints:

| Endpoint | Permiso |
|---|---|
| GET /api/invoices, /api/payments, /api/cash-sessions, /api/products-services, /api/inventory, /api/print-jobs | billing:read |
| POST /api/invoices, /api/payments, /api/products-services, /api/inventory | billing:write |
| POST /api/cash-sessions | billing:cash_session |
| POST /api/print-jobs/tickets | billing:print |

- [ ] Mismo patron: router + tests + eliminar rutas viejas + commit con mensaje `feat(routers): billing router`.

---

## Task 20: `routers/admin.py`

Endpoints:

| Endpoint | Permiso |
|---|---|
| GET/POST/PATCH/DELETE/PUT /api/users, /api/users/{id}, /api/users/{id}/roles, /api/users/{id}/password, /api/users/{id}/effective-permissions | admin:users |
| GET/POST/PATCH /api/roles, /api/roles/{id}, /api/roles/{id}/permissions | admin:roles |
| GET /api/permissions | admin:permissions |
| GET/PATCH /api/settings, POST /api/settings/logo, /api/settings/google-calendar/* | admin:settings |
| GET/POST /api/integration-settings | admin:integrations |
| GET/POST /api/ai-runtime-settings, /api/ai-runtime/health | admin:ai_runtime |
| GET/POST /api/data-export-jobs | admin:integrations (export jobs son ETL hacia investigacion) |
| GET /api/audit-logs | admin:audit_read |
| GET/POST /api/organizations, /api/branches | super_admin (usar `require_super_admin` en lugar de `require_permission`) |

- [ ] Mismo patron + tests (incluir test que un `medico` no puede listar usuarios).
- [ ] Commit: `feat(routers): admin router with strict permissions`.

---

## Task 21: `routers/crm.py`

Endpoints: `/api/leads`, `/api/marketing-campaigns`, `/api/messages` → `crm:read` / `crm:write`.

- [ ] Patron + tests + commit `feat(routers): crm router`.

---

## Task 22: `routers/hospitalization.py`

Endpoints: `/api/rooms`, `/api/beds`, `/api/hospital-admissions`, `/api/nursing-notes`, `/api/medical-orders`, `/api/discharge-summaries`, `/api/telemedicine-sessions` → `hospitalization:read` / `hospitalization:write` / `hospitalization:discharge` (solo para `/discharge-summaries`).

- [ ] Patron + tests + commit `feat(routers): hospitalization + telemedicine router`.

---

## Task 23: `routers/terminology.py`

Endpoints:

| Endpoint | Permiso |
|---|---|
| GET /api/terminology/concepts, /api/terminology/concepts/search, /api/medication-catalog, /api/clinical-templates, /api/clinical-decision-rules, /api/clinical-alerts | terminology:read |
| POST /api/terminology/concepts, /api/medication-catalog, /api/clinical-templates, /api/clinical-decision-rules | terminology:write |
| POST /api/terminology/concepts/import-csv, /api/terminology/concepts/import-url | terminology:import |
| GET/POST /api/support-tickets | terminology:read (lectura) y `clinical:write` (escritura) — colocar bajo support si se prefiere, pero por simplicidad va aqui |

- [ ] Patron + tests + commit `feat(routers): terminology + CDSS rules + clinical templates router`.

---

## Task 24: `routers/reports.py`

Endpoints:

| Endpoint | Permiso |
|---|---|
| GET /api/reports/overview | reports:read |
| POST /api/reports/export | reports:export |

- [ ] Patron + tests + commit `feat(routers): reports router`.

---

# Phase 4 — Limpieza, lifespan, CORS, validacion

## Task 25: `AppointmentUpdate` schema y aplicarlo en `clinical.py`

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/routers/clinical.py`
- Test: `backend/tests/test_validation.py`

- [ ] **Step 1: Agregar schema**

En `backend/app/schemas.py`:

```python
from typing import Literal


class AppointmentUpdate(BaseModel):
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    status: Optional[Literal["programada", "confirmada", "llego", "en atencion", "atendida", "no asistio", "cancelada"]] = None
    type: Optional[Literal["presencial", "teleconsulta"]] = None
    room: Optional[str] = None
    notes: Optional[str] = None
    provider_id: Optional[int] = None
```

- [ ] **Step 2: Cambiar el handler en `routers/clinical.py`**

Reemplazar la firma `def update_appointment(... payload: schemas.AppointmentCreate, ...)` por:

```python
@router.patch("/appointments/{appointment_id}", response_model=schemas.AppointmentRead)
def update_appointment(appointment_id: int, payload: schemas.AppointmentUpdate,
                       _: None = Depends(require_permission("clinical:write")),
                       db: Session = Depends(get_db)):
    return crud.update_record(db, models.Appointment, appointment_id, payload.model_dump(exclude_unset=True))
```

- [ ] **Step 3: Test de validacion**

Crear `backend/tests/test_validation.py`:

```python
import os, pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client_token():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_validation.db")
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    return client, login.json()["access_token"]


def test_update_appointment_rejects_unknown_field(client_token):
    client, token = client_token
    response = client.patch(
        "/api/appointments/1",
        json={"organization_id": 99, "status": "confirmada"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code in (200, 422)
    if response.status_code == 200:
        # Si pasa, la lista negra de crud debio ignorar organization_id.
        listing = client.get("/api/appointments", headers={"Authorization": f"Bearer {token}"}).json()
        first = next(item for item in listing if item["id"] == 1)
        assert first["organization_id"] == 1
    else:
        assert "organization_id" in response.text.lower() or "extra" in response.text.lower()


def test_update_appointment_invalid_status_rejected(client_token):
    client, token = client_token
    response = client.patch(
        "/api/appointments/1",
        json={"status": "estado-inexistente"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
```

- [ ] **Step 4: Run tests**

```bash
rm -f test_validation.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_validation.db" pytest tests/test_validation.py -v
```

Expected: `2 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas.py backend/app/routers/clinical.py backend/tests/test_validation.py
git commit -m "fix(security): AppointmentUpdate schema replaces raw dict payload"
```

---

## Task 26: CORS estricto desde `settings`

**Files:**
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_cors.py`

- [ ] **Step 1: Test**

Crear `backend/tests/test_cors.py`:

```python
import os
from fastapi.testclient import TestClient


def test_cors_rejects_non_whitelisted_origin():
    os.environ.setdefault("JWT_SECRET", "x" * 48)
    os.environ.setdefault("DATABASE_URL", "sqlite:///./test_cors.db")
    os.environ["ALLOWED_ORIGINS"] = '["http://localhost:5173"]'
    from importlib import reload
    from app import config as config_module
    reload(config_module)
    from app.main import app
    client = TestClient(app)
    response = client.options("/api/auth/login",
                              headers={"Origin": "https://evil.example.com",
                                       "Access-Control-Request-Method": "POST"})
    # Esperamos NO recibir Access-Control-Allow-Origin para evil.example.com
    assert response.headers.get("access-control-allow-origin") not in ("https://evil.example.com", "*")


def test_cors_allows_whitelisted_origin():
    from app.main import app
    client = TestClient(app)
    response = client.options("/api/auth/login",
                              headers={"Origin": "http://localhost:5173",
                                       "Access-Control-Request-Method": "POST"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
```

- [ ] **Step 2: Reemplazar el middleware CORS en `main.py`**

Eliminar:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    ...
)
```

Reemplazar por:

```python
from .config import settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)
```

- [ ] **Step 3: Run**

```bash
rm -f test_cors.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_cors.db" pytest tests/test_cors.py -v
```

Expected: `2 passed`.

- [ ] **Step 4: Commit**

```bash
git add backend/app/main.py backend/tests/test_cors.py
git commit -m "fix(security): strict CORS from settings.allowed_origins"
```

---

## Task 27: `main.py` final + `lifespan`

**Files:**
- Modify: `backend/app/main.py`

- [ ] **Step 1: Confirmar que ninguna ruta queda en `main.py`**

```bash
grep -E "^@app\\.(get|post|patch|put|delete)" backend/app/main.py || echo "OK: no quedan rutas en main.py"
```

Expected: `OK: no quedan rutas en main.py`.

Si quedan, mover al router de dominio que corresponda y volver a verificar.

- [ ] **Step 2: Reescribir `backend/app/main.py` completo**

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import models
from .config import settings
from .database import SessionLocal, engine
from .routers import (
    admin as admin_router,
    auth as auth_router,
    billing as billing_router,
    clinical as clinical_router,
    crm as crm_router,
    hospitalization as hospitalization_router,
    imaging as imaging_router,
    patients as patients_router,
    reports as reports_router,
    system as system_router,
    terminology as terminology_router,
)
from .security.rate_limit import RateLimitExceeded, limiter, rate_limit_exceeded_handler
from .seed import ensure_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # En produccion las tablas se gestionan con Alembic. En dev/local creamos por conveniencia.
    if settings.delmat_env.lower() not in {"production", "prod"}:
        models.Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Clinica DelMat Medical Platform API",
    description="API-first EMR, agenda, billing, telemedicine, CRM, hospitalization and interoperability platform.",
    version="0.4.0",
    lifespan=lifespan,
)


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)

app.mount("/storage", StaticFiles(directory=settings.file_storage_path, check_dir=False), name="storage")

app.include_router(system_router.router)
app.include_router(auth_router.router)
app.include_router(patients_router.router)
app.include_router(clinical_router.router)
app.include_router(imaging_router.router)
app.include_router(billing_router.router)
app.include_router(crm_router.router)
app.include_router(hospitalization_router.router)
app.include_router(terminology_router.router)
app.include_router(reports_router.router)
app.include_router(admin_router.router)
```

- [ ] **Step 3: Eliminar `backend/app/security.py` viejo**

```bash
rm backend/app/security.py
```

(Las pruebas no deben referenciar `app.security` como modulo, sino `app.security.passwords` etc.)

- [ ] **Step 4: Suite completa**

```bash
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_full.db" pytest -v
```

Expected: TODO en verde. Si algun test heredado (test_api.py) falla por falta de auth, se reemplaza en Task 32.

- [ ] **Step 5: Commit**

```bash
git add backend/app/main.py
git rm backend/app/security.py
git commit -m "refactor(main): bootstrap-only main.py with lifespan, all routes via routers"
```

---

# Phase 5 — Frontend

## Task 28: `apiClient.ts` con cookie + refresh transparente

**Files:**
- Modify: `frontend/src/apiClient.ts`

- [ ] **Step 1: Reemplazar contenido completo de `frontend/src/apiClient.ts`**

```typescript
export const LOCAL_API_BASE_URL = "http://127.0.0.1:8000";

export type ApiHealthResult = { ok: boolean; baseUrl: string; message: string };
type ApiFetchOptions = RequestInit & { authenticated?: boolean };

function normalizeBaseUrl(baseUrl: string) {
  return baseUrl.trim().replace(/\/$/, "");
}

export function getStoredApiBaseUrl() {
  return localStorage.getItem("delmatApiBaseUrl") ?? "";
}
export function setStoredApiBaseUrl(baseUrl: string) {
  localStorage.setItem("delmatApiBaseUrl", normalizeBaseUrl(baseUrl));
}
export function clearStoredApiBaseUrl() {
  localStorage.removeItem("delmatApiBaseUrl");
}

export function resolveApiBaseUrl(): string {
  const stored = getStoredApiBaseUrl();
  if (stored) return stored;
  if (import.meta.env.VITE_API_URL) return normalizeBaseUrl(String(import.meta.env.VITE_API_URL));
  if (typeof window !== "undefined" && ["localhost", "127.0.0.1", "::1"].includes(window.location.hostname)) {
    return LOCAL_API_BASE_URL;
  }
  return "";
}

export function apiAssetUrl(url?: string | null) {
  if (!url) return "";
  if (/^https?:\/\//i.test(url)) return url;
  const base = normalizeBaseUrl(resolveApiBaseUrl());
  return `${base}${url.startsWith("/") ? url : `/${url}`}`;
}

function getAccessToken(): string | null {
  return localStorage.getItem("delmatAccessToken");
}
function setAccessToken(token: string) {
  localStorage.setItem("delmatAccessToken", token);
}
function clearAccessToken() {
  localStorage.removeItem("delmatAccessToken");
}

let refreshInFlight: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    const base = normalizeBaseUrl(resolveApiBaseUrl());
    try {
      const response = await fetch(`${base}/api/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
      });
      if (!response.ok) return false;
      const body = await response.json();
      if (typeof body.access_token === "string") {
        setAccessToken(body.access_token);
        return true;
      }
      return false;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

export async function apiFetch(path: string, options: ApiFetchOptions = {}): Promise<Response> {
  const base = normalizeBaseUrl(resolveApiBaseUrl());
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...((options.headers as Record<string, string> | undefined) ?? {}),
  };
  const token = getAccessToken();
  if (token && !headers.Authorization) headers.Authorization = `Bearer ${token}`;

  const fetchOptions: RequestInit = { ...options, headers, credentials: "include" };
  let response = await fetch(`${base}${normalizedPath}`, fetchOptions);

  if (response.status === 401 && options.authenticated !== false && token) {
    const refreshed = await tryRefresh();
    if (refreshed) {
      const newToken = getAccessToken();
      if (newToken) headers.Authorization = `Bearer ${newToken}`;
      response = await fetch(`${base}${normalizedPath}`, { ...fetchOptions, headers });
    } else {
      clearAccessToken();
      window.dispatchEvent(new CustomEvent("delmat:logout"));
    }
  }
  return response;
}

export async function requireOk(response: Response, fallback: string) {
  if (response.ok) return;
  let detail = fallback;
  try {
    const payload = await response.json();
    detail = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail ?? payload);
  } catch {
    detail = response.statusText || fallback;
  }
  throw new Error(detail);
}

export async function loginRequest(email: string, password: string) {
  const response = await fetch(`${normalizeBaseUrl(resolveApiBaseUrl())}/api/auth/login`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || "No se pudo iniciar sesion.");
  }
  const body = await response.json();
  setAccessToken(body.access_token);
  return body;
}

export async function logoutRequest() {
  try {
    await fetch(`${normalizeBaseUrl(resolveApiBaseUrl())}/api/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  } finally {
    clearAccessToken();
  }
}

export async function checkApiHealth(baseUrl = resolveApiBaseUrl()): Promise<ApiHealthResult> {
  const normalizedBase = normalizeBaseUrl(baseUrl);
  try {
    const response = await fetch(`${normalizedBase}/health`, { credentials: "omit" });
    if (!response.ok) return { ok: false, baseUrl: normalizedBase, message: `HTTP ${response.status}` };
    const payload = await response.json().catch(() => ({}));
    return { ok: payload.status === "ok", baseUrl: normalizedBase, message: "API saludable" };
  } catch (error) {
    return { ok: false, baseUrl: normalizedBase, message: error instanceof Error ? error.message : "API no alcanzable" };
  }
}

export async function validateAndStoreApiBaseUrl(baseUrl: string): Promise<ApiHealthResult> {
  const result = await checkApiHealth(baseUrl);
  if (result.ok) setStoredApiBaseUrl(result.baseUrl);
  return result;
}
```

- [ ] **Step 2: Verificar typecheck**

```bash
cd frontend
npm run lint
```

Expected: `0 errors`. Si hay errores por uso de `DEFAULT_API_BASE_URL` y `getApiBaseCandidates` que ya no se exportan, los apunta el typechecker — son consumidos en `App.tsx` y se arreglan en Task 29.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/apiClient.ts
git commit -m "refactor(api): single-URL apiClient with credentials + transparent refresh"
```

---

## Task 29: `App.tsx` — flujo de login, AuthContext, listener logout

**Files:**
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Localizar el formulario de login actual**

```bash
grep -n "auth/login\|setLoginError\|handleLogin\|access_token" frontend/src/App.tsx | head -20
```

(Toma nota de las lineas; el codigo cambia segun la implementacion existente.)

- [ ] **Step 2: Sustituir el handler de login**

Buscar la funcion que llama `POST /api/auth/login` y reemplazar el cuerpo por:

```typescript
import { loginRequest, logoutRequest } from "./apiClient";

async function handleLogin(email: string, password: string) {
  try {
    const body = await loginRequest(email, password);
    setCurrentUser({
      id: body.user.id,
      email: body.user.email,
      fullName: body.user.full_name,
      roleTitle: body.user.role_title,
      effectivePermissions: body.user.permissions ?? [],
    });
    setLoginError(null);
  } catch (error) {
    setLoginError(error instanceof Error ? error.message : "Error al iniciar sesion.");
  }
}
```

- [ ] **Step 3: Listener global de logout**

En el `useEffect` raiz de la app (donde se carga el currentUser), agregar:

```typescript
useEffect(() => {
  function onForcedLogout() {
    setCurrentUser(null);
  }
  window.addEventListener("delmat:logout", onForcedLogout);
  return () => window.removeEventListener("delmat:logout", onForcedLogout);
}, []);
```

- [ ] **Step 4: Boton de logout llama `logoutRequest`**

Buscar el handler de "cerrar sesion" y reemplazar el cuerpo por:

```typescript
async function handleLogout() {
  await logoutRequest();
  setCurrentUser(null);
}
```

- [ ] **Step 5: Filtrar el menu lateral por permisos**

Buscar el array que define el menu (algo como `navItems` o similar). Cada item debe tener un `permission` string. En el render del menu:

```tsx
{navItems
  .filter((item) => !item.permission || currentUser?.effectivePermissions?.includes(item.permission))
  .map((item) => /* render */)}
```

- [ ] **Step 6: Typecheck**

```bash
cd frontend
npm run lint
```

Expected: `0 errors`.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/App.tsx
git commit -m "feat(frontend): login via /api/auth, logout, menu filtered by permissions"
```

---

# Phase 6 — Deployment hardening

## Task 30: `docker-compose.yml` con secretos obligatorios

**Files:**
- Modify: `docker-compose.yml`
- Modify: `.env.example`

- [ ] **Step 1: Editar `docker-compose.yml`**

Reemplazar las lineas con defaults inseguros:

```yaml
  db:
    environment:
      POSTGRES_USER: ${POSTGRES_USER:?POSTGRES_USER es obligatorio}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?POSTGRES_PASSWORD es obligatorio}
      POSTGRES_DB: ${POSTGRES_DB:-med_system}
```

En la seccion `orthanc`:

```yaml
      ORTHANC_USERNAME: ${ORTHANC_USERNAME:?ORTHANC_USERNAME es obligatorio}
      ORTHANC_PASSWORD: ${ORTHANC_PASSWORD:?ORTHANC_PASSWORD es obligatorio}
      ORTHANC__REGISTERED_USERS: '{"${ORTHANC_USERNAME}":"${ORTHANC_PASSWORD}"}'
```

En `backend`:

```yaml
      DATABASE_URL: postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB:-med_system}
      JWT_SECRET: ${JWT_SECRET:?JWT_SECRET es obligatorio (use scripts/gen-secrets.py)}
      ALLOWED_ORIGINS: ${ALLOWED_ORIGINS:-["http://localhost:5173"]}
      DELMAT_ENV: ${DELMAT_ENV:-development}
```

- [ ] **Step 2: Editar `.env.example`**

Reemplazar contenido por:

```
# Copiar este archivo a .env y completar con valores reales.
# Generar JWT_SECRET y passwords seguros con: python scripts/gen-secrets.py

DELMAT_ENV=development

POSTGRES_USER=
POSTGRES_PASSWORD=
POSTGRES_DB=med_system

DATABASE_URL=postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:5432/${POSTGRES_DB}
REDIS_URL=redis://localhost:6379/0
FILE_STORAGE_PATH=./backend/storage

JWT_SECRET=
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=7
COOKIE_SECURE=false
COOKIE_SAMESITE=lax

ALLOWED_ORIGINS=["http://localhost:5173"]

ORTHANC_URL=http://localhost:8042
ORTHANC_USERNAME=
ORTHANC_PASSWORD=
ORTHANC_VIEWER_PATH=/app/explorer.html#study?uuid=

MEDGEMMA_ENDPOINT=http://localhost:8010/analyze
AI_GATEWAY_MODE=mock_safe
MEDGEMMA_MODEL_VERSION=demo-adapter

KEYCLOAK_ISSUER=http://localhost:8080/realms/delmat
KEYCLOAK_CLIENT_ID=delmat-web

GOOGLE_CALENDAR_CLIENT_ID=
GOOGLE_CALENDAR_CLIENT_SECRET=
GOOGLE_CALENDAR_REDIRECT_URI=

SENTRY_DSN=
```

- [ ] **Step 3: Commit**

```bash
git add docker-compose.yml .env.example
git commit -m "chore(infra): mandatory secrets via \${VAR:?} and sanitized .env.example"
```

---

## Task 31: Script `scripts/gen-secrets.py`

**Files:**
- Create: `scripts/gen-secrets.py`

- [ ] **Step 1: Crear el script**

```python
#!/usr/bin/env python3
"""Genera valores aleatorios seguros para JWT_SECRET, POSTGRES_PASSWORD, ORTHANC_PASSWORD."""

import secrets
import string
import sys


def random_secret(length: int = 48) -> str:
    return secrets.token_urlsafe(length)


def random_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "-_"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def main():
    lines = [
        "# Pega estos valores en tu .env. NUNCA los commitees al repo.",
        f"JWT_SECRET={random_secret(48)}",
        f"POSTGRES_USER=delmat_app",
        f"POSTGRES_PASSWORD={random_password(24)}",
        f"ORTHANC_USERNAME=delmat_orthanc",
        f"ORTHANC_PASSWORD={random_password(24)}",
    ]
    print("\n".join(lines))


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Probar**

```bash
python scripts/gen-secrets.py
```

Expected: salida con `JWT_SECRET=...`, `POSTGRES_PASSWORD=...`, etc.

- [ ] **Step 3: Commit**

```bash
git add scripts/gen-secrets.py
git commit -m "chore(infra): scripts/gen-secrets.py for secure local setup"
```

---

# Phase 7 — Tests cross-cutting y docs

## Task 32: Reorganizar tests heredados

**Files:**
- Modify: `backend/tests/test_api.py` (split o delete)
- Create: `backend/tests/conftest.py`

- [ ] **Step 1: Crear `backend/tests/conftest.py` con fixtures comunes**

```python
import os
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", "x" * 48)
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_med_system_master.db")
os.environ.setdefault("ALLOWED_ORIGINS", '["http://localhost:5173"]')


@pytest.fixture(scope="session")
def app_module():
    from app.database import Base, engine, SessionLocal
    from app.seed import ensure_demo_data
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()
    from app.main import app
    return app


@pytest.fixture()
def client(app_module):
    return TestClient(app_module)


@pytest.fixture()
def doctor_token(client):
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture()
def doctor_headers(doctor_token):
    return {"Authorization": f"Bearer {doctor_token}"}
```

- [ ] **Step 2: Migrar tests de `test_api.py`**

Los tests originales `test_api.py` que prueban endpoints concretos quedan obsoletos por los `test_*_secured.py` ya creados. Eliminar `test_api.py`:

```bash
git rm backend/tests/test_api.py
```

- [ ] **Step 3: Tests RBAC y multi-org**

Crear `backend/tests/test_rbac.py`:

```python
def test_recepcionista_cannot_admin_users(client):
    # Crear usuario recepcionista via doctor (admin_clinica).
    admin_login = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    admin_token = admin_login.json()["access_token"]
    headers_admin = {"Authorization": f"Bearer {admin_token}"}

    create = client.post("/api/users", json={
        "organization_id": 1, "branch_id": 1,
        "email": "recep-test@delmat.local", "password": "Recep2026!",
        "full_name": "Recep Test", "role_title": "Recepcion",
    }, headers=headers_admin)
    assert create.status_code == 200
    user_id = create.json()["id"]

    roles = client.get("/api/roles", headers=headers_admin).json()
    recep_role = next(r for r in roles if r["name"] == "recepcion")
    client.put(f"/api/users/{user_id}/roles", json={"role_ids": [recep_role["id"]], "branch_id": 1}, headers=headers_admin)

    recep_login = client.post("/api/auth/login", json={"email": "recep-test@delmat.local", "password": "Recep2026!"})
    recep_token = recep_login.json()["access_token"]
    headers_recep = {"Authorization": f"Bearer {recep_token}"}

    assert client.get("/api/patients", headers=headers_recep).status_code == 200
    assert client.get("/api/users", headers=headers_recep).status_code == 403
    assert client.get("/api/audit-logs", headers=headers_recep).status_code == 403
```

Crear `backend/tests/test_multi_org.py`:

```python
def test_user_cannot_read_other_org_patients(client):
    # Crear org 2, una branch en org 2, un user de org 2.
    admin_login = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    admin_token = admin_login.json()["access_token"]
    headers_admin = {"Authorization": f"Bearer {admin_token}"}

    # NOTA: Crear /api/organizations y /api/branches requiere super_admin.
    # Para el test, insertar manualmente via DB (fixture).
    from app.database import SessionLocal
    from app.models import Organization, ClinicBranch, User, Role, UserRole
    from app.security.passwords import hash_password
    db = SessionLocal()
    try:
        org2 = Organization(name="Otra Clinica", is_active=True)
        db.add(org2); db.flush()
        branch2 = ClinicBranch(organization_id=org2.id, name="Sede 2 principal", is_active=True)
        db.add(branch2); db.flush()
        user2 = User(organization_id=org2.id, branch_id=branch2.id,
                     email="medico2@otra.local", hashed_password=hash_password("Otra2026!"),
                     full_name="Medico 2", role_title="Medico", is_active=True)
        db.add(user2); db.flush()
        medico_role = db.query(Role).filter(Role.name == "medico").first()
        db.add(UserRole(user_id=user2.id, role_id=medico_role.id, branch_id=branch2.id))
        db.commit()
    finally:
        db.close()

    login2 = client.post("/api/auth/login", json={"email": "medico2@otra.local", "password": "Otra2026!"})
    headers2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}

    org1_patients = client.get("/api/patients", headers=headers_admin).json()
    if org1_patients:
        patient_id = org1_patients[0]["id"]
        response = client.get(f"/api/patients/{patient_id}", headers=headers2)
        assert response.status_code in (403, 404)
```

- [ ] **Step 4: Suite completa**

```bash
rm -f test_med_system_master.db
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_med_system_master.db" pytest -v
```

Expected: todo verde.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/conftest.py backend/tests/test_rbac.py backend/tests/test_multi_org.py
git rm backend/tests/test_api.py
git commit -m "test(security): conftest, RBAC matrix, cross-tenant isolation"
```

---

## Task 33: Documentacion `docs/SECURITY.md` y actualizar `README.md`

**Files:**
- Create: `docs/SECURITY.md`
- Modify: `README.md`

- [ ] **Step 1: Crear `docs/SECURITY.md`**

```markdown
# Seguridad — Clinica DelMat (F1)

## Variables de entorno obligatorias

| Variable | Donde | Valor |
|---|---|---|
| `JWT_SECRET` | backend | string aleatorio >= 32 caracteres; generar con `python scripts/gen-secrets.py` |
| `DATABASE_URL` | backend | `postgresql://user:pass@host:5432/dbname` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | docker-compose | obligatorios (sin defaults) |
| `ORTHANC_USERNAME`, `ORTHANC_PASSWORD` | docker-compose | obligatorios |
| `ALLOWED_ORIGINS` | backend | JSON array de origenes permitidos para CORS, e.g. `["http://localhost:5173"]` |
| `DELMAT_ENV` | backend | `development` o `production`; en produccion `JWT_SECRET` debe ser fuerte y `allowed_origins` no puede contener `*` |

## Generar secretos

```bash
python scripts/gen-secrets.py >> .env
# Editar .env y completar manualmente Orthanc, Google, Sentry segun necesidad.
```

## Modelo de autenticacion

- POST /api/auth/login devuelve `access_token` (JWT, 15min) y setea cookie httpOnly `delmat_refresh` (7d).
- El frontend usa `Authorization: Bearer <access>`.
- Si access expira, el frontend hace POST /api/auth/refresh con la cookie (transparente).
- Logout: POST /api/auth/logout invalida el refresh y borra la cookie.

## RBAC

- Permisos sembrados en `seed.py` (~36 codigos).
- Roles base: `super_admin`, `admin_clinica`, `medico`, `enfermero`, `recepcion`, `auditor`.
- Para asignar roles desde la UI: pantalla `Administracion > Usuarios > Roles`.

## Aislamiento multi-clinica

- `organization_id` se deriva del JWT en cada request.
- Solo el rol `super_admin` puede pasar `?organization_id=N` para acceder a otra organizacion.

## Lockout

- 5 intentos/minuto por IP (slowapi).
- 10 fallos de contrasena por email en 60 minutos -> bloqueo suave de 15 minutos.
- super_admin no es sujeto a lockout (para evitar DOS de cuenta administrativa).

## Recuperar acceso si te bloqueas

- Borrar los registros recientes de `auth_attempts` para tu email (consulta directa a Postgres).
- O esperar 15 minutos.

## Roadmap post-F1

- 2FA TOTP obligatorio para roles administrativos
- Encriptacion at-rest de PII
- Cadena de hash en `audit_logs`
- Secrets manager externo (Vault/AWS Secrets Manager)
```

- [ ] **Step 2: Actualizar `README.md`**

En `README.md`, despues de la seccion "Notas de seguridad", reemplazar el contenido por:

```markdown
## Notas de seguridad

- Toda la API esta protegida con JWT obligatorio salvo `/health`, `/`, `/docs`, `/openapi.json`, `/redoc` y `/api/auth/*`.
- Autorizacion granular por `permission_code` (RBAC).
- `organization_id` derivado del JWT con aislamiento entre clinicas.
- Login con rate-limit y lockout suave; auditoria en `auth_attempts`.
- Configuracion y rotacion de secretos: ver [docs/SECURITY.md](docs/SECURITY.md).
- Genere secretos locales con `python scripts/gen-secrets.py`.
```

- [ ] **Step 3: Commit**

```bash
git add docs/SECURITY.md README.md
git commit -m "docs(security): SECURITY.md guide and README update"
```

---

# Phase 8 — Cierre

## Task 34: Verificacion final

- [ ] **Step 1: Ejecutar suite completa en SQLite**

```bash
cd backend
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" DATABASE_URL="sqlite:///./test_final.db" pytest -v
```

Expected: TODO verde.

- [ ] **Step 2: Typecheck frontend**

```bash
cd frontend
npm run lint
```

Expected: `0 errors`.

- [ ] **Step 3: Arrancar la app y verificar manualmente el flujo**

En una terminal:

```bash
cd backend
JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" \
DATABASE_URL="sqlite:///./delmat_runtime.db" \
ALLOWED_ORIGINS='["http://localhost:5173"]' \
uvicorn app.main:app --reload --port 8000
```

En otra:

```bash
cd frontend
npm run dev
```

Manualmente:

1. Visitar http://localhost:5173 y verificar que `GET /api/patients` sin auth retorna 401.
2. Hacer login con `doctor@delmat.local` / `Demo2026!`.
3. Verificar que la UI muestra solo el menu correspondiente a los permisos.
4. Esperar 15 min o ajustar `ACCESS_TOKEN_MINUTES=1` para forzar refresh y verificar que la app sigue funcionando.
5. Logout. Verificar que se requiere login otra vez.
6. Intentar `curl -X GET http://localhost:8000/api/patients` y confirmar 401.

- [ ] **Step 4: Confirmar criterios de aceptacion del spec §13**

Revisar la lista del spec uno por uno. Si alguno falla, agregar task remedial.

- [ ] **Step 5: Commit final si hay ajustes**

```bash
git add -A
git commit -m "chore: F1 final fixes from acceptance checklist"
```

---

# Self-Review

Revisar el spec contra este plan:

1. **Cobertura del spec:**
   - §4.1 Estructura archivos → Tasks 4-12 (security/), 13-24 (routers/), 25-27 (clean main).
   - §4.2 Flujo auth → Tasks 13-14.
   - §4.3 Deps → Task 10.
   - §4.4 Seed permisos/roles → Task 11.
   - §4.5 Mapeo endpoint→permiso → Tasks 16-24.
   - §5 config.py → Task 2.
   - §6 Modelo nuevo → Tasks 6-7.
   - §7 Frontend → Tasks 28-29.
   - §8 CORS + validation → Tasks 25-26.
   - §9 Login hardening → Tasks 12-13.
   - §10 Tests → Tasks 13-24 (smoke por dominio) + Task 32 (RBAC + multi-org + reorg).
   - §11 Orden migracion → coincide.
   - §12 Riesgos → mitigados en Tasks 13 (atomic auth swap), 30 (cookie por env).
   - §13 Criterios de aceptacion → Task 34.

2. **Placeholder scan:** Algunos pasos de Tasks 18-23 abrevian el patron de Task 16 (`Patron + tests + commit`) — eso es intencional para no duplicar codigo del mismo patron. Cada task tiene los archivos, permisos y mensaje de commit.

3. **Consistencia de tipos/nombres:**
   - `delmat_refresh` cookie usado consistente en routers/auth.py y apiClient.ts.
   - `permission_codes_hash` solo en JWT, no consumido aun (queda como deuda para revocacion masiva).
   - `_PROTECTED_FIELDS` en crud.py vs lista negra documentada en spec §8: coherentes (`id`, `organization_id`, `created_at`, `deleted_at`, `hashed_password`).

4. **Ambiguedad:** Task 16 incluye lista negra en `crud.update_record` (no Task 25 como pude sugerir el spec). Mejor asi porque el patch de patients lo necesita inmediatamente.

**Self-review aprobado — plan listo para ejecucion.**
