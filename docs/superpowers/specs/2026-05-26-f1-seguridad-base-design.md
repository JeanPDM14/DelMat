# F1 — Seguridad base del backend Clinica DelMat

- Fecha: 2026-05-26
- Estado: aprobado (pendiente de revision final del usuario)
- Autor: brainstorm Claude + jean pierre
- Worktree: `claude/fervent-saha-cccc54`

## 1. Contexto y problema

La plataforma Clinica DelMat expone una API FastAPI con ~95 endpoints clinicos, administrativos y de imagenes medicas. Una auditoria inicial detecto que:

- Ninguno de los endpoints (salvo `POST /api/auth/login` y `GET /health`) requiere autenticacion ni autorizacion: cualquiera con acceso de red puede leer, crear y modificar pacientes, historias clinicas, recetas, estudios IA, usuarios, roles, ajustes y exportar reportes.
- `JWT_SECRET` tiene default `"change-me-in-production"`. La validacion fail-fast solo aplica si `DELMAT_ENV=production`.
- CORS combina lista blanca con `"*"` y `allow_credentials=True`, lo que en la practica deja la API abierta a cualquier origen (y rompe el contrato CORS con credenciales).
- `docker-compose.yml`, `.env.example` y `database.py` contienen credenciales por defecto (`adminpassword`, `delmat-orthanc-change-me`, `change-me-in-production`).
- `PATCH /api/appointments/{id}` acepta `payload: dict` crudo: cualquier campo puede ser sobreescrito (incluido `organization_id`, `deleted_at`).
- `organization_id` viaja como query param con `default=1` en multitud de endpoints: un usuario puede leer o escribir datos de otra organizacion solo cambiando el query.
- Login carece de rate limit y registro de intentos. Brute force es trivial.
- No hay refresh tokens; el access token vive 8h. Si una sesion es comprometida no se puede revocar.

Para un sistema medico esto es violacion directa de HIPAA, Ley 29733 (Peru) y GDPR. F1 cierra el agujero antes que cualquier otra mejora.

## 2. Objetivo de F1

Dejar la API protegida con:

1. Autenticacion JWT obligatoria en todos los endpoints salvo una lista pequeña y explicita de publicos.
2. Autorizacion RBAC por permiso (permission_code) usando el modelo `Permission`/`Role`/`UserRole` ya existente.
3. Aislamiento multi-clinica derivado del JWT, con override solo para rol `super_admin`.
4. Secretos fuera del repo, con validacion fail-fast.
5. CORS estricto.
6. Refresh tokens en cookie httpOnly + access tokens de corta vida.
7. Rate limit y audit de intentos de login con lockout suave.
8. Validacion de payloads y lista blanca de campos editables.
9. Tests automatizados que protejan estas garantias.

No esta en alcance de F1: 2FA TOTP, encriptacion at-rest de PII, cadena de hash en auditoria, secrets manager externo, refactor del frontend en sus 4754 lineas de `App.tsx`. Esos van en fases posteriores.

## 3. Decisiones aprobadas

| Decision | Valor |
|---|---|
| Profundidad | Robusto (B) — ~2-3 dias |
| Compatibilidad | Romper si hace falta (un solo consumidor: frontend propio) |
| Modelo multi-org | JWT con override explicito solo para super_admin |
| Granularidad RBAC | Por permiso (permission_code) |
| Secretos | `.env` local (gitignored) + docker secrets via `${VAR:?}` |
| Estrategia de tokens | Access 15min en respuesta + Refresh 7d en cookie httpOnly+Secure+SameSite=Lax |
| Login hardening | Rate limit 5/min por IP (slowapi) + lockout suave por email (10 fallos `bad_password` en 60min -> 15min pausa, no permanente) + audit en `AuthAttempt` |
| Enfoque tecnico | A — migrar `main.py` a routers por dominio en `app/routers/*` |

## 4. Arquitectura

### 4.1 Estructura de archivos resultante

```
backend/app/
  __init__.py
  main.py                  # solo bootstrap: crea FastAPI, monta routers, lifespan
  config.py                # NUEVO - pydantic-settings
  database.py              # ya existe
  models.py                # + RefreshToken, AuthAttempt
  schemas.py               # + AppointmentUpdate, LoginResponse v2, RefreshTokenResponse, MeResponse (split en submodulos por dominio NO esta en F1)
  security/                # NUEVO paquete
    __init__.py
    passwords.py           # hash_password, verify_password (movido)
    tokens.py              # create_access_token, decode_access_token, issue_refresh_token, rotate_refresh_token, revoke_refresh_token
    deps.py                # get_current_user, require_permission, require_super_admin, org_scope
    rate_limit.py          # slowapi limiter + helpers
    rbac.py                # carga effective_permissions con cache por request
  routers/                 # NUEVO
    __init__.py
    auth.py                # /api/auth/login, /refresh, /logout, /me
    system.py              # /, /health, /api/system/diagnostics, /api/integrations/readiness
    patients.py
    clinical.py
    imaging.py
    billing.py
    admin.py               # users, roles, permissions, settings, integrations, ai-runtime, audit
    crm.py
    hospitalization.py
    terminology.py
    reports.py
  clinical_services.py
  imaging_services.py
  settings_services.py
  crud.py
  seed.py
```

### 4.2 Flujo de autenticacion

```
Cliente                                Backend
   |
   |-- POST /api/auth/login {email, password}
   |        ----> slowapi 5/min IP, manual 10/h email
   |             AuthAttempt registra (email, ip, success, reason)
   |             Si lockout activo --> 429 "demasiados intentos"
   |             verify_password(bcrypt)
   |             Si OK: emite access_token (JWT 15min) + refresh_token (UUID, hash en BD, 7d)
   |        <---- 200 {access_token, expires_in, user, permissions}
   |             Set-Cookie: delmat_refresh=...; HttpOnly; Secure; SameSite=Lax; Path=/api/auth
   |
   |-- GET /api/patients
   |        Authorization: Bearer <access>
   |        ----> get_current_user decodifica, valida exp, busca User
   |             rbac.load_permissions a request.state.permissions
   |             require_permission("patients:read") consulta state
   |             query con organization_id derivado del token
   |        <---- 200 [...]
   |
   |-- 401 si access expira
   |-- POST /api/auth/refresh (cookie automatica)
   |        ----> verifica hash en BD, no expirado, no revocado
   |             rota: nuevo refresh + nuevo access
   |        <---- 200 {access_token, expires_in}
   |             Set-Cookie: nuevo refresh
   |
   |-- POST /api/auth/logout
   |        ----> marca refresh_token.revoked_at, elimina cookie
   |        <---- 204
```

### 4.3 Dependencias clave (firmas)

`backend/app/security/deps.py`:

```python
def get_current_user(authorization: str = Header(default=None),
                    db: Session = Depends(get_db)) -> User:
    """Decodifica JWT, valida exp, carga User. 401 si algo no cuadra."""

def require_permission(code: str):
    """Devuelve una dep. 403 si user no tiene `code` en effective_permissions."""

def require_super_admin(current_user: User = Depends(get_current_user)) -> User:
    """403 si user no tiene rol `super_admin`."""

def org_scope(current_user: User = Depends(get_current_user),
              organization_id: int | None = Query(default=None)) -> int:
    """
    Devuelve organization_id efectivo.
    - Si user es super_admin y paso ?organization_id, lo usa.
    - Si no, usa current_user.organization_id e ignora el query.
    """
```

`backend/app/security/rbac.py`:

```python
def load_effective_permissions(db: Session, user: User) -> set[str]:
    """Junta permisos de todos los roles asignados al user. Cache por request via state."""
```

`backend/app/security/tokens.py`:

```python
def create_access_token(user: User, permissions: set[str]) -> tuple[str, datetime]:
    """JWT 15min. Claims: sub, organization_id, role_codes, permission_codes_hash, iat, exp."""

def decode_access_token(token: str) -> dict:
    """Valida firma y exp. Lanza HTTPException(401) si falla."""

def issue_refresh_token(db: Session, user: User, request: Request) -> tuple[str, RefreshToken]:
    """Crea UUID, guarda hash, devuelve token plano para cookie."""

def rotate_refresh_token(db: Session, token: str, request: Request) -> tuple[User, str, RefreshToken]:
    """Verifica, revoca el viejo, emite nuevo. 401 si invalido."""

def revoke_refresh_token(db: Session, token: str) -> None:
    """Logout."""
```

### 4.4 Sembrado de permisos y roles base

`backend/app/seed.py` extendido (idempotente con `upsert_by_code`):

Permisos base (~38 codigos):

```
patients:read, patients:write, patients:delete
clinical:read, clinical:write, clinical:delete
imaging:read, imaging:write, imaging:upload, imaging:ai_request, imaging:ai_review
billing:read, billing:write, billing:cash_session, billing:print
inventory:read, inventory:write
crm:read, crm:write
hospitalization:read, hospitalization:write, hospitalization:discharge
terminology:read, terminology:write, terminology:import
cdss:evaluate
reports:read, reports:export
admin:users, admin:roles, admin:permissions
admin:settings, admin:integrations, admin:ai_runtime
admin:audit_read
super_admin:override_org
```

Roles base (idempotentes por `name`):

| Rol | Permisos |
|---|---|
| super_admin | todos + super_admin:override_org |
| admin_clinica | todos salvo super_admin:override_org |
| medico | patients:read/write, clinical:read/write, imaging:read/write/upload/ai_request/ai_review, cdss:evaluate, terminology:read, reports:read |
| enfermero | patients:read, clinical:read, hospitalization:read/write, terminology:read |
| recepcion | patients:read/write, clinical:read (basico), billing:read/write/cash_session/print, crm:read/write |
| auditor | *:read y reports:read/export y admin:audit_read |

`doctor@delmat.local` arranca con rol `medico` + `admin_clinica` (mantenemos su rol actual para no romper la demo).

### 4.5 Routers y mapeo de permisos

Resumen del mapeo endpoint -> permission_code (no exhaustivo, lista completa en plan de implementacion):

| Endpoint | Permiso |
|---|---|
| GET /api/patients, /api/patients/{id}, /api/patients/{id}/summary | patients:read |
| POST/PATCH /api/patients, /api/patients/{id}/photo | patients:write |
| DELETE /api/patients/{id} | patients:delete |
| GET /api/consultations, /api/clinical-notes, /api/vital-signs, /api/medical-histories, /api/diagnoses | clinical:read |
| POST /api/clinical-encounters, /api/consultations, /api/clinical-notes, /api/vital-signs | clinical:write |
| GET /api/imaging/studies, /api/imaging/ai-analyses, /api/diagnostic-reports, /api/fhir/* | imaging:read |
| POST /api/imaging/studies, /api/imaging/studies/upload | imaging:upload |
| POST /api/imaging/orthanc/sync, /api/imaging/studies/{id}/analyze | imaging:ai_request |
| POST /api/imaging/ai-analyses/{id}/review | imaging:ai_review |
| GET /api/invoices, /api/payments, /api/cash-sessions, /api/products-services, /api/inventory | billing:read |
| POST /api/invoices, /api/payments, /api/cash-sessions, /api/products-services | billing:write |
| GET/POST /api/users, /api/users/{id}, /api/users/{id}/roles, /api/users/{id}/password | admin:users |
| GET/POST/PATCH /api/roles, /api/roles/{id}/permissions, /api/permissions | admin:roles |
| GET/PATCH /api/settings, /api/settings/logo, /api/settings/google-calendar/* | admin:settings |
| POST /api/cdss/evaluate-prescription | cdss:evaluate |
| POST /api/terminology/concepts/import-csv, /api/terminology/concepts/import-url | terminology:import |
| GET /api/audit-logs | admin:audit_read |
| GET /api/reports/overview | reports:read |
| POST /api/reports/export | reports:export |

Endpoints publicos (sin auth):

- `GET /` y `GET /health`
- `POST /api/auth/login`, `POST /api/auth/refresh`, `POST /api/auth/logout`
- `GET /docs`, `GET /openapi.json`, `GET /redoc`
- Static `/storage/*` (servira archivos referenciados desde HCE; queda con HEAD y rate basico, ver §8 riesgos)

## 5. Configuracion (`config.py`)

```python
from pydantic import Field, field_validator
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

    # Rate limit por IP (slowapi) y lockout suave por email son dos mecanismos:
    # - rate_limit_login_ip: corta brute-force ruidoso desde la misma IP.
    # - lockout: cuenta fallos `bad_password` por email en `window` y aplica `cooldown`.
    rate_limit_login_ip: str = "5/minute"
    lockout_consecutive_failures: int = 10
    lockout_window_minutes: int = 60
    lockout_cooldown_minutes: int = 15

    orthanc_url: str | None = None
    orthanc_username: str | None = None
    orthanc_password: str | None = None
    medgemma_endpoint: str | None = None
    ai_gateway_mode: str = "mock_safe"

    @field_validator("jwt_secret")
    @classmethod
    def secret_is_strong(cls, value: str) -> str:
        if value.strip() in {"", "change-me-in-production"}:
            raise ValueError("JWT_SECRET es obligatorio y no puede ser el valor de ejemplo.")
        if len(value) < 32:
            raise ValueError("JWT_SECRET debe tener al menos 32 caracteres.")
        return value

    @field_validator("allowed_origins")
    @classmethod
    def no_wildcard_in_prod(cls, value, info):
        env = info.data.get("delmat_env", "development")
        if env in {"production", "prod"} and "*" in value:
            raise ValueError("allowed_origins='*' no permitido en produccion.")
        return value

settings = Settings()
```

`get_settings()` se usa como Depends donde haga falta, pero `settings` global esta bien para variables al arranque.

## 6. Modelo de datos nuevo

Migracion Alembic `20260526_0006_security_hardening.py`:

```python
op.create_table(
    "refresh_tokens",
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("token_hash", sa.String(128), unique=True, nullable=False),
    sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("user_agent", sa.String(255), nullable=True),
    sa.Column("ip_address", sa.String(64), nullable=True),
)
op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])

op.create_table(
    "auth_attempts",
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("email", sa.String(255), index=True, nullable=False),
    sa.Column("ip_address", sa.String(64), index=True),
    sa.Column("success", sa.Boolean, nullable=False, server_default=sa.text("false")),
    sa.Column("reason", sa.String(64), nullable=False),
    sa.Column("user_agent", sa.String(255), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False, index=True),
)
op.create_index("ix_auth_attempts_email_created_at", "auth_attempts", ["email", "created_at"])
```

Modelos SQLAlchemy en `models.py` con relaciones a `User`.

## 7. Cambios en frontend

Solo lo estrictamente necesario para que la app siga funcionando despues de F1. El refactor amplio de `App.tsx` es F3.

- `apiClient.ts`:
  - `apiFetch` agrega `credentials: "include"`.
  - Quitar `getApiBaseCandidates` y el fallback de multiples URLs. Resolver una sola: la guardada en UI o `VITE_API_URL` o `http://127.0.0.1:8000` si `browserIsLocal`.
  - Nueva funcion `authenticatedFetch(path, options)`: si recibe 401 con `code: "token_expired"` o sin body, intenta `POST /api/auth/refresh` (con lock module-level para que multiples requests simultaneos compartan el mismo refresh). Si refresh OK, reintenta original con nuevo access. Si refresh falla, dispara `window.dispatchEvent(new CustomEvent("delmat:logout"))` y borra access.
  - Nueva funcion `loginRequest(email, password)` y `logoutRequest()`.
- `App.tsx`:
  - Cambiar el login form para usar `loginRequest`.
  - Listener global `delmat:logout` que limpia estado y muestra login.
  - Reemplazar lecturas dispersas de `currentUser` por un contexto `AuthContext` minimo (mismo archivo, helper hook `useAuth()`).
  - El menu lateral filtra opciones por `permissions` que vienen del login response.

## 8. CORS y validacion de payloads

- Middleware CORS usa `settings.allowed_origins` (lista). `delmat_env=production` + `"*"` falla al arrancar.
- `methods` se limita a los reales usados: `GET, POST, PATCH, PUT, DELETE, OPTIONS`.
- `allow_headers` se limita a `Authorization, Content-Type, X-Requested-With`.
- `update_appointment` cambia a `payload: schemas.AppointmentUpdate`:

```python
class AppointmentUpdate(BaseModel):
    start_time: datetime | None = None
    end_time: datetime | None = None
    status: Literal["programada","confirmada","llego","en atencion","atendida","no asistio","cancelada"] | None = None
    type: Literal["presencial","teleconsulta"] | None = None
    room: str | None = None
    notes: str | None = None
    duration_minutes: int | None = None
    # NO incluye id, organization_id, branch_id, patient_id, deleted_at
```

- `crud.update_record` aplica lista negra: nunca escribe `id`, `organization_id` (salvo helper super_admin), `created_at`, `deleted_at`, `hashed_password`.

## 9. Login hardening detallado

- Decorador slowapi `@limiter.limit(settings.rate_limit_login_ip)` con `key_func` por IP cliente (respetando `X-Forwarded-For` si Cloudflare/Nginx esta delante, default `request.client.host`).
- Antes de bcrypt, query a `AuthAttempt` para `email` en los ultimos `lockout_window_minutes` con `reason="bad_password"`. Si `count >= lockout_consecutive_failures`, devolver 429 con `Retry-After: lockout_cooldown_minutes * 60` y body `{"detail": "Demasiados intentos. Vuelve a intentar en X minutos."}`.
- Cada intento escribe `AuthAttempt` con `reason in {"ok","bad_password","user_disabled","rate_limited","locked"}`. Solo `bad_password` cuenta hacia el lockout: asi un atacante que dispare rate-limit no puede DOS-lockear la cuenta de la victima.
- Excepcion: usuarios con rol `super_admin` no son sujetos a lockout suave (para que un admin pueda recuperar acceso si su propia cuenta es atacada).
- Job de limpieza (opcional, no bloquea F1): script o cron diario que borra `AuthAttempt` con mas de 30 dias.

## 10. Tests

`backend/tests/`:

```
conftest.py               # fixtures: db, client, auth_for(role), seed_demo
test_health.py
test_auth_login.py        # login OK, bad password, rate_limited, locked, ok despues de cooldown
test_auth_refresh.py      # refresh rota tokens, invalido revocado, sin cookie -> 401
test_auth_logout.py
test_rbac.py              # cada rol contra cada permiso (matrix test)
test_multi_org.py         # user org=1 no lee/escribe org=2, super_admin puede con ?organization_id=
test_cors.py              # origen no whitelisted -> CORS rechaza
test_validation.py        # update_appointment rechaza campos prohibidos
test_patients.py          # CRUD con permisos correctos
test_clinical.py          # encounter, soap, dx
test_imaging.py           # studies, IA review
test_billing.py
test_admin.py             # users, roles, settings con hashed_password redaction
test_terminology.py
test_reports.py
test_print_jobs.py
```

Fixture clave:

```python
@pytest.fixture
def auth_headers_for(db):
    def make(role: str, organization_id: int = 1) -> dict:
        user = db.query(User).join(UserRole).join(Role).filter(Role.name == role,
                                                                User.organization_id == organization_id).first()
        if not user:
            user = create_test_user(db, role=role, organization_id=organization_id)
        access, _ = create_access_token(user, load_effective_permissions(db, user))
        return {"Authorization": f"Bearer {access}"}
    return make
```

Verde como puerta de salida F1:

- `pytest` en SQLite verde.
- `pytest` apuntando a Postgres real verde.
- `tsc --noEmit` en `frontend/` sin errores.

## 11. Plan de migracion / orden de implementacion

Cada paso deja la app corriendo. Las migraciones Alembic se aplican antes del paso que las consume.

1. Backup BD demo y limpiar `__pycache__` rastreados (si los hay).
2. `.gitignore` reforzado y `git rm --cached` selectivo para `.env`, `*.pyc`.
3. `app/config.py` con `pydantic-settings`; reemplazar lecturas `os.getenv` por `settings`.
4. `app/security/` paquete con `passwords.py`, `tokens.py` (solo access, lo de refresh viene despues), `deps.py` con `get_current_user` y `require_permission`.
5. Migracion Alembic 0006 (`refresh_tokens`, `auth_attempts`) y modelos.
6. `tokens.py` extendido con refresh tokens.
7. `seed.py` extendido con permisos y roles base. Idempotente.
8. `routers/auth.py` (login, refresh, logout, me) con rate limit + audit. `main.py` deja de servir el login viejo.
9. `routers/system.py` (root, health, diagnostics, integrations/readiness).
10. Mover endpoints publicos a `system.py`. En este punto los routers de dominio todavia no existen y `main.py` sigue sirviendo el resto sin auth: el sistema sigue operando como antes salvo por los publicos ya migrados. Tests previos (los que no requieren auth) deben pasar.
11. Iteracion por dominio (`patients`, `clinical`, `imaging`, `billing`, `admin`, `crm`, `hospitalization`, `terminology`, `reports`):
    - Crear router con `dependencies=[Depends(get_current_user)]`.
    - Agregar `Depends(require_permission(...))` por endpoint.
    - Sustituir `organization_id: int = 1` por `Depends(org_scope)`.
    - Mover handlers desde `main.py` al router.
    - Correr tests del dominio.
12. `main.py` final: solo bootstrap + `app.include_router(...)` + `lifespan`.
13. Reemplazar `@app.on_event("startup")` por `lifespan` async context manager.
14. CORS estricto desde `settings.allowed_origins`.
15. `update_appointment` con `AppointmentUpdate`. Lista negra en `crud.update_record`.
16. Actualizar `apiClient.ts` (credentials, refresh flow, eliminar fallback multi-URL).
17. Actualizar `App.tsx` minimo: login flow + AuthContext + listener de logout + filtrar menu por permisos.
18. `docker-compose.yml`: passwords obligatorios via `${VAR:?...}`. Quitar defaults inseguros.
19. `.env.example` con placeholders claros y `scripts/gen-secrets.py` para generar valores aleatorios.
20. Reescribir tests segun §10. Suite completa en verde.
21. Documentar en `README.md` y `docs/SECURITY.md`.

## 12. Riesgos y mitigaciones

| Riesgo | Mitigacion |
|---|---|
| Frontend deja de funcionar al activar auth | Hacer split de routers SIN auth primero. Activar auth en commit atomico junto al cambio del frontend. |
| Cookie refresh no viaja por Cloudflare tunnel | `SameSite=Lax` permite navegacion same-site; `Secure=true` solo si `delmat_env=production` (en dev local http funciona). Probar antes de cerrar F1. |
| Tests existentes asumen `organization_id=1` libre | Fixtures emiten JWT por rol; se reescriben. |
| Lockout deja al unico admin afuera | Excepcion para rol `super_admin` (nunca lockeado). Documentar procedimiento de reset. |
| Migracion Alembic en BD ya poblada | Tablas nuevas sin FK rota; no toca datos existentes. |
| `pyc` ya rastreados | `git rm -r --cached __pycache__` puntual. Documentar en commit. |
| Cambio de `apiFetch` rompe usos antiguos | Mantener export `apiFetch` con la nueva semantica; `authenticatedFetch` para llamadas que requieren auth (alias en archivos legacy mientras se refactoriza). |
| Tunel Cloudflare cambia URL | `settings.allowed_origins` editable por env var; documentar en `docs/SECURITY.md` como actualizar la lista. |

## 13. Criterios de aceptacion

F1 se considera cerrado cuando:

- [ ] Todos los endpoints listados en §4.5 devuelven 401 sin token y 403 con token de rol sin permiso.
- [ ] `organization_id` no puede ser forzado desde query/body para usuarios no super_admin (test cross-tenant pasa).
- [ ] `JWT_SECRET="change-me-in-production"` o ausente impide arrancar.
- [ ] CORS rechaza origen no whitelisted.
- [ ] `PATCH /api/appointments/{id}` rechaza campos fuera de `AppointmentUpdate`.
- [ ] `POST /api/auth/login` con 6 fallos en 1min devuelve 429.
- [ ] Tras 10 fallos en 1h, los siguientes intentos del mismo email reciben 429 por 15min.
- [ ] `POST /api/auth/refresh` rota tokens correctamente, revoca el viejo, falla con refresh revocado/expirado.
- [ ] `POST /api/auth/logout` invalida el refresh_token y elimina la cookie.
- [ ] Frontend completa flujo login -> uso -> token expira -> refresh transparente -> logout.
- [ ] Suite `pytest` verde en SQLite y Postgres.
- [ ] `tsc --noEmit` verde.
- [ ] `docker compose up` arranca sin defaults inseguros (debe fallar si `.env` no esta).
- [ ] `docs/SECURITY.md` describe configuracion, rotacion de secretos y procedimiento de reset de admin.

## 14. Fuera de alcance (siguientes fases)

- F2: refactor backend remanente (logging estructurado, lifespan completo, observabilidad).
- F3: refactor `App.tsx` en componentes por vista, router real, hooks y servicios.
- F4: tests de frontend, CI/CD, pre-commit.
- F5: 2FA TOTP, password policy, encriptacion at-rest, secrets manager externo, cadena de hash en auditoria.
