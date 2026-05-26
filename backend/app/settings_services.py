import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import UploadFile
from sqlalchemy.orm import Session

from . import clinical_services, crud, models, schemas


DEFAULT_API_BASE_URL = "https://attempt-vii-perception-forward.trycloudflare.com"
GOOGLE_CALENDAR_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"


def get_default_settings() -> dict[str, Any]:
    return {
        "general": {
            "clinic_name": "Clinica DelMat",
            "legal_name": "Clinica DelMat SAC",
            "tax_id": "RUC-00000000001",
            "address": "Av. Salud 123, Lima",
            "phone": "+51 999 000 000",
            "email": "admin@delmat.local",
            "website": "https://delmat.local",
            "brand_color": "#1C6F8A",
            "logo_url": "/brand/logo-delmat-horizontal.png",
            "api_base_url": DEFAULT_API_BASE_URL,
        },
        "branches": [],
        "staff": {
            "roles": ["Administrador", "Medico", "Enfermeria", "Recepcion", "Caja"],
            "permission_matrix": {},
            "availability": [],
        },
        "clinical": {
            "active_specialties": ["Medicina general", "Pediatria", "Cardiologia", "Ginecologia", "Hospitalizacion"],
            "template_editors": {"anamnesis": "", "evolucion": "", "receta": ""},
            "catalogs": {"cie10": True, "cups": True, "vademecum": True},
            "labels": {
                "acquisition_channels": ["Facebook", "Google", "WhatsApp", "Referido", "Web", "Presencial"],
                "patient": ["VIP", "Pediatria", "Cronico", "Control anual"],
                "appointment": ["Primera vez", "Control", "Teleconsulta", "Urgente"],
                "cancellation": ["No asistio", "Reprogramada", "Seguro pendiente"],
                "packages": ["Chequeo preventivo", "Paquete cardiologico"],
                "tasks": ["Administrativo", "Clinico", "Facturacion"],
                "contracts": ["Convenio empresa", "Aseguradora"],
                "cash_accounts": ["Caja principal", "BCP", "Yape"],
                "payment_methods": ["Efectivo", "Tarjeta", "Transferencia"],
                "articles": ["Insumos", "Medicamentos"],
                "payments": ["Pagado", "Pendiente", "Deuda"],
            },
        },
        "agenda": {
            "appointment_types": [
                {"name": "Presencial", "duration_minutes": 30, "price": 150, "enabled": True},
                {"name": "Telemedicina", "duration_minutes": 30, "price": 120, "enabled": True},
                {"name": "Domicilio", "duration_minutes": 60, "price": 250, "enabled": False},
            ],
            "reminders": {"sms": False, "email": True, "whatsapp": True, "minutes_before": 1440},
            "google_calendar": {
                "status": "pendiente",
                "calendar_id": "primary",
                "client_id": "",
                "client_secret": "",
                "redirect_uri": f"{DEFAULT_API_BASE_URL}/api/settings/google-calendar/oauth/callback",
            },
            "online_booking": {
                "enabled": True,
                "in_person": True,
                "online_consultation": False,
                "callback": False,
                "ask_question": False,
                "document_request": False,
                "confirmation_method": "email",
                "required_patient_data": {"name": True, "phone": True, "email": False},
                "general_link": f"{DEFAULT_API_BASE_URL}/patient/book",
                "patient_account_link": f"{DEFAULT_API_BASE_URL}/patient/account",
            },
        },
        "billing": {
            "insurance_plans": [],
            "private_rates": [],
            "taxes": [{"name": "IGV", "rate": 18, "enabled": True}],
            "invoice_series": [{"type": "boleta", "prefix": "B001"}, {"type": "factura", "prefix": "F001"}],
        },
        "integrations": {
            "api_base_url": DEFAULT_API_BASE_URL,
            "items": [],
        },
        "modules": {},
    }


def get_settings_bundle(db: Session, organization_id: int = 1) -> dict[str, Any]:
    organization = get_organization(db, organization_id)
    bundle = get_default_settings()
    bundle["general"].update(
        {
            "clinic_name": organization.name,
            "legal_name": organization.legal_name,
            "tax_id": organization.tax_id,
            "phone": organization.phone,
            "email": organization.email,
            "brand_color": organization.brand_color,
        }
    )
    bundle["modules"] = dict(organization.feature_flags or {})

    for section in ("general", "staff", "clinical", "agenda", "billing", "integrations", "modules"):
        config = get_config_section(db, organization_id, section)
        if config:
            if isinstance(bundle.get(section), dict):
                bundle[section].update(config)
            else:
                bundle[section] = config

    bundle["branches"] = build_branch_settings(db, organization_id)
    bundle["staff"]["roles"] = build_role_settings(db, organization_id, bundle["staff"].get("permission_matrix", {}))
    bundle["clinical"]["templates"] = build_template_settings(db, organization_id)
    bundle["integrations"]["items"] = build_integration_settings(db, organization_id)
    google = get_google_calendar_config(db, organization_id)
    if google:
        bundle["agenda"]["google_calendar"].update(google)
    return sanitize_settings_bundle(bundle)


def update_settings_bundle(db: Session, payload: schemas.AdvancedSettingsPayload, organization_id: int = 1) -> dict[str, Any]:
    organization = get_organization(db, organization_id)
    if payload.general:
        apply_general_settings(db, organization, payload.general)
    if payload.modules:
        organization.feature_flags = payload.modules
        upsert_config_section(db, organization_id, "modules", payload.modules)
    if payload.branches:
        apply_branch_settings(db, organization_id, payload.branches)
    if payload.staff:
        upsert_config_section(db, organization_id, "staff", payload.staff)
    if payload.clinical:
        upsert_config_section(db, organization_id, "clinical", payload.clinical)
    if payload.agenda:
        apply_agenda_settings(db, organization_id, payload.agenda)
    if payload.billing:
        upsert_config_section(db, organization_id, "billing", payload.billing)
    if payload.integrations:
        apply_integration_settings(db, organization_id, payload.integrations)

    db.commit()
    crud.create_audit_log(
        db,
        action="update_advanced_settings",
        entity_name="ClinicConfiguration",
        entity_id=str(organization_id),
        after_data=sanitize_settings_bundle(payload.model_dump()),
    )
    return get_settings_bundle(db, organization_id)


def get_organization(db: Session, organization_id: int) -> models.Organization:
    organization = db.query(models.Organization).filter(models.Organization.id == organization_id).first()
    if organization:
        return organization
    return db.query(models.Organization).order_by(models.Organization.id.asc()).first()


def get_config_section(db: Session, organization_id: int, section: str) -> dict[str, Any]:
    record = (
        db.query(models.ClinicConfiguration)
        .filter(
            models.ClinicConfiguration.organization_id == organization_id,
            models.ClinicConfiguration.section == section,
            models.ClinicConfiguration.branch_id.is_(None),
            models.ClinicConfiguration.deleted_at.is_(None),
        )
        .order_by(models.ClinicConfiguration.id.desc())
        .first()
    )
    return dict(record.config or {}) if record else {}


def upsert_config_section(db: Session, organization_id: int, section: str, config: dict[str, Any]) -> models.ClinicConfiguration:
    record = (
        db.query(models.ClinicConfiguration)
        .filter(
            models.ClinicConfiguration.organization_id == organization_id,
            models.ClinicConfiguration.section == section,
            models.ClinicConfiguration.branch_id.is_(None),
            models.ClinicConfiguration.deleted_at.is_(None),
        )
        .first()
    )
    if not record:
        record = models.ClinicConfiguration(organization_id=organization_id, section=section, config={})
        db.add(record)
    record.config = config
    record.status = "activo"
    db.flush()
    return record


def apply_general_settings(db: Session, organization: models.Organization, general: dict[str, Any]) -> None:
    mapping = {
        "clinic_name": "name",
        "legal_name": "legal_name",
        "tax_id": "tax_id",
        "phone": "phone",
        "email": "email",
        "brand_color": "brand_color",
    }
    for source, target in mapping.items():
        if source in general:
            setattr(organization, target, general[source])
    stored_general = get_config_section(db, organization.id, "general")
    stored_general.update(general)
    upsert_config_section(db, organization.id, "general", stored_general)


def apply_branch_settings(db: Session, organization_id: int, branches: list[dict[str, Any]]) -> None:
    schedule_config: dict[str, Any] = {"items": []}
    for branch_data in branches:
        branch_id = branch_data.get("id")
        branch = db.query(models.ClinicBranch).filter(models.ClinicBranch.id == branch_id).first() if branch_id else None
        if not branch:
            branch = models.ClinicBranch(organization_id=organization_id, name=branch_data.get("name") or "Nueva sede")
            db.add(branch)
        for key in ("name", "code", "address", "phone", "timezone", "is_active"):
            if key in branch_data:
                setattr(branch, key, branch_data[key])
        db.flush()
        schedule_config["items"].append({"branch_id": branch.id, "hours": branch_data.get("hours", "")})
    upsert_config_section(db, organization_id, "branch_schedules", schedule_config)


def apply_agenda_settings(db: Session, organization_id: int, agenda: dict[str, Any]) -> None:
    agenda_copy = dict(agenda)
    google_payload = dict(agenda_copy.get("google_calendar") or {})
    if google_payload:
        upsert_google_calendar_integration(db, organization_id, google_payload)
        agenda_copy["google_calendar"] = sanitize_google_config(google_payload)
    upsert_config_section(db, organization_id, "agenda", agenda_copy)


def apply_integration_settings(db: Session, organization_id: int, integrations: dict[str, Any]) -> None:
    upsert_config_section(db, organization_id, "integrations", integrations)
    for item in integrations.get("items", []):
        provider = item.get("provider") or item.get("name")
        if not provider:
            continue
        setting = (
            db.query(models.IntegrationSetting)
            .filter(models.IntegrationSetting.organization_id == organization_id, models.IntegrationSetting.provider == provider)
            .first()
        )
        if not setting:
            setting = models.IntegrationSetting(
                organization_id=organization_id,
                provider=provider,
                integration_type=item.get("integration_type") or item.get("key") or provider.lower().replace(" ", "_"),
            )
            db.add(setting)
        setting.status = "activo" if item.get("enabled") else "pendiente"
        setting.config = {k: v for k, v in item.items() if k not in {"client_secret", "secret"}}


def build_branch_settings(db: Session, organization_id: int) -> list[dict[str, Any]]:
    schedule_items = {item.get("branch_id"): item for item in get_config_section(db, organization_id, "branch_schedules").get("items", [])}
    branches = db.query(models.ClinicBranch).filter(models.ClinicBranch.organization_id == organization_id).order_by(models.ClinicBranch.id.asc()).all()
    return [
        {
            "id": branch.id,
            "name": branch.name,
            "code": branch.code,
            "address": branch.address,
            "phone": branch.phone,
            "timezone": branch.timezone,
            "is_active": branch.is_active,
            "hours": schedule_items.get(branch.id, {}).get("hours", "Lun-Vie 08:00-18:00"),
        }
        for branch in branches
    ]


def build_role_settings(db: Session, organization_id: int, permission_matrix: dict[str, Any]) -> list[dict[str, Any]]:
    roles = db.query(models.Role).filter(models.Role.organization_id == organization_id).order_by(models.Role.id.asc()).all()
    return [
        {
            "id": role.id,
            "name": role.name,
            "scope": role.scope,
            "permissions": permission_matrix.get(role.name, {"read": True, "edit": role.name != "Paciente", "delete": role.name in {"Superadministrador", "Administrador de clinica"}}),
        }
        for role in roles
    ]


def build_template_settings(db: Session, organization_id: int) -> list[dict[str, Any]]:
    templates = db.query(models.ClinicalTemplate).filter(models.ClinicalTemplate.organization_id == organization_id).order_by(models.ClinicalTemplate.id.asc()).all()
    return [
        {
            "id": template.id,
            "code": template.code,
            "name": template.name,
            "specialty": template.specialty,
            "renderer": template.renderer,
            "schema_json": template.schema_json,
            "is_active": template.is_active,
        }
        for template in templates
    ]


def build_integration_settings(db: Session, organization_id: int) -> list[dict[str, Any]]:
    settings = db.query(models.IntegrationSetting).filter(models.IntegrationSetting.organization_id == organization_id).order_by(models.IntegrationSetting.id.asc()).all()
    return [
        {
            "id": setting.id,
            "provider": setting.provider,
            "integration_type": setting.integration_type,
            "status": setting.status,
            "enabled": setting.status == "activo",
            "config": sanitize_integration_config(setting.config or {}),
        }
        for setting in settings
    ]


def upsert_google_calendar_integration(db: Session, organization_id: int, google_payload: dict[str, Any]) -> models.IntegrationSetting:
    setting = (
        db.query(models.IntegrationSetting)
        .filter(models.IntegrationSetting.organization_id == organization_id, models.IntegrationSetting.integration_type == "calendar")
        .first()
    )
    if not setting:
        setting = models.IntegrationSetting(organization_id=organization_id, provider="Google Calendar/Meet", integration_type="calendar")
        db.add(setting)
    existing = dict(setting.config or {})
    incoming = dict(google_payload)
    if incoming.get("client_secret") in {"", "********", "••••••••"}:
        incoming.pop("client_secret", None)
    existing.update(incoming)
    existing.setdefault("scopes", GOOGLE_CALENDAR_SCOPES)
    existing.setdefault("calendar_id", "primary")
    setting.config = existing
    setting.status = incoming.get("status") or setting.status or "pendiente"
    return setting


def get_google_calendar_config(db: Session, organization_id: int) -> dict[str, Any]:
    setting = (
        db.query(models.IntegrationSetting)
        .filter(models.IntegrationSetting.organization_id == organization_id, models.IntegrationSetting.integration_type == "calendar")
        .order_by(models.IntegrationSetting.id.desc())
        .first()
    )
    if not setting:
        return {}
    config = dict(setting.config or {})
    config["status"] = setting.status
    return sanitize_google_config(config)


def sanitize_settings_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    sanitized = dict(bundle)
    if isinstance(sanitized.get("agenda"), dict):
        agenda = dict(sanitized["agenda"])
        if isinstance(agenda.get("google_calendar"), dict):
            agenda["google_calendar"] = sanitize_google_config(agenda["google_calendar"])
        sanitized["agenda"] = agenda
    return sanitized


def sanitize_google_config(config: dict[str, Any]) -> dict[str, Any]:
    clean = dict(config)
    if clean.get("client_secret"):
        clean["client_secret"] = "********"
        clean["has_client_secret"] = True
    else:
        clean["has_client_secret"] = False
    for key in ("access_token", "refresh_token"):
        if clean.get(key):
            clean[key] = "********"
    return clean


def sanitize_integration_config(config: dict[str, Any]) -> dict[str, Any]:
    clean = dict(config)
    for key in ("client_secret", "secret", "password", "token", "access_token", "refresh_token"):
        if clean.get(key):
            clean[key] = "********"
    return clean


async def upload_logo(db: Session, organization_id: int, file: UploadFile) -> dict[str, Any]:
    organization = get_organization(db, organization_id)
    filename = clinical_services.sanitize_filename(file.filename or "logo.png")
    storage_root = Path(os.getenv("FILE_STORAGE_PATH", "./backend/storage"))
    target_dir = storage_root / "settings" / "logos"
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{organization.id}_{filename}"
    with target_path.open("wb") as destination:
        while chunk := await file.read(1024 * 1024):
            destination.write(chunk)
    logo_url = f"/storage/settings/logos/{target_path.name}"
    general = get_config_section(db, organization.id, "general")
    general["logo_url"] = logo_url
    general["logo_storage_path"] = str(target_path)
    upsert_config_section(db, organization.id, "general", general)
    db.commit()
    return {"logo_url": logo_url, "settings": get_settings_bundle(db, organization.id)}


def start_google_oauth(db: Session, payload: schemas.GoogleOAuthStartRequest) -> schemas.GoogleOAuthStartResponse:
    organization = get_organization(db, payload.organization_id)
    bundle = get_settings_bundle(db, organization.id)
    google_raw = get_raw_google_calendar_config(db, organization.id)
    api_base_url = payload.api_base_url or bundle.get("integrations", {}).get("api_base_url") or bundle.get("general", {}).get("api_base_url") or DEFAULT_API_BASE_URL
    redirect_uri = payload.redirect_uri or google_raw.get("redirect_uri") or f"{api_base_url.rstrip('/')}/api/settings/google-calendar/oauth/callback"
    client_id = google_raw.get("client_id")
    if not client_id:
        return schemas.GoogleOAuthStartResponse(
            status="needs_credentials",
            mode="configuration_required",
            redirect_uri=redirect_uri,
            scopes=GOOGLE_CALENDAR_SCOPES,
            detail="Ingrese Client ID y Client Secret de Google Cloud Console para generar autorizacion OAuth real.",
        )
    state = secrets.token_urlsafe(24)
    google_raw["last_oauth_state"] = state
    google_raw["redirect_uri"] = redirect_uri
    upsert_google_calendar_integration(db, organization.id, google_raw)
    db.commit()
    authorization_url = f"{GOOGLE_AUTH_URL}?{urlencode({'client_id': client_id, 'redirect_uri': redirect_uri, 'response_type': 'code', 'scope': ' '.join(GOOGLE_CALENDAR_SCOPES), 'access_type': 'offline', 'include_granted_scopes': 'true', 'prompt': 'consent', 'state': state})}"
    return schemas.GoogleOAuthStartResponse(
        status="authorization_ready",
        mode="oauth",
        authorization_url=authorization_url,
        redirect_uri=redirect_uri,
        scopes=GOOGLE_CALENDAR_SCOPES,
        detail="Abra la URL de autorizacion para conectar Google Calendar.",
    )


def get_raw_google_calendar_config(db: Session, organization_id: int) -> dict[str, Any]:
    setting = (
        db.query(models.IntegrationSetting)
        .filter(models.IntegrationSetting.organization_id == organization_id, models.IntegrationSetting.integration_type == "calendar")
        .order_by(models.IntegrationSetting.id.desc())
        .first()
    )
    return dict(setting.config or {}) if setting else {}


def _sanitize_oauth_error(message: str) -> str:
    """Evita filtrar client_secret en el campo oauth_error."""
    text = str(message or "")
    sensitive_keys = ("client_secret", "access_token", "refresh_token", "Authorization")
    if any(key in text for key in sensitive_keys):
        return "Error en intercambio de token OAuth (detalle omitido por seguridad)."
    return text[:500]


def handle_google_oauth_callback(
    db: Session, code: str | None, state: str | None, error: str | None, organization_id: int = 1
) -> dict[str, Any]:
    """Maneja el callback OAuth de Google Calendar.

    Auditoria 2026-05-26:
    - VALIDA el `state` contra el guardado para mitigar CSRF.
    - Sanitiza mensajes de error para no filtrar client_secret.
    """
    organization = get_organization(db, organization_id)
    google_raw = get_raw_google_calendar_config(db, organization.id)
    redirect_uri = google_raw.get("redirect_uri") or f"{DEFAULT_API_BASE_URL}/api/settings/google-calendar/oauth/callback"

    # ---- Validacion CSRF: state debe coincidir con el emitido en /oauth/start ----
    expected_state = google_raw.get("last_oauth_state")
    if expected_state and (not state or state != expected_state):
        google_raw["oauth_status"] = "invalid_state"
        google_raw["oauth_error"] = "El parametro 'state' no coincide con el emitido (posible CSRF)."
        google_raw.pop("last_oauth_state", None)  # invalida el state usado
        upsert_google_calendar_integration(db, organization.id, google_raw)
        db.commit()
        return {
            "status": "invalid_state",
            "detail": "El parametro 'state' del callback OAuth no coincide. Se rechazo por seguridad.",
        }

    # Una vez validado, descarta el state para evitar reutilizacion
    if expected_state:
        google_raw.pop("last_oauth_state", None)

    if error:
        google_raw["oauth_error"] = _sanitize_oauth_error(error)
        google_raw["oauth_status"] = "error"
        status_value = "error"
    elif code and google_raw.get("client_id") and google_raw.get("client_secret"):
        try:
            token_response = httpx.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": google_raw["client_id"],
                    "client_secret": google_raw["client_secret"],
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
                timeout=20,
            )
            token_response.raise_for_status()
            token_payload = token_response.json()
            google_raw.update(
                {
                    "access_token": token_payload.get("access_token"),
                    "refresh_token": token_payload.get("refresh_token") or google_raw.get("refresh_token"),
                    "token_type": token_payload.get("token_type"),
                    "expires_in": token_payload.get("expires_in"),
                    "scope": token_payload.get("scope"),
                    "last_authorized_at": datetime.now(timezone.utc).isoformat(),
                    "oauth_status": "connected",
                    "status": "activo",
                }
            )
            status_value = "connected"
        except Exception as exc:
            google_raw["oauth_status"] = "token_exchange_error"
            google_raw["oauth_error"] = _sanitize_oauth_error(str(exc))
            status_value = "token_exchange_error"
    elif code:
        google_raw["authorization_code_received"] = True
        google_raw["oauth_status"] = "missing_client_secret"
        status_value = "missing_client_secret"
    else:
        google_raw["oauth_status"] = "missing_code"
        status_value = "missing_code"

    google_raw["last_state"] = state
    upsert_google_calendar_integration(db, organization.id, google_raw)
    db.commit()
    return {
        "status": status_value,
        "detail": "Callback recibido. Token conectado si Google devolvio credenciales validas.",
    }


def test_google_calendar_sync(db: Session, payload: schemas.GoogleCalendarTestSyncRequest) -> schemas.GoogleCalendarTestSyncResponse:
    if payload.appointment_id:
        appointment = crud.get_record(db, models.Appointment, payload.appointment_id)
        sync_payload = schemas.GoogleCalendarSyncRequest(google_calendar_id=payload.google_calendar_id, create_meet=payload.create_meet)
        synced = clinical_services.sync_appointment_to_google(db, appointment.id, sync_payload)
        return schemas.GoogleCalendarTestSyncResponse(
            status=synced.sync_status,
            mode="real_oauth" if synced.sync_status == "synced" else "configuration_required",
            appointment_id=synced.id,
            google_calendar_event_id=synced.google_calendar_event_id,
            google_meet_link=synced.google_meet_link,
            detail=synced.sync_error_message or "Sincronizacion real ejecutada contra Google Calendar.",
        )
    return schemas.GoogleCalendarTestSyncResponse(
        status="ready",
        mode="configuration_required",
        detail="Configuracion lista. Envie appointment_id para probar sincronizacion real; requiere OAuth conectado.",
    )
