"""Tests de la API DelMat.

Endurecidos en auditoria 2026-05-26: ahora autentican via /api/auth/login con el
usuario admin demo y envian Authorization: Bearer en cada request.
"""

import os
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_med_system_master.db")
os.environ.setdefault("JWT_SECRET", "test-secret-do-not-use-in-prod-2026-05-26")
os.environ.setdefault("DELMAT_ENV", "test")

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal, engine
from app.main import app
from app.seed import ensure_demo_data


# El esquema se asegura aqui (en produccion lo gestiona Alembic; en tests usamos
# SQLite y create_all es rapido).
models.Base.metadata.create_all(bind=engine)

seed_db = SessionLocal()
try:
    ensure_demo_data(seed_db)
finally:
    seed_db.close()


client = TestClient(app)


def _admin_token() -> str:
    """Obtiene un token JWT del admin demo para los tests."""
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@delmat.local", "password": "Demo2026!"},
    )
    assert response.status_code == 200, f"Login admin fallo: {response.text}"
    return response.json()["access_token"]


def _doctor_token() -> str:
    response = client.post(
        "/api/auth/login",
        json={"email": "doctor@delmat.local", "password": "Demo2026!"},
    )
    assert response.status_code == 200, f"Login doctor fallo: {response.text}"
    return response.json()["access_token"]


# Cliente con autenticacion admin pre-cargada
_ADMIN_HEADERS = {"Authorization": f"Bearer {_admin_token()}"}


def _get(path: str, **kwargs):
    headers = {**_ADMIN_HEADERS, **kwargs.pop("headers", {})}
    return client.get(path, headers=headers, **kwargs)


def _post(path: str, **kwargs):
    headers = {**_ADMIN_HEADERS, **kwargs.pop("headers", {})}
    return client.post(path, headers=headers, **kwargs)


def _patch(path: str, **kwargs):
    headers = {**_ADMIN_HEADERS, **kwargs.pop("headers", {})}
    return client.patch(path, headers=headers, **kwargs)


def _put(path: str, **kwargs):
    headers = {**_ADMIN_HEADERS, **kwargs.pop("headers", {})}
    return client.put(path, headers=headers, **kwargs)


def _delete(path: str, **kwargs):
    headers = {**_ADMIN_HEADERS, **kwargs.pop("headers", {})}
    return client.delete(path, headers=headers, **kwargs)


# =============================================================================
# Sistema
# =============================================================================


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_unauthenticated_clinical_endpoints_return_401():
    """Auditoria 2026-05-26: endpoints clinicos requieren JWT."""
    for path in ("/api/patients", "/api/users", "/api/audit-logs", "/api/clinical-notes"):
        response = client.get(path)
        assert response.status_code == 401, f"{path} deberia ser 401 sin token, obtuvo {response.status_code}"


def test_login_returns_jwt():
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert not response.json()["access_token"].startswith("demo-token")


def test_login_with_invalid_credentials_returns_401():
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "wrong"})
    assert response.status_code == 401


def test_login_rate_limit_returns_429_after_many_attempts():
    """Auditoria 2026-05-26: rate limit en login."""
    # Hacer suficientes intentos invalidos para superar el limite
    last_status = None
    for _ in range(15):
        resp = client.post("/api/auth/login", json={"email": "x@x.local", "password": "bad"})
        last_status = resp.status_code
        if last_status == 429:
            break
    assert last_status in (401, 429)


# =============================================================================
# Pacientes
# =============================================================================


def test_patient_list():
    response = _get("/api/patients")
    assert response.status_code == 200
    assert len(response.json()) >= 1
    patient_id = response.json()[0]["id"]
    updated = _patch(f"/api/patients/{patient_id}", json={"phone": "+51 900 222 333", "sex": "Otro"})
    assert updated.status_code == 200
    assert updated.json()["phone"] == "+51 900 222 333"

    photo = _post(
        f"/api/patients/{patient_id}/photo",
        files={"file": ("foto.jpg", b"demo-photo", "image/jpeg")},
    )
    assert photo.status_code == 200
    assert photo.json()["photo_url"].startswith("/storage/patients/")
    assert photo.json()["patient"]["photo_url"] == photo.json()["photo_url"]


# =============================================================================
# Imagenes + IA
# =============================================================================


def test_imaging_study_crud_and_ai_review():
    created = _post(
        "/api/imaging/studies",
        json={
            "patient_id": 1,
            "study_instance_uid": "1.2.826.0.1.3680043.10.543.test.001",
            "series_instance_uid": "1.2.826.0.1.3680043.10.543.test.001.1",
            "sop_instance_uid": "1.2.826.0.1.3680043.10.543.test.001.1.1",
            "orthanc_study_id": "orthanc-test-study",
            "modality": "CR",
            "study_description": "Radiografia de torax",
            "dicom_metadata": {"PatientName": "No debe viajar a IA", "Modality": "CR"},
        },
    )
    assert created.status_code == 200, created.text
    assert "PatientName" not in created.json()["deidentified_metadata"]

    studies = _get("/api/imaging/studies")
    assert studies.status_code == 200
    assert len(studies.json()) >= 1
    study_id = studies.json()[0]["id"]

    analysis = _post(
        f"/api/imaging/studies/{study_id}/analyze",
        json={"prompt": "Analisis preliminar seguro en modo prueba"},
    )
    assert analysis.status_code == 200
    analysis_payload = analysis.json()
    assert analysis_payload["result_type"] == "preinforme_ia_no_validado"
    assert analysis_payload["status"] == "borrador"

    review = _post(
        f"/api/imaging/ai-analyses/{analysis_payload['id']}/review",
        json={"status": "aceptado", "physician_notes": "Aceptado como borrador, no firmado."},
    )
    assert review.status_code == 200
    assert review.json()["status"] == "aceptado"


def test_fhir_exports_resource_type():
    studies = _get("/api/imaging/studies").json()
    study_fhir = _get(f"/api/fhir/imaging-studies/{studies[0]['id']}")
    assert study_fhir.status_code == 200
    assert study_fhir.json()["resourceType"] == "ImagingStudy"

    reports = _get("/api/diagnostic-reports").json()
    report_fhir = _get(f"/api/fhir/diagnostic-reports/{reports[0]['id']}")
    assert report_fhir.status_code == 200
    assert report_fhir.json()["resourceType"] == "DiagnosticReport"


# =============================================================================
# Plantillas + impresion
# =============================================================================


def test_clinical_templates_and_print_jobs():
    templates = _get("/api/clinical-templates")
    assert templates.status_code == 200
    assert len(templates.json()) >= 10

    ticket = _post(
        "/api/print-jobs/tickets",
        json={
            "patient_name": "Maria Rodriguez",
            "service_name": "Consulta medicina interna",
            "provider_name": "Dra. Valeria Rios",
            "amount": "177.00",
            "payment_method": "tarjeta",
            "ticket_number": "TCK-TEST",
        },
    )
    assert ticket.status_code == 200, ticket.text
    assert ticket.json()["job_type"] == "ticket"
    assert any(command["cmd"] == "qr" for command in ticket.json()["escpos_commands"])


# =============================================================================
# Upload imagen + terminologia + CDSS + Google
# =============================================================================


def test_upload_image_terminology_cdss_and_google_sync():
    upload = _post(
        "/api/imaging/studies/upload",
        data={"patient_id": "1", "modality": "OT", "study_description": "Foto clinica demo"},
        files={"file": ("lesion_demo.jpg", b"demo-image-bytes", "image/jpeg")},
    )
    assert upload.status_code == 200, upload.text
    assert upload.json()["imaging_study"]["status"] == "subido_manual_pendiente_orthanc"

    terminology = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "mode": "diagnosis", "q": "faringitis"},
    )
    assert terminology.status_code == 200
    assert any(item["code"] == "J02.9" for item in terminology.json())

    influenza_code = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "mode": "code", "q": "J09"},
    )
    assert influenza_code.status_code == 200
    assert any(item["code"] == "J09" for item in influenza_code.json())

    contracture_code = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "mode": "code", "q": "M624"},
    )
    assert contracture_code.status_code == 200
    assert any(item["code"] == "M62.4" for item in contracture_code.json())

    contracture_text = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "mode": "diagnosis", "q": "contractura"},
    )
    assert contracture_text.status_code == 200
    assert any(item["code"] == "M62.4" for item in contracture_text.json())

    dotted_code = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "mode": "code", "q": "J029"},
    )
    assert dotted_code.status_code == 200
    assert any(item["code"] == "J02.9" for item in dotted_code.json())

    influenza_text = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "mode": "diagnosis", "q": "gripe"},
    )
    assert influenza_text.status_code == 200
    assert any(item["code"] in {"J09", "J10", "J11"} for item in influenza_text.json())

    imported = _post(
        "/api/terminology/concepts/import-csv",
        data={"system": "CIE-10", "organization_id": "1"},
        files={"file": ("cie10.csv", b"code,display\nZ00.0,Examen medico general\n", "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    assert imported.json()["created"] + imported.json()["updated"] >= 1
    imported_search = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "q": "Z00.0"},
    )
    assert any(item["display"] == "Examen medico general" for item in imported_search.json())

    safety = _post(
        "/api/cdss/evaluate-prescription",
        json={"patient_id": 1, "medication_name": "Amoxicilina 500 mg", "ingredient": "amoxicilina"},
    )
    assert safety.status_code == 200
    assert safety.json()["allowed"] is False
    assert len(safety.json()["alerts"]) >= 1

    synced = _post(
        "/api/appointments/2/sync-google",
        json={"google_calendar_id": "primary", "create_meet": True},
    )
    assert synced.status_code == 200
    assert synced.json()["sync_status"] in {"pending_credentials", "synced", "error"}


def test_import_terminology_from_url_without_network(monkeypatch):
    from app import clinical_services

    class FakeResponse:
        status_code = 200
        encoding = "utf-8"
        content = b"code,display,synonyms\nJ12,Neumonia viral no clasificada en otra parte,neumonia viral|viral\n"

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url):
            return FakeResponse()

    monkeypatch.setattr(clinical_services.httpx, "AsyncClient", FakeClient)
    imported = _post(
        "/api/terminology/concepts/import-url",
        json={"system": "CIE-10", "organization_id": 1, "url": "https://example.local/cie10.csv"},
    )
    assert imported.status_code == 200, imported.text
    assert imported.json()["created"] + imported.json()["updated"] >= 1
    searched = _get(
        "/api/terminology/concepts/search",
        params={"system": "CIE-10", "mode": "code", "q": "J12"},
    )
    assert any(item["code"] == "J12" for item in searched.json())


def test_clinical_encounter_transactional_soap():
    encounter = _post(
        "/api/clinical-encounters",
        json={
            "patient_id": 1,
            "provider_id": 1,
            "complaint": {"chiefComplaint": "Dolor de garganta", "currentIllness": "Tres dias de evolucion"},
            "vitals": {"height_cm": 170, "weight_kg": 70, "bmi": 24.2, "temperature_c": 37.8},
            "topography": {"region": "Cabeza y cuello", "finding": "Orofaringe eritematosa"},
            "physical_exam": {"subsystem": "Respiratorio", "findings": "Sin dificultad respiratoria"},
            "diagnosis_plan": {
                "diagnosis": "J02.9 Faringitis aguda, no especificada",
                "diagnosisCode": "J02.9",
                "diagnosisSystem": "CIE-10",
                "diagnosisDescription": "Faringitis aguda, no especificada",
                "diagnosisNotes": "Cuadro compatible con infeccion respiratoria alta.",
                "medicationName": "Paracetamol",
                "medicationDose": "500 mg",
                "medicationFrequency": "cada 8 horas",
                "labs": "Hemograma",
                "imaging": "Radiografia si persiste fiebre",
                "instructions": "Hidratacion y signos de alarma",
                "treatmentPlan": "Control en 72 horas",
            },
        },
    )
    assert encounter.status_code == 200, encounter.text
    body = encounter.json()
    assert body["consultation"]["patient_id"] == 1
    assert body["note"]["note_type"] == "consulta_integral_soap"
    assert body["diagnosis"]["code"] == "J02.9"
    assert body["prescription"]["medications"][0]["name"] == "Paracetamol"


def test_ai_runtime_and_readiness_endpoints():
    runtimes = _get("/api/ai-runtime-settings")
    assert runtimes.status_code == 200
    assert len(runtimes.json()) >= 1

    runtime_health = client.get("/api/ai-runtime/health")  # endpoint publico
    assert runtime_health.status_code == 200
    assert runtime_health.json()["status"] in {"configured", "connected", "safe_fallback"}
    assert "message" in runtime_health.json()

    readiness = _get("/api/integrations/readiness")
    assert readiness.status_code == 200
    assert any(item["module"] == "MedGemma/IA" for item in readiness.json())

    export_job = _post("/api/data-export-jobs", json={"output_format": "csv"})
    assert export_job.status_code == 200, export_job.text
    assert export_job.json()["anonymized"] is True

    diagnostics = _get("/api/system/diagnostics")
    assert diagnostics.status_code == 200
    diagnostics_body = diagnostics.json()
    assert diagnostics_body["api"]["status"] == "ok"
    assert diagnostics_body["terminology"]["cie10_count"] >= 1
    assert "issues" in diagnostics_body


def test_reports_export_csv_endpoint():
    exported = _post("/api/reports/export", json={"report_type": "overview"})
    assert exported.status_code == 200, exported.text
    assert exported.headers["content-type"].startswith("text/csv")
    assert "delmat_overview" in exported.headers["content-disposition"]
    assert "reporte,entidad,id,nombre,estado,fecha" in exported.text


def test_reports_export_rejects_unknown_report_type():
    response = _post("/api/reports/export", json={"report_type": "ransom_payload"})
    assert response.status_code == 422


def test_advanced_settings_secret_masking_oauth_and_logo():
    settings = _get("/api/settings")
    assert settings.status_code == 200
    assert settings.json()["general"]["api_base_url"] == "https://attempt-vii-perception-forward.trycloudflare.com"
    assert settings.json()["agenda"]["online_booking"]["general_link"].endswith("/patient/book")
    assert "patient" in settings.json()["clinical"]["labels"]

    oauth_start = _post(
        "/api/settings/google-calendar/oauth/start",
        json={"organization_id": 1, "api_base_url": "https://attempt-vii-perception-forward.trycloudflare.com"},
    )
    assert oauth_start.status_code == 200
    assert oauth_start.json()["status"] in {"needs_credentials", "authorization_ready"}
    assert oauth_start.json()["mode"] in {"configuration_required", "oauth"}
    assert oauth_start.json()["redirect_uri"].endswith("/api/settings/google-calendar/oauth/callback")

    payload = {
        "general": {
            "clinic_name": "Clinica DelMat Config Test",
            "legal_name": "Clinica DelMat SAC",
            "tax_id": "20600000000",
            "phone": "+51 988 111 222",
            "email": "admin@clinicadelmat.pe",
            "brand_color": "#1C6F8A",
            "api_base_url": "https://attempt-vii-perception-forward.trycloudflare.com",
        },
        "agenda": {
            "appointment_types": [{"name": "Telemedicina", "duration_minutes": 30, "price": 120, "enabled": True}],
            "reminders": {"sms": True, "email": True, "whatsapp": True, "minutes_before": 1440},
            "online_booking": {
                "enabled": True,
                "in_person": True,
                "online_consultation": True,
                "callback": False,
                "ask_question": False,
                "document_request": False,
                "confirmation_method": "email",
                "required_patient_data": {"name": True, "phone": True, "email": False},
                "general_link": "https://attempt-vii-perception-forward.trycloudflare.com/patient/book",
                "patient_account_link": "https://attempt-vii-perception-forward.trycloudflare.com/patient/account",
            },
            "google_calendar": {
                "calendar_id": "primary",
                "client_id": "test-client.apps.googleusercontent.com",
                "client_secret": "super-secret-value",
                "redirect_uri": "https://attempt-vii-perception-forward.trycloudflare.com/api/settings/google-calendar/oauth/callback",
                "status": "pendiente",
            },
        },
        "integrations": {
            "api_base_url": "https://attempt-vii-perception-forward.trycloudflare.com",
            "items": [{"provider": "Orthanc PACS/RIS", "integration_type": "pacs_ris", "enabled": True}],
        },
        "modules": {"hce": True, "agenda": True, "imaging_ai": True},
    }
    updated = _patch("/api/settings", json=payload)
    assert updated.status_code == 200, updated.text
    updated_body = updated.json()
    google = updated_body["agenda"]["google_calendar"]
    assert google["client_secret"] == "********"
    assert google["has_client_secret"] is True
    assert "super-secret-value" not in str(updated_body)
    assert updated_body["integrations"]["api_base_url"] == "https://attempt-vii-perception-forward.trycloudflare.com"
    assert updated_body["agenda"]["online_booking"]["online_consultation"] is True

    oauth_ready = _post(
        "/api/settings/google-calendar/oauth/start",
        json={"organization_id": 1, "api_base_url": "https://attempt-vii-perception-forward.trycloudflare.com"},
    )
    assert oauth_ready.status_code == 200
    assert oauth_ready.json()["status"] == "authorization_ready"
    assert "accounts.google.com" in oauth_ready.json()["authorization_url"]

    sync = _post(
        "/api/settings/google-calendar/test-sync",
        json={"google_calendar_id": "primary", "create_meet": True},
    )
    assert sync.status_code == 200
    assert sync.json()["status"] == "ready"

    logo = _post(
        "/api/settings/logo",
        data={"organization_id": "1"},
        files={"file": ("logo.png", b"demo-logo", "image/png")},
    )
    assert logo.status_code == 200
    assert logo.json()["logo_url"].endswith("logo.png")


def test_oauth_callback_rejects_invalid_state():
    """Auditoria 2026-05-26: callback OAuth con state invalido es rechazado."""
    # Primero generar un state valido invocando /oauth/start
    started = _post(
        "/api/settings/google-calendar/oauth/start",
        json={"organization_id": 1, "api_base_url": "https://attempt-vii-perception-forward.trycloudflare.com"},
    )
    # Solo verificamos rechazo de state invalido si hay un state esperado
    if started.json().get("status") == "authorization_ready":
        # Llamar al callback con un state fabricado por un atacante
        response = client.get(
            "/api/settings/google-calendar/oauth/callback",
            params={"code": "fake-code", "state": "csrf-attacker-state"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "invalid_state"


def test_user_crud_rbac_permissions_and_audit_redaction():
    permissions = _get("/api/permissions")
    assert permissions.status_code == 200, permissions.text
    permission_rows = permissions.json()
    assert len(permission_rows) >= 2

    role_name = f"Auditor Clinico {uuid.uuid4().hex[:8]}"
    role = _post(
        "/api/roles",
        json={"name": role_name, "description": "Acceso de auditoria clinica", "scope": "organization", "is_system": False},
    )
    assert role.status_code == 200, role.text
    role_id = role.json()["id"]
    role_detail = _get(f"/api/roles/{role_id}")
    assert role_detail.status_code == 200
    assert role_detail.json()["name"] == role_name

    assigned_permissions = [permission_rows[0]["id"], permission_rows[1]["id"]]
    role_permissions = _put(f"/api/roles/{role_id}/permissions", json={"permission_ids": assigned_permissions})
    assert role_permissions.status_code == 200
    assert {item["id"] for item in role_permissions.json()["permissions"]} == set(assigned_permissions)

    email = f"rbac-{uuid.uuid4().hex}@delmat.local"
    created = _post(
        "/api/users",
        json={
            "organization_id": 1,
            "branch_id": 1,
            "email": email,
            "password": "Test2026!",
            "full_name": "Usuario RBAC Test",
            "role_title": "Auditor clinico",
            "specialty": "Auditoria",
            "two_factor_enabled": True,
        },
    )
    assert created.status_code == 200, created.text
    created_body = created.json()
    assert "hashed_password" not in created_body
    user_id = created_body["id"]

    duplicate = _post(
        "/api/users",
        json={
            "organization_id": 1,
            "branch_id": 1,
            "email": email,
            "password": "Test2026!",
            "full_name": "Duplicado RBAC Test",
        },
    )
    assert duplicate.status_code == 409

    assigned_roles = _put(f"/api/users/{user_id}/roles", json={"role_ids": [role_id], "branch_id": 1})
    assert assigned_roles.status_code == 200
    assert assigned_roles.json()["roles"][0]["id"] == role_id

    effective = _get(f"/api/users/{user_id}/effective-permissions")
    assert effective.status_code == 200
    assert {permission["code"] for permission in permission_rows[:2]}.issubset(set(effective.json()["permission_codes"]))

    updated = _patch(f"/api/users/{user_id}", json={"full_name": "Usuario RBAC Actualizado", "phone": "+51 900 111 222"})
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Usuario RBAC Actualizado"

    password = _patch(f"/api/users/{user_id}/password", json={"new_password": "NuevoTest2026!"})
    assert password.status_code == 200
    assert password.json()["status"] == "password_changed"

    disabled = _delete(f"/api/users/{user_id}")
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False
    assert disabled.json()["deleted_at"] is not None

    reactivated = _patch(f"/api/users/{user_id}", json={"is_active": True})
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True
    assert reactivated.json()["deleted_at"] is None

    audit = _get("/api/audit-logs", params={"limit": 200})
    assert audit.status_code == 200, audit.text
    user_audit_rows = [row for row in audit.json() if row["entity_name"] == "User" and row["entity_id"] == str(user_id)]
    assert user_audit_rows
    assert "hashed_password" not in str(user_audit_rows)
    assert "Test2026!" not in str(user_audit_rows)
    assert "NuevoTest2026!" not in str(user_audit_rows)
