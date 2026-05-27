"""DelMat Medical Platform API.

Aplicacion FastAPI principal. Endurecida en auditoria 2026-05-26:
- Autenticacion JWT obligatoria en todos los endpoints clinicos/admin.
- CORS estricto controlado por env (DELMAT_ALLOWED_ORIGINS).
- Lifespan moderno en vez de on_event deprecado.
- Error handlers globales con sanitizacion de secretos.
- Rate limiting basico en login para mitigar fuerza bruta.
- Endpoints tipados (sin `payload: dict` sin schema).
- CSV export con saneamiento de Excel formula injection.
"""

from __future__ import annotations

import csv
import io
import logging
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, Tuple

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import clinical_services, crud, imaging_services, models, schemas, settings_services
from .config import get_settings
from .database import SessionLocal, engine, get_db
from .security import (
    create_access_token,
    get_current_user,
    get_optional_user,
    issue_refresh_token,
    require_any_permission,
    require_permission,
    revoke_refresh_token,
    rotate_refresh_token,
    verify_password,
)
from .seed import ensure_demo_data as ensure_initial_data


logger = logging.getLogger("delmat.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


# ---------------------------------------------------------------------------
# Lifespan: corre antes y despues del ciclo de vida de la app
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    missing = settings.require_production_secrets()
    if missing:
        raise RuntimeError(
            "Variables de entorno faltantes para produccion: " + ", ".join(missing)
        )

    # En desarrollo / SQLite, garantizamos el esquema para facilitar pruebas locales.
    # En produccion / PostgreSQL, Alembic gestiona el esquema y esto se omite.
    if settings.database_url.startswith("sqlite") or not settings.is_production:
        models.Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        ensure_initial_data(db)
    finally:
        db.close()

    logger.info("DelMat API arrancada en entorno '%s'", settings.delmat_env)
    yield
    logger.info("DelMat API deteniendose")


app = FastAPI(
    title="Clinica DelMat Medical Platform API",
    description=(
        "API-first EMR, agenda, billing, telemedicine, CRM, hospitalization "
        "and interoperability platform. Endurecida en 2026-05-26."
    ),
    version="0.4.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# CORS endurecido: nada de wildcard cuando hay credenciales
# ---------------------------------------------------------------------------

_settings = get_settings()
_allowed_origins = _settings.allowed_origins or ["http://localhost:5173", "http://127.0.0.1:5173"]
_use_credentials = "*" not in _allowed_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=_use_credentials,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
    max_age=600,
)


# ---------------------------------------------------------------------------
# Storage estatico
# ---------------------------------------------------------------------------

app.mount(
    "/storage",
    StaticFiles(directory=_settings.file_storage_path, check_dir=False),
    name="storage",
)


# ---------------------------------------------------------------------------
# Rate limiting basico en memoria (suficiente para single-instance; en
# multi-instance migrar a Redis)
# ---------------------------------------------------------------------------


_login_attempts: Dict[str, Deque[float]] = defaultdict(deque)


def _record_login_attempt(ip: str) -> Tuple[int, int]:
    settings = get_settings()
    window = 60.0  # 1 minuto
    now = time.monotonic()
    attempts = _login_attempts[ip]
    while attempts and attempts[0] < now - window:
        attempts.popleft()
    attempts.append(now)
    return len(attempts), settings.login_rate_limit_per_minute


# ---------------------------------------------------------------------------
# Error handlers globales con sanitizacion
# ---------------------------------------------------------------------------


SECRET_TOKENS = (
    "client_secret",
    "password",
    "hashed_password",
    "access_token",
    "refresh_token",
    "authorization",
)


def _sanitize_message(message: str) -> str:
    """Elimina valores que puedan parecer secretos."""
    text = str(message or "")
    lowered = text.lower()
    if any(token in lowered for token in SECRET_TOKENS):
        return "Detalle omitido por contener informacion sensible."
    return text[:500]


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": _sanitize_message(exc.detail)})


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.exception("Error de base de datos en %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Error de base de datos. Revise logs del servidor."},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Excepcion no manejada en %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Error interno inesperado. Reportar al administrador."},
    )


# ===========================================================================
# Endpoints publicos (sistema)
# ===========================================================================


@app.get("/", tags=["System"])
def read_root():
    return {"message": "Clinica DelMat Medical Platform API", "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "env": _settings.delmat_env, "version": app.version}


@app.get("/api/system/diagnostics", tags=["System"])
def system_diagnostics(
    organization_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_user),
):
    """Diagnostico del sistema. Anonimo retorna solo flags publicas; autenticado retorna todo."""
    org_id = organization_id or (current_user.organization_id if current_user else 1)
    settings_bundle = settings_services.get_settings_bundle(db, org_id)
    cie10_count = (
        db.query(models.TerminologyConcept)
        .filter(
            models.TerminologyConcept.system == "CIE-10",
            models.TerminologyConcept.deleted_at.is_(None),
            models.TerminologyConcept.is_active.is_(True),
        )
        .count()
    )
    google = settings_bundle.get("agenda", {}).get("google_calendar", {})
    integrations = settings_bundle.get("integrations", {}).get("items", [])
    orthanc = next((item for item in integrations if "orthanc" in str(item.get("provider", "")).lower()), {})
    ai_health = imaging_services.ai_runtime_health()

    issues: list[dict[str, str]] = []
    if cie10_count < 100:
        issues.append({
            "severity": "warn",
            "code": "cie10_catalog_incomplete",
            "message": "Catalogo CIE-10 local incompleto. Importe/actualice el catalogo para busquedas amplias.",
            "action": "terminology",
        })
    if not google.get("client_id") or not google.get("has_client_secret"):
        issues.append({
            "severity": "warn",
            "code": "google_credentials_missing",
            "message": "Google Calendar requiere Client ID, Client Secret y Redirect URI validos.",
            "action": "settings:agenda",
        })
    if ai_health.get("status") == "safe_fallback":
        issues.append({
            "severity": "info",
            "code": "ai_safe_mode",
            "message": "AI Gateway/MedGemma no conectado. DelMat sigue operativo, analisis IA pendiente.",
            "action": "aiRuntime",
        })
    if not orthanc.get("enabled"):
        issues.append({
            "severity": "info",
            "code": "orthanc_not_enabled",
            "message": "Orthanc PACS no esta habilitado en integraciones.",
            "action": "settings:integrations",
        })

    public_payload = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "api": {"status": "ok"},
        "terminology": {"status": "ready" if cie10_count else "catalog_required", "cie10_count": cie10_count},
        "google_calendar": {
            "status": google.get("status", "pendiente"),
            "has_client_id": bool(google.get("client_id")),
            "has_client_secret": bool(google.get("has_client_secret")),
            "redirect_uri": google.get("redirect_uri"),
        },
        "ai_gateway": ai_health,
        "orthanc": {
            "status": orthanc.get("status", "pendiente"),
            "enabled": bool(orthanc.get("enabled")),
            "base_url": orthanc.get("base_url"),
        },
        "modules": settings_bundle.get("modules", {}),
        "issues": issues,
    }
    if current_user:
        public_payload["database"] = {
            "status": "ok",
            "patients": db.query(models.Patient).filter(models.Patient.deleted_at.is_(None)).count(),
            "users": db.query(models.User).filter(models.User.deleted_at.is_(None), models.User.is_active.is_(True)).count(),
            "appointments": db.query(models.Appointment).filter(models.Appointment.deleted_at.is_(None)).count(),
        }
    return public_payload


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


_REFRESH_COOKIE_NAME = "delmat_refresh"


def _record_auth_attempt(
    db: Session,
    email: str,
    request: Request,
    success: bool,
    reason: str,
) -> None:
    """Persiste un intento de login en `auth_attempts` (audit + lockout).

    Captura siempre, incluso si la rama es 429/rate_limited, asi tenemos
    trazabilidad forense. Solo `reason='bad_password'` cuenta hacia el
    lockout — chequear en `_is_locked_out`. Si la persistencia falla,
    NO interrumpe el flujo de login (mejor servir login que ningun audit).
    """
    try:
        ip = request.client.host if request.client else None
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            ip = forwarded.split(",")[0].strip()[:64] or ip
        ua = (request.headers.get("user-agent") or "")[:255] or None
        attempt = models.AuthAttempt(
            email=(email or "").lower().strip()[:255] or "unknown",
            ip_address=(ip or "")[:64] or None,
            success=success,
            reason=reason,
            user_agent=ua,
        )
        db.add(attempt)
        db.commit()
    except Exception:
        logger.exception("No se pudo registrar AuthAttempt email=%s reason=%s", email, reason)
        try:
            db.rollback()
        except Exception:
            pass


def _bad_password_count_in_window(db: Session, email: str) -> int:
    settings = get_settings()
    window_start = datetime.now(timezone.utc) - timedelta(minutes=settings.lockout_window_minutes)
    return (
        db.query(models.AuthAttempt)
        .filter(
            models.AuthAttempt.email == (email or "").lower().strip(),
            models.AuthAttempt.reason == "bad_password",
            models.AuthAttempt.created_at >= window_start,
        )
        .count()
    )


def _user_is_admin(db: Session, user) -> bool:
    """Usuarios con `users.manage` son admins; quedan exentos del lockout suave
    para evitar que un atacante los DOS-lockee y dejen al sistema sin admin.
    """
    if user is None:
        return False
    try:
        from .security import get_user_effective_permission_codes
        return "users.manage" in get_user_effective_permission_codes(db, user.id)
    except Exception:
        return False


def _set_refresh_cookie(response: Response, plain: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=_REFRESH_COOKIE_NAME,
        value=plain,
        max_age=settings.refresh_token_days * 24 * 3600,
        secure=settings.cookie_secure,
        httponly=True,
        samesite=settings.cookie_samesite,
        path="/api/auth",
    )


def _delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(_REFRESH_COOKIE_NAME, path="/api/auth")


@app.post("/api/auth/login", response_model=schemas.LoginResponse, tags=["Auth"])
def login(payload: schemas.LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    settings = get_settings()
    ip = request.client.host if request.client else "unknown"
    email_lc = (payload.email or "").lower().strip()

    # 1) Rate-limit por IP (cota dura, no DOS-lockable porque cuenta IP, no email).
    attempts, limit = _record_login_attempt(ip)
    if attempts > limit:
        _record_auth_attempt(db, email_lc, request, success=False, reason="rate_limited")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Demasiados intentos de login. Espere 60s e intente de nuevo.",
        )

    # 2) Resolver usuario (separamos para registrar reason preciso).
    user = (
        db.query(models.User)
        .filter(models.User.email == email_lc, models.User.deleted_at.is_(None))
        .first()
    )

    # 3) Lockout suave por email (cuenta solo `bad_password` en la ventana).
    # Se aplica antes del verify para no filtrar info via timing si el lockout
    # esta activo. Si el usuario es admin (`users.manage`), no se le aplica.
    if user is not None and not _user_is_admin(db, user):
        bad = _bad_password_count_in_window(db, email_lc)
        if bad >= settings.lockout_consecutive_failures:
            _record_auth_attempt(db, email_lc, request, success=False, reason="locked")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Demasiados intentos fallidos. Reintenta en "
                    f"{settings.lockout_cooldown_minutes} minutos."
                ),
                headers={"Retry-After": str(settings.lockout_cooldown_minutes * 60)},
            )

    # 4) Usuario inexistente.
    if user is None:
        _record_auth_attempt(db, email_lc, request, success=False, reason="unknown_user")
        raise HTTPException(status_code=401, detail="Credenciales invalidas")

    # 5) Usuario deshabilitado.
    if not user.is_active:
        _record_auth_attempt(db, email_lc, request, success=False, reason="user_disabled")
        raise HTTPException(status_code=401, detail="Credenciales invalidas")

    # 6) Verificacion de contrasena.
    if not verify_password(payload.password, user.hashed_password):
        _record_auth_attempt(db, email_lc, request, success=False, reason="bad_password")
        raise HTTPException(status_code=401, detail="Credenciales invalidas")

    # 7) OK: emite tokens y registra el exito.
    token = create_access_token(
        str(user.id),
        {"email": user.email, "role": user.role_title, "organization_id": user.organization_id},
    )
    try:
        refresh_plain, _rt = issue_refresh_token(db, user, request)
        _set_refresh_cookie(response, refresh_plain)
    except Exception:
        logger.exception("Fallo emitir refresh token en login user_id=%s", user.id)
        # No fallar el login: el access token sigue siendo valido.

    _record_auth_attempt(db, email_lc, request, success=True, reason="ok")

    return {"access_token": token, "token_type": "bearer", "user": crud.get_user_with_roles(db, user.id)}


@app.post("/api/auth/refresh", tags=["Auth"])
def refresh_access_token(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    delmat_refresh: str | None = Cookie(default=None),
):
    """Rota el refresh token y emite un access token corto (15min por default).

    Requiere cookie httpOnly `delmat_refresh` en el request. Si el refresh es
    invalido, revocado o expirado responde 401. En caso de exito setea la
    nueva cookie y devuelve el access token nuevo.
    """
    if not delmat_refresh:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sin refresh token")

    user, new_plain, _rt = rotate_refresh_token(db, delmat_refresh, request)
    settings = get_settings()
    access = create_access_token(
        str(user.id),
        {"email": user.email, "role": user.role_title, "organization_id": user.organization_id},
        ttl_minutes=settings.access_token_minutes,
    )
    _set_refresh_cookie(response, new_plain)
    return {
        "access_token": access,
        "token_type": "bearer",
        "expires_in": settings.access_token_minutes * 60,
    }


@app.post("/api/auth/logout", tags=["Auth"])
def logout(
    response: Response,
    db: Session = Depends(get_db),
    delmat_refresh: str | None = Cookie(default=None),
):
    """Invalida el refresh token y borra la cookie. Es seguro llamarlo sin sesion."""
    if delmat_refresh:
        try:
            revoke_refresh_token(db, delmat_refresh)
        except Exception:
            logger.exception("Fallo revocar refresh token en logout")
    _delete_refresh_cookie(response)
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Analitica / Reportes
# ---------------------------------------------------------------------------


_REPORT_TYPES_ALLOWED = {"overview", "patients", "appointments", "diagnoses"}


def _csv_safe(value: Any) -> str:
    """Sanitiza prevencion contra Excel formula injection."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


@app.post("/api/reports/export", tags=["Analytics"])
def export_report(
    payload: schemas.ReportExportRequest | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    payload = payload or schemas.ReportExportRequest()
    report_type = (payload.report_type or "overview").lower()
    if report_type not in _REPORT_TYPES_ALLOWED:
        raise HTTPException(status_code=422, detail=f"report_type debe ser uno de {sorted(_REPORT_TYPES_ALLOWED)}")

    organization_id = payload.organization_id or current_user.organization_id
    limit = payload.limit
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["reporte", "entidad", "id", "nombre", "estado", "fecha"])

    if report_type in {"overview", "patients"}:
        for patient in (
            db.query(models.Patient)
            .filter(models.Patient.deleted_at.is_(None), models.Patient.organization_id == organization_id)
            .limit(limit)
            .all()
        ):
            writer.writerow([
                "patients",
                "patient",
                patient.id,
                _csv_safe(f"{patient.first_name} {patient.last_name}"),
                "activo" if patient.is_active else "inactivo",
                patient.created_at,
            ])
    if report_type in {"overview", "appointments"}:
        for appointment in (
            db.query(models.Appointment)
            .filter(models.Appointment.deleted_at.is_(None), models.Appointment.organization_id == organization_id)
            .limit(limit)
            .all()
        ):
            writer.writerow([
                "appointments",
                "appointment",
                appointment.id,
                _csv_safe(f"Paciente {appointment.patient_id}"),
                _csv_safe(appointment.status),
                appointment.start_time,
            ])
    if report_type in {"overview", "diagnoses"}:
        for diagnosis in (
            db.query(models.Diagnosis)
            .filter(models.Diagnosis.deleted_at.is_(None))
            .limit(limit)
            .all()
        ):
            writer.writerow([
                "diagnoses",
                "diagnosis",
                diagnosis.id,
                _csv_safe(f"{diagnosis.code} {diagnosis.description}"),
                _csv_safe(diagnosis.status),
                diagnosis.created_at,
            ])

    content = output.getvalue()
    filename = f"delmat_{report_type}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}.csv"
    return StreamingResponse(
        iter([content]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/reports/overview", response_model=schemas.DashboardOverview, tags=["Analytics"])
def dashboard_overview(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.dashboard_overview(db)


# ===========================================================================
# Settings / Configuracion
# ===========================================================================


@app.get("/api/settings", tags=["Settings"])
def get_advanced_settings(
    organization_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    org_id = organization_id or current_user.organization_id
    return settings_services.get_settings_bundle(db, org_id)


@app.patch("/api/settings", tags=["Settings"])
def update_advanced_settings(
    payload: schemas.AdvancedSettingsPayload,
    organization_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("settings.manage")),
):
    org_id = organization_id or current_user.organization_id
    return settings_services.update_settings_bundle(db, payload, org_id)


@app.post("/api/settings/logo", tags=["Settings"])
async def upload_settings_logo(
    file: UploadFile = File(...),
    organization_id: int | None = Form(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("settings.manage")),
):
    org_id = organization_id or current_user.organization_id
    return await settings_services.upload_logo(db, org_id, file)


@app.post(
    "/api/settings/google-calendar/oauth/start",
    response_model=schemas.GoogleOAuthStartResponse,
    tags=["Settings"],
)
def start_google_calendar_oauth(
    payload: schemas.GoogleOAuthStartRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("settings.manage")),
):
    return settings_services.start_google_oauth(db, payload)


@app.get("/api/settings/google-calendar/oauth/callback", tags=["Settings"])
def google_calendar_oauth_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    organization_id: int = 1,
    db: Session = Depends(get_db),
):
    # Este endpoint es invocado por el navegador de Google con redirect.
    # No requiere JWT, pero VALIDA state contra el guardado para prevenir CSRF.
    return settings_services.handle_google_oauth_callback(db, code, state, error, organization_id)


@app.post(
    "/api/settings/google-calendar/test-sync",
    response_model=schemas.GoogleCalendarTestSyncResponse,
    tags=["Settings"],
)
def google_calendar_test_sync(
    payload: schemas.GoogleCalendarTestSyncRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("settings.manage")),
):
    return settings_services.test_google_calendar_sync(db, payload)


# ===========================================================================
# Multi-clinic
# ===========================================================================


@app.get("/api/organizations", response_model=list[schemas.OrganizationRead], tags=["Multi-clinic"])
def list_organizations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.Organization, skip, limit)


@app.post("/api/organizations", response_model=schemas.OrganizationRead, tags=["Multi-clinic"])
def create_organization(payload: schemas.OrganizationCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("organizations.manage"))):
    return crud.create_record(db, models.Organization, payload.model_dump(), audit_organization_id=current_user.organization_id, audit_user_id=current_user.id)


@app.get("/api/branches", response_model=list[schemas.ClinicBranchRead], tags=["Multi-clinic"])
def list_branches(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.ClinicBranch, skip, limit)


@app.post("/api/branches", response_model=schemas.ClinicBranchRead, tags=["Multi-clinic"])
def create_branch(payload: schemas.ClinicBranchCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("branches.manage"))):
    return crud.create_record(db, models.ClinicBranch, payload.model_dump(), audit_organization_id=current_user.organization_id, audit_user_id=current_user.id)


# ===========================================================================
# Security / Usuarios / Roles
# ===========================================================================


@app.get("/api/users", response_model=list[schemas.UserRead], tags=["Security"])
def list_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    return crud.list_users_with_roles(db, skip, limit)


@app.post("/api/users", response_model=schemas.UserRead, tags=["Security"])
def create_user(payload: schemas.UserCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    user = crud.create_user(db, payload, audit_user_id=current_user.id)
    return crud.get_user_with_roles(db, user.id)


@app.get("/api/users/{user_id}", response_model=schemas.UserRead, tags=["Security"])
def get_user(user_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    # Cada usuario puede leer su propio perfil. Otros requieren users.manage.
    if user_id != current_user.id:
        from .security import has_permission
        if not has_permission(db, current_user.id, "users.manage"):
            raise HTTPException(status_code=403, detail="No autorizado a ver otros usuarios")
    return crud.get_user_with_roles(db, user_id)


@app.patch("/api/users/{user_id}", response_model=schemas.UserRead, tags=["Security"])
def update_user(user_id: int, payload: schemas.UserUpdate, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    return crud.update_user(db, user_id, payload, audit_user_id=current_user.id)


@app.delete("/api/users/{user_id}", response_model=schemas.UserRead, tags=["Security"])
def deactivate_user(user_id: int, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="No puede desactivar su propio usuario.")
    return crud.deactivate_user(db, user_id, audit_user_id=current_user.id)


@app.put("/api/users/{user_id}/roles", response_model=schemas.UserRead, tags=["Security"])
def assign_user_roles(user_id: int, payload: schemas.UserRoleAssignment, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    return crud.assign_user_roles(db, user_id, payload, audit_user_id=current_user.id)


@app.patch("/api/users/{user_id}/password", tags=["Security"])
def change_user_password(user_id: int, payload: schemas.PasswordChangeRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    # Cada usuario puede cambiar su propia contrasena; admin con users.manage puede cambiar la de otros.
    if user_id != current_user.id:
        from .security import has_permission
        if not has_permission(db, current_user.id, "users.manage"):
            raise HTTPException(status_code=403, detail="Solo el propio usuario o admin pueden cambiar contrasena")
    return crud.change_user_password(db, user_id, payload, audit_user_id=current_user.id)


@app.get("/api/users/{user_id}/effective-permissions", response_model=schemas.UserEffectivePermissions, tags=["Security"])
def get_user_effective_permissions(user_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if user_id != current_user.id:
        from .security import has_permission
        if not has_permission(db, current_user.id, "users.manage"):
            raise HTTPException(status_code=403, detail="No autorizado")
    return crud.get_effective_permissions(db, user_id)


@app.get("/api/permissions", response_model=list[schemas.PermissionRead], tags=["Security"])
def list_permissions(skip: int = 0, limit: int = 500, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    return crud.list_records(db, models.Permission, skip, limit)


@app.get("/api/roles", response_model=list[schemas.RoleRead], tags=["Security"])
def list_roles(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_roles_with_permissions(db, skip, limit)


@app.get("/api/roles/{role_id}", response_model=schemas.RoleRead, tags=["Security"])
def get_role(role_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.get_role_with_permissions(db, role_id)


@app.post("/api/roles", response_model=schemas.RoleRead, tags=["Security"])
def create_role(payload: schemas.RoleCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    role = crud.create_record(db, models.Role, payload.model_dump(), audit_organization_id=current_user.organization_id, audit_user_id=current_user.id)
    return crud.get_role_with_permissions(db, role.id)


@app.patch("/api/roles/{role_id}", response_model=schemas.RoleRead, tags=["Security"])
def update_role(role_id: int, payload: schemas.RoleUpdate, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    return crud.update_role(db, role_id, payload, audit_user_id=current_user.id)


@app.put("/api/roles/{role_id}/permissions", response_model=schemas.RoleRead, tags=["Security"])
def assign_role_permissions(role_id: int, payload: schemas.RolePermissionUpdate, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    return crud.assign_role_permissions(db, role_id, payload, audit_user_id=current_user.id)


# ===========================================================================
# Pacientes
# ===========================================================================


_PatientReadDep = Depends(require_any_permission("patients.read", "patients.write"))
_PatientWriteDep = Depends(require_permission("patients.write"))


@app.get("/api/patients", response_model=list[schemas.PatientRead], tags=["Patients"])
def list_patients(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_PatientReadDep):
    return crud.list_records(db, models.Patient, skip, limit)


@app.post("/api/patients", response_model=schemas.PatientRead, tags=["Patients"])
def create_patient(payload: schemas.PatientCreate, db: Session = Depends(get_db), current_user=_PatientWriteDep):
    return crud.create_patient(db, payload, audit_user_id=current_user.id)


@app.get("/api/patients/{patient_id}", response_model=schemas.PatientRead, tags=["Patients"])
def get_patient(patient_id: int, db: Session = Depends(get_db), current_user=_PatientReadDep):
    return crud.get_record(db, models.Patient, patient_id)


@app.patch("/api/patients/{patient_id}", response_model=schemas.PatientRead, tags=["Patients"])
def update_patient(patient_id: int, payload: schemas.PatientUpdate, db: Session = Depends(get_db), current_user=_PatientWriteDep):
    return crud.update_record(db, models.Patient, patient_id, payload.model_dump(exclude_unset=True), audit_user_id=current_user.id)


@app.post("/api/patients/{patient_id}/photo", response_model=schemas.PatientPhotoUploadResponse, tags=["Patients"])
async def upload_patient_photo(
    patient_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=_PatientWriteDep,
):
    patient = await clinical_services.upload_patient_photo(db, patient_id, file, current_user.id)
    return {"patient": patient, "photo_url": patient.photo_url}


@app.get("/api/patients/{patient_id}/summary", response_model=schemas.PatientSummary, tags=["Clinical Record"])
def get_patient_summary(patient_id: int, db: Session = Depends(get_db), current_user=_PatientReadDep):
    return crud.get_patient_summary(db, patient_id)


@app.delete("/api/patients/{patient_id}", tags=["Patients"])
def void_patient(patient_id: int, db: Session = Depends(get_db), current_user=Depends(require_permission("patients.write"))):
    return crud.soft_delete_record(db, models.Patient, patient_id, audit_user_id=current_user.id)


@app.get("/api/contacts", response_model=list[schemas.PatientContactRead], tags=["Patients"])
def list_contacts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_PatientReadDep):
    return crud.list_records(db, models.PatientContact, skip, limit)


@app.post("/api/contacts", response_model=schemas.PatientContactRead, tags=["Patients"])
def create_contact(payload: schemas.PatientContactCreate, db: Session = Depends(get_db), current_user=_PatientWriteDep):
    return crud.create_record(db, models.PatientContact, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Citas / Agenda
# ===========================================================================


_ApptManageDep = Depends(require_permission("appointments.manage"))


@app.get("/api/appointments", response_model=list[schemas.AppointmentRead], tags=["Appointments"])
def list_appointments(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.Appointment, skip, limit)


@app.post("/api/appointments", response_model=schemas.AppointmentRead, tags=["Appointments"])
def create_appointment(payload: schemas.AppointmentCreate, db: Session = Depends(get_db), current_user=_ApptManageDep):
    return crud.create_record(db, models.Appointment, payload.model_dump(), audit_user_id=current_user.id)


@app.patch("/api/appointments/{appointment_id}", response_model=schemas.AppointmentRead, tags=["Appointments"])
def update_appointment(appointment_id: int, payload: schemas.AppointmentUpdate, db: Session = Depends(get_db), current_user=_ApptManageDep):
    return crud.update_record(db, models.Appointment, appointment_id, payload.model_dump(exclude_unset=True), audit_user_id=current_user.id)


@app.post("/api/appointments/{appointment_id}/sync-google", response_model=schemas.AppointmentRead, tags=["Appointments"])
def sync_appointment_google(appointment_id: int, payload: schemas.GoogleCalendarSyncRequest, db: Session = Depends(get_db), current_user=_ApptManageDep):
    return clinical_services.sync_appointment_to_google(db, appointment_id, payload)


# ===========================================================================
# Clinical Record
# ===========================================================================


_ClinicalReadDep = Depends(require_any_permission("patients.read", "clinical.write"))
_ClinicalWriteDep = Depends(require_permission("clinical.write"))


@app.get("/api/consultations", response_model=list[schemas.ConsultationRead], tags=["Clinical Record"])
def list_consultations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.Consultation, skip, limit)


@app.post("/api/consultations", response_model=schemas.ConsultationRead, tags=["Clinical Record"])
def create_consultation(payload: schemas.ConsultationCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.Consultation, payload.model_dump(), audit_user_id=current_user.id)


@app.post("/api/clinical-encounters", response_model=schemas.ClinicalEncounterResponse, tags=["Clinical Record"])
def create_clinical_encounter(payload: schemas.ClinicalEncounterCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return clinical_services.create_clinical_encounter(db, payload)


@app.get("/api/clinical-notes", response_model=list[schemas.ClinicalNoteRead], tags=["Clinical Record"])
def list_clinical_notes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.ClinicalNote, skip, limit)


@app.post("/api/clinical-notes", response_model=schemas.ClinicalNoteRead, tags=["Clinical Record"])
def create_clinical_note(payload: schemas.ClinicalNoteCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.ClinicalNote, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/vital-signs", response_model=list[schemas.VitalSignsRead], tags=["Clinical Record"])
def list_vital_signs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.VitalSigns, skip, limit)


@app.post("/api/vital-signs", response_model=schemas.VitalSignsRead, tags=["Clinical Record"])
def create_vital_signs(payload: schemas.VitalSignsCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.VitalSigns, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/medical-histories", response_model=list[schemas.MedicalHistoryRead], tags=["Clinical Record"])
def list_medical_histories(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.MedicalHistory, skip, limit)


@app.post("/api/medical-histories", response_model=schemas.MedicalHistoryRead, tags=["Clinical Record"])
def create_medical_history(payload: schemas.MedicalHistoryCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.MedicalHistory, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/allergies", response_model=list[schemas.AllergyRead], tags=["Clinical Record"])
def list_allergies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.Allergy, skip, limit)


@app.post("/api/allergies", response_model=schemas.AllergyRead, tags=["Clinical Record"])
def create_allergy(payload: schemas.AllergyCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.Allergy, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/diagnoses", response_model=list[schemas.DiagnosisRead], tags=["Clinical Record"])
def list_diagnoses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.Diagnosis, skip, limit)


@app.post("/api/diagnoses", response_model=schemas.DiagnosisRead, tags=["Clinical Record"])
def create_diagnosis(payload: schemas.DiagnosisCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.Diagnosis, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Terminology / CDSS
# ===========================================================================


@app.get("/api/terminology/concepts", response_model=list[schemas.TerminologyConceptRead], tags=["Terminology"])
def list_terminology_concepts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.TerminologyConcept, skip, limit)


@app.post("/api/terminology/concepts", response_model=schemas.TerminologyConceptRead, tags=["Terminology"])
def create_terminology_concept(payload: schemas.TerminologyConceptCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("terminology.manage"))):
    return crud.create_record(db, models.TerminologyConcept, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/terminology/concepts/search", response_model=list[schemas.TerminologyConceptRead], tags=["Terminology"])
def search_terminology_concepts(system: str = "CIE-10", q: str = "", limit: int = 20, mode: str = "all", db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return clinical_services.search_terminology(db, system=system, q=q, limit=limit, mode=mode)


@app.post("/api/terminology/concepts/import-csv", tags=["Terminology"])
async def import_terminology_concepts_csv(
    file: UploadFile = File(...),
    system: str = Form("CIE-10"),
    organization_id: int | None = Form(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("terminology.manage")),
):
    org_id = organization_id or current_user.organization_id
    return await clinical_services.import_terminology_csv(db, file=file, system=system, organization_id=org_id)


@app.post("/api/terminology/concepts/import-url", tags=["Terminology"])
async def import_terminology_concepts_url(payload: schemas.TerminologyImportUrlRequest, db: Session = Depends(get_db), current_user=Depends(require_permission("terminology.manage"))):
    return await clinical_services.import_terminology_url(db, url=payload.url, system=payload.system, organization_id=payload.organization_id)


@app.get("/api/medications", response_model=list[schemas.MedicationRead], tags=["Clinical Record"])
def list_medications(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.Medication, skip, limit)


@app.post("/api/medications", response_model=schemas.MedicationRead, tags=["Clinical Record"])
def create_medication(payload: schemas.MedicationCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.Medication, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/medication-catalog", response_model=list[schemas.MedicationCatalogItemRead], tags=["Terminology"])
def list_medication_catalog(q: str = "", limit: int = 20, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return clinical_services.search_medication_catalog(db, q=q, limit=limit)


@app.post("/api/medication-catalog", response_model=schemas.MedicationCatalogItemRead, tags=["Terminology"])
def create_medication_catalog_item(payload: schemas.MedicationCatalogItemCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("terminology.manage"))):
    return crud.create_record(db, models.MedicationCatalogItem, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/clinical-decision-rules", response_model=list[schemas.ClinicalDecisionRuleRead], tags=["CDSS"])
def list_clinical_decision_rules(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.ClinicalDecisionRule, skip, limit)


@app.post("/api/clinical-decision-rules", response_model=schemas.ClinicalDecisionRuleRead, tags=["CDSS"])
def create_clinical_decision_rule(payload: schemas.ClinicalDecisionRuleCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("cdss.manage"))):
    return crud.create_record(db, models.ClinicalDecisionRule, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/clinical-alerts", response_model=list[schemas.ClinicalAlertRead], tags=["CDSS"])
def list_clinical_alerts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.ClinicalAlert, skip, limit)


@app.post("/api/cdss/evaluate-prescription", response_model=schemas.PrescriptionSafetyResponse, tags=["CDSS"])
def evaluate_prescription(payload: schemas.PrescriptionSafetyRequest, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return clinical_services.evaluate_prescription_safety(db, payload)


@app.get("/api/prescriptions", response_model=list[schemas.PrescriptionRead], tags=["Clinical Record"])
def list_prescriptions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.Prescription, skip, limit)


@app.post("/api/prescriptions", response_model=schemas.PrescriptionRead, tags=["Clinical Record"])
def create_prescription(payload: schemas.PrescriptionCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.Prescription, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Orders
# ===========================================================================


@app.get("/api/lab-orders", response_model=list[schemas.LabOrderRead], tags=["Orders"])
def list_lab_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.LabOrder, skip, limit)


@app.post("/api/lab-orders", response_model=schemas.LabOrderRead, tags=["Orders"])
def create_lab_order(payload: schemas.LabOrderCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.LabOrder, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/imaging-orders", response_model=list[schemas.ImagingOrderRead], tags=["Orders"])
def list_imaging_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.ImagingOrder, skip, limit)


@app.post("/api/imaging-orders", response_model=schemas.ImagingOrderRead, tags=["Orders"])
def create_imaging_order(payload: schemas.ImagingOrderCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.ImagingOrder, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Imaging + IA
# ===========================================================================


_ImagingReadDep = Depends(require_any_permission("patients.read", "imaging_ai.manage", "clinical.write"))
_ImagingWriteDep = Depends(require_permission("imaging_ai.manage"))


@app.get("/api/imaging/studies", response_model=list[schemas.ImagingStudyRead], tags=["Imaging + AI"])
def list_imaging_studies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ImagingReadDep):
    return crud.list_records(db, models.ImagingStudy, skip, limit)


@app.post("/api/imaging/studies", response_model=schemas.ImagingStudyRead, tags=["Imaging + AI"])
def create_imaging_study(payload: schemas.ImagingStudyCreate, db: Session = Depends(get_db), current_user=_ImagingWriteDep):
    return imaging_services.create_imaging_study(db, payload)


@app.post("/api/imaging/studies/upload", response_model=schemas.ImagingStudyUploadResponse, tags=["Imaging + AI"])
async def upload_imaging_study(
    file: UploadFile = File(...),
    patient_id: int = Form(...),
    organization_id: int | None = Form(None),
    branch_id: int | None = Form(None),
    consultation_id: int | None = Form(None),
    provider_id: int | None = Form(None),
    imaging_order_id: int | None = Form(None),
    modality: str | None = Form(None),
    study_description: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user=_ImagingWriteDep,
):
    attachment, study = await clinical_services.create_imaging_study_from_upload(
        db=db,
        file=file,
        patient_id=patient_id,
        organization_id=organization_id or current_user.organization_id,
        branch_id=branch_id or current_user.branch_id or 1,
        consultation_id=consultation_id,
        provider_id=provider_id or current_user.id,
        uploaded_by_id=current_user.id,
        imaging_order_id=imaging_order_id,
        modality=modality,
        study_description=study_description,
    )
    return {"attachment": attachment, "imaging_study": study}


@app.post("/api/imaging/orthanc/sync", response_model=list[schemas.ImagingStudyRead], tags=["Imaging + AI"])
def sync_orthanc_studies(
    organization_id: int | None = None,
    branch_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=_ImagingWriteDep,
):
    return imaging_services.sync_studies_from_orthanc(
        db,
        organization_id=organization_id or current_user.organization_id,
        branch_id=branch_id or current_user.branch_id or 1,
    )


@app.post("/api/imaging/studies/{study_id}/analyze", response_model=schemas.AiImagingAnalysisRead, tags=["Imaging + AI"])
def analyze_imaging_study(study_id: int, payload: schemas.AiImagingAnalyzeRequest, db: Session = Depends(get_db), current_user=_ImagingWriteDep):
    if not payload.requested_by_id:
        payload.requested_by_id = current_user.id
    return imaging_services.create_ai_analysis(db, study_id, payload)


@app.get("/api/imaging/ai-analyses", response_model=list[schemas.AiImagingAnalysisRead], tags=["Imaging + AI"])
def list_ai_imaging_analyses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ImagingReadDep):
    return crud.list_records(db, models.AiImagingAnalysis, skip, limit)


@app.post("/api/imaging/ai-analyses/{analysis_id}/review", response_model=schemas.AiImagingAnalysisRead, tags=["Imaging + AI"])
def review_ai_imaging_analysis(analysis_id: int, payload: schemas.AiImagingReviewRequest, db: Session = Depends(get_db), current_user=_ImagingWriteDep):
    if not payload.reviewed_by_id:
        payload.reviewed_by_id = current_user.id
    return imaging_services.review_ai_analysis(db, analysis_id, payload)


@app.get("/api/diagnostic-reports", response_model=list[schemas.DiagnosticReportRead], tags=["Imaging + AI"])
def list_diagnostic_reports(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.DiagnosticReport, skip, limit)


@app.post("/api/diagnostic-reports", response_model=schemas.DiagnosticReportRead, tags=["Imaging + AI"])
def create_diagnostic_report(payload: schemas.DiagnosticReportCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.DiagnosticReport, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/fhir/imaging-studies/{study_id}", tags=["FHIR"])
def get_imaging_study_fhir(study_id: int, db: Session = Depends(get_db), current_user=_ImagingReadDep):
    study = crud.get_record(db, models.ImagingStudy, study_id)
    return imaging_services.build_imaging_study_fhir(study)


@app.get("/api/fhir/diagnostic-reports/{report_id}", tags=["FHIR"])
def get_diagnostic_report_fhir(report_id: int, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    report = crud.get_record(db, models.DiagnosticReport, report_id)
    study = crud.get_record(db, models.ImagingStudy, report.imaging_study_id) if report.imaging_study_id else None
    analysis = crud.get_record(db, models.AiImagingAnalysis, report.ai_analysis_id) if report.ai_analysis_id else None
    return imaging_services.build_diagnostic_report_fhir(report, study, analysis)


# ===========================================================================
# Archivos
# ===========================================================================


@app.get("/api/files", response_model=list[schemas.FileAttachmentRead], tags=["Files"])
def list_files(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_ClinicalReadDep):
    return crud.list_records(db, models.FileAttachment, skip, limit)


@app.post("/api/files", response_model=schemas.FileAttachmentRead, tags=["Files"])
def create_file(payload: schemas.FileAttachmentCreate, db: Session = Depends(get_db), current_user=_ClinicalWriteDep):
    return crud.create_record(db, models.FileAttachment, payload.model_dump(), audit_user_id=current_user.id)


@app.post("/api/files/upload", response_model=schemas.FileUploadResponse, tags=["Files"])
async def upload_file_attachment(
    file: UploadFile = File(...),
    patient_id: int = Form(...),
    consultation_id: int | None = Form(None),
    category: str = Form("clinico"),
    db: Session = Depends(get_db),
    current_user=_ClinicalWriteDep,
):
    attachment = await clinical_services.create_file_attachment_from_upload(
        db=db,
        file=file,
        patient_id=patient_id,
        consultation_id=consultation_id,
        uploaded_by_id=current_user.id,
        category=category,
    )
    return {"attachment": attachment}


# ===========================================================================
# Billing
# ===========================================================================


_BillingReadDep = Depends(require_any_permission("billing.manage", "cash.manage"))
_BillingWriteDep = Depends(require_permission("billing.manage"))


@app.get("/api/products-services", response_model=list[schemas.ProductServiceRead], tags=["Billing"])
def list_products_services(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.ProductService, skip, limit)


@app.post("/api/products-services", response_model=schemas.ProductServiceRead, tags=["Billing"])
def create_product_service(payload: schemas.ProductServiceCreate, db: Session = Depends(get_db), current_user=_BillingWriteDep):
    return crud.create_record(db, models.ProductService, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/inventory", response_model=list[schemas.InventoryItemRead], tags=["Billing"])
def list_inventory(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.InventoryItem, skip, limit)


@app.post("/api/inventory", response_model=schemas.InventoryItemRead, tags=["Billing"])
def create_inventory(payload: schemas.InventoryItemCreate, db: Session = Depends(get_db), current_user=_BillingWriteDep):
    return crud.create_record(db, models.InventoryItem, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/invoices", response_model=list[schemas.InvoiceRead], tags=["Billing"])
def list_invoices(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_BillingReadDep):
    return crud.list_records(db, models.Invoice, skip, limit)


@app.post("/api/invoices", response_model=schemas.InvoiceRead, tags=["Billing"])
def create_invoice(payload: schemas.InvoiceCreate, db: Session = Depends(get_db), current_user=_BillingWriteDep):
    return crud.create_record(db, models.Invoice, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/payments", response_model=list[schemas.PaymentRead], tags=["Billing"])
def list_payments(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_BillingReadDep):
    return crud.list_records(db, models.Payment, skip, limit)


@app.post("/api/payments", response_model=schemas.PaymentRead, tags=["Billing"])
def create_payment(payload: schemas.PaymentCreate, db: Session = Depends(get_db), current_user=_BillingWriteDep):
    return crud.create_record(db, models.Payment, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/cash-sessions", response_model=list[schemas.CashSessionRead], tags=["Billing"])
def list_cash_sessions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(require_permission("cash.manage"))):
    return crud.list_records(db, models.CashSession, skip, limit)


@app.post("/api/cash-sessions", response_model=schemas.CashSessionRead, tags=["Billing"])
def create_cash_session(payload: schemas.CashSessionCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("cash.manage"))):
    return crud.create_record(db, models.CashSession, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/print-jobs", response_model=list[schemas.PrintJobRead], tags=["Billing"])
def list_print_jobs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.PrintJob, skip, limit)


@app.post("/api/print-jobs/tickets", response_model=schemas.PrintJobRead, tags=["Billing"])
def create_ticket_print_job(payload: schemas.PrintTicketRequest, db: Session = Depends(get_db), current_user=Depends(require_any_permission("cash.manage", "billing.manage"))):
    if not payload.requested_by_id:
        payload.requested_by_id = current_user.id
    return imaging_services.create_ticket_print_job(db, payload)


# ===========================================================================
# CRM
# ===========================================================================


@app.get("/api/leads", response_model=list[schemas.CRMLeadRead], tags=["CRM"])
def list_leads(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.CRMLead, skip, limit)


@app.post("/api/leads", response_model=schemas.CRMLeadRead, tags=["CRM"])
def create_lead(payload: schemas.CRMLeadCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.create_record(db, models.CRMLead, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/marketing-campaigns", response_model=list[schemas.MarketingCampaignRead], tags=["CRM"])
def list_campaigns(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.MarketingCampaign, skip, limit)


@app.post("/api/marketing-campaigns", response_model=schemas.MarketingCampaignRead, tags=["CRM"])
def create_campaign(payload: schemas.MarketingCampaignCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.create_record(db, models.MarketingCampaign, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/messages", response_model=list[schemas.MessageLogRead], tags=["CRM"])
def list_messages(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.MessageLog, skip, limit)


@app.post("/api/messages", response_model=schemas.MessageLogRead, tags=["CRM"])
def create_message(payload: schemas.MessageLogCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.create_record(db, models.MessageLog, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Telemedicina
# ===========================================================================


@app.get("/api/telemedicine-sessions", response_model=list[schemas.TelemedicineSessionRead], tags=["Telemedicine"])
def list_telemedicine_sessions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(require_any_permission("telemedicine.manage", "appointments.manage"))):
    return crud.list_records(db, models.TelemedicineSession, skip, limit)


@app.post("/api/telemedicine-sessions", response_model=schemas.TelemedicineSessionRead, tags=["Telemedicine"])
def create_telemedicine_session(payload: schemas.TelemedicineSessionCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("telemedicine.manage"))):
    return crud.create_record(db, models.TelemedicineSession, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Hospitalizacion
# ===========================================================================


_HospitalReadDep = Depends(require_any_permission("hospital.manage", "patients.read"))
_HospitalWriteDep = Depends(require_permission("hospital.manage"))


@app.get("/api/rooms", response_model=list[schemas.RoomRead], tags=["Hospitalization"])
def list_rooms(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_HospitalReadDep):
    return crud.list_records(db, models.Room, skip, limit)


@app.post("/api/rooms", response_model=schemas.RoomRead, tags=["Hospitalization"])
def create_room(payload: schemas.RoomCreate, db: Session = Depends(get_db), current_user=_HospitalWriteDep):
    return crud.create_record(db, models.Room, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/beds", response_model=list[schemas.BedRead], tags=["Hospitalization"])
def list_beds(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_HospitalReadDep):
    return crud.list_records(db, models.Bed, skip, limit)


@app.post("/api/beds", response_model=schemas.BedRead, tags=["Hospitalization"])
def create_bed(payload: schemas.BedCreate, db: Session = Depends(get_db), current_user=_HospitalWriteDep):
    return crud.create_record(db, models.Bed, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/hospital-admissions", response_model=list[schemas.HospitalAdmissionRead], tags=["Hospitalization"])
def list_hospital_admissions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_HospitalReadDep):
    return crud.list_records(db, models.HospitalAdmission, skip, limit)


@app.post("/api/hospital-admissions", response_model=schemas.HospitalAdmissionRead, tags=["Hospitalization"])
def create_hospital_admission(payload: schemas.HospitalAdmissionCreate, db: Session = Depends(get_db), current_user=_HospitalWriteDep):
    return crud.create_record(db, models.HospitalAdmission, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/nursing-notes", response_model=list[schemas.NursingNoteRead], tags=["Hospitalization"])
def list_nursing_notes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_HospitalReadDep):
    return crud.list_records(db, models.NursingNote, skip, limit)


@app.post("/api/nursing-notes", response_model=schemas.NursingNoteRead, tags=["Hospitalization"])
def create_nursing_note(payload: schemas.NursingNoteCreate, db: Session = Depends(get_db), current_user=_HospitalWriteDep):
    return crud.create_record(db, models.NursingNote, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/medical-orders", response_model=list[schemas.MedicalOrderRead], tags=["Hospitalization"])
def list_medical_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_HospitalReadDep):
    return crud.list_records(db, models.MedicalOrder, skip, limit)


@app.post("/api/medical-orders", response_model=schemas.MedicalOrderRead, tags=["Hospitalization"])
def create_medical_order(payload: schemas.MedicalOrderCreate, db: Session = Depends(get_db), current_user=_HospitalWriteDep):
    return crud.create_record(db, models.MedicalOrder, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/discharge-summaries", response_model=list[schemas.DischargeSummaryRead], tags=["Hospitalization"])
def list_discharge_summaries(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=_HospitalReadDep):
    return crud.list_records(db, models.DischargeSummary, skip, limit)


@app.post("/api/discharge-summaries", response_model=schemas.DischargeSummaryRead, tags=["Hospitalization"])
def create_discharge_summary(payload: schemas.DischargeSummaryCreate, db: Session = Depends(get_db), current_user=_HospitalWriteDep):
    return crud.create_record(db, models.DischargeSummary, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Plantillas clinicas
# ===========================================================================


@app.get("/api/clinical-templates", response_model=list[schemas.ClinicalTemplateRead], tags=["Clinical Templates"])
def list_clinical_templates(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.ClinicalTemplate, skip, limit)


@app.post("/api/clinical-templates", response_model=schemas.ClinicalTemplateRead, tags=["Clinical Templates"])
def create_clinical_template(payload: schemas.ClinicalTemplateCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("clinical_templates.manage"))):
    return crud.create_record(db, models.ClinicalTemplate, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Support
# ===========================================================================


@app.get("/api/support-tickets", response_model=list[schemas.SupportTicketRead], tags=["Support"])
def list_support_tickets(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.SupportTicket, skip, limit)


@app.post("/api/support-tickets", response_model=schemas.SupportTicketRead, tags=["Support"])
def create_support_ticket(payload: schemas.SupportTicketCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.create_record(db, models.SupportTicket, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Integrations / AI Runtime
# ===========================================================================


@app.get("/api/integration-settings", response_model=list[schemas.IntegrationSettingRead], tags=["Integrations"])
def list_integration_settings(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(require_permission("integrations.manage"))):
    return crud.list_records(db, models.IntegrationSetting, skip, limit)


@app.post("/api/integration-settings", response_model=schemas.IntegrationSettingRead, tags=["Integrations"])
def create_integration_setting(payload: schemas.IntegrationSettingCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("integrations.manage"))):
    return crud.create_record(db, models.IntegrationSetting, payload.model_dump(), audit_user_id=current_user.id)


@app.get("/api/integrations/readiness", response_model=list[schemas.IntegrationReadiness], tags=["Integrations"])
def get_integration_readiness(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return clinical_services.integration_readiness(db)


@app.get("/api/ai-runtime-settings", response_model=list[schemas.AiRuntimeSettingRead], tags=["AI Runtime"])
def list_ai_runtime_settings(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return crud.list_records(db, models.AiRuntimeSetting, skip, limit)


@app.get("/api/ai-runtime/health", tags=["AI Runtime"])
def ai_runtime_health():
    """Estado del runtime IA - publico para permitir diagnostico desde frontend sin login."""
    return imaging_services.ai_runtime_health()


@app.post("/api/ai-runtime-settings", response_model=schemas.AiRuntimeSettingRead, tags=["AI Runtime"])
def create_ai_runtime_setting(payload: schemas.AiRuntimeSettingCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("integrations.manage"))):
    return crud.create_record(db, models.AiRuntimeSetting, payload.model_dump(), audit_user_id=current_user.id)


# ===========================================================================
# Research ETL / Audit
# ===========================================================================


@app.get("/api/data-export-jobs", response_model=list[schemas.DataExportJobRead], tags=["Research ETL"])
def list_data_export_jobs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(require_permission("research_exports.manage"))):
    return crud.list_records(db, models.DataExportJob, skip, limit)


@app.post("/api/data-export-jobs", response_model=schemas.DataExportJobRead, tags=["Research ETL"])
def create_data_export_job(payload: schemas.DataExportJobCreate, db: Session = Depends(get_db), current_user=Depends(require_permission("research_exports.manage"))):
    if not payload.requested_by_id:
        payload.requested_by_id = current_user.id
    return clinical_services.create_data_export_job(db, payload)


@app.get("/api/audit-logs", response_model=list[schemas.AuditLogRead], tags=["Audit"])
def list_audit_logs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user=Depends(require_permission("users.manage"))):
    return db.query(models.AuditLog).order_by(models.AuditLog.id.desc()).offset(skip).limit(limit).all()
