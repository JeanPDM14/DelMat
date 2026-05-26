import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from . import crud, models, schemas


AI_REVIEW_STATUSES = {"aceptado", "corregido", "descartado", "firmado"}
IDENTIFIABLE_DICOM_KEYS = {
    "PatientID",
    "PatientName",
    "PatientBirthDate",
    "PatientSex",
    "PatientAddress",
    "PatientTelephoneNumbers",
    "OtherPatientIDs",
    "OtherPatientNames",
}


def get_orthanc_config(db: Session, organization_id: int = 1, branch_id: int | None = None) -> dict[str, Any]:
    """Construye configuracion Orthanc.

    Auditoria 2026-05-26: ya no usa credenciales por defecto "orthanc/orthanc".
    Si no hay credenciales reales, retorna config marcada como "no_configurada"
    para que el llamador maneje el error de manera segura.
    """
    setting = (
        db.query(models.IntegrationSetting)
        .filter(
            models.IntegrationSetting.organization_id == organization_id,
            models.IntegrationSetting.integration_type == "pacs_ris",
            models.IntegrationSetting.deleted_at.is_(None),
        )
        .order_by(models.IntegrationSetting.id.desc())
        .first()
    )
    config = dict(setting.config) if setting and setting.config else {}
    base_url = os.getenv("ORTHANC_URL") or config.get("base_url") or ""
    username = os.getenv("ORTHANC_USERNAME") or config.get("username") or ""
    password = os.getenv("ORTHANC_PASSWORD") or config.get("password") or ""
    viewer_path = os.getenv("ORTHANC_VIEWER_PATH") or config.get("viewer_path") or "/app/explorer.html#study?uuid="
    is_configured = bool(base_url and username and password)
    return {
        "base_url": base_url,
        "username": username,
        "password": password,
        "viewer_path": viewer_path,
        "branch_id": branch_id,
        "is_configured": is_configured,
    }


def require_orthanc_config(db: Session, organization_id: int = 1, branch_id: int | None = None) -> dict[str, Any]:
    """Como get_orthanc_config, pero lanza 503 si no esta configurado."""
    config = get_orthanc_config(db, organization_id, branch_id)
    if not config["is_configured"]:
        raise HTTPException(
            status_code=503,
            detail=(
                "Orthanc PACS no esta configurado. Defina ORTHANC_URL, ORTHANC_USERNAME y "
                "ORTHANC_PASSWORD en variables de entorno, o registre IntegrationSetting tipo 'pacs_ris'."
            ),
        )
    return config


def create_imaging_study(db: Session, payload: schemas.ImagingStudyCreate):
    data = payload.model_dump()
    config = get_orthanc_config(db, payload.organization_id, payload.branch_id)
    if payload.orthanc_study_id and not payload.viewer_url:
        data["viewer_url"] = f"{config['base_url']}{config['viewer_path']}{payload.orthanc_study_id}"

    data["deidentified_metadata"] = build_deidentified_metadata(
        explicit_metadata=data.get("deidentified_metadata") or {},
        dicom_metadata=data.get("dicom_metadata") or {},
        fallback={
            "StudyInstanceUID": payload.study_instance_uid,
            "SeriesInstanceUID": payload.series_instance_uid,
            "SOPInstanceUID": payload.sop_instance_uid,
            "Modality": payload.modality,
            "StudyDescription": payload.study_description,
            "AccessionNumber": payload.accession_number,
        },
    )

    study = models.ImagingStudy(**data)
    db.add(study)
    db.commit()
    db.refresh(study)
    crud.create_audit_log(
        db,
        action="sync_orthanc_imaging_study",
        entity_name="ImagingStudy",
        entity_id=str(study.id),
        patient_id=study.patient_id,
        after_data={
            "orthanc_study_id": study.orthanc_study_id,
            "study_instance_uid": study.study_instance_uid,
            "modality": study.modality,
            "deidentified": True,
        },
    )
    return study


def sync_studies_from_orthanc(db: Session, organization_id: int = 1, branch_id: int = 1) -> list[models.ImagingStudy]:
    config = require_orthanc_config(db, organization_id, branch_id)
    try:
        response = httpx.get(
            f"{config['base_url'].rstrip('/')}/studies",
            auth=(config["username"], config["password"]),
            timeout=15,
        )
        response.raise_for_status()
        orthanc_study_ids = response.json()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"No se pudo conectar con Orthanc: {exc}") from exc

    synced: list[models.ImagingStudy] = []
    for orthanc_study_id in orthanc_study_ids:
        study_payload = fetch_orthanc_study_payload(config, str(orthanc_study_id))
        if not study_payload:
            continue
        patient = resolve_patient_for_orthanc_study(db, study_payload)
        if not patient:
            continue
        tags = study_payload.get("MainDicomTags") or {}
        series_rows = study_payload.get("Series") or []
        first_series_id = series_rows[0] if series_rows else None
        series_tags = fetch_orthanc_series_tags(config, first_series_id) if first_series_id else {}
        study_uid = tags.get("StudyInstanceUID") or str(orthanc_study_id)
        existing = (
            db.query(models.ImagingStudy)
            .filter(
                models.ImagingStudy.organization_id == organization_id,
                models.ImagingStudy.deleted_at.is_(None),
                (
                    (models.ImagingStudy.orthanc_study_id == str(orthanc_study_id))
                    | (models.ImagingStudy.study_instance_uid == study_uid)
                ),
            )
            .first()
        )
        data = {
            "organization_id": organization_id,
            "branch_id": branch_id,
            "patient_id": patient.id,
            "orthanc_study_id": str(orthanc_study_id),
            "study_instance_uid": study_uid,
            "series_instance_uid": series_tags.get("SeriesInstanceUID"),
            "sop_instance_uid": None,
            "accession_number": tags.get("AccessionNumber"),
            "modality": tags.get("Modality") or series_tags.get("Modality"),
            "study_description": tags.get("StudyDescription") or series_tags.get("SeriesDescription"),
            "study_date": parse_orthanc_study_datetime(tags.get("StudyDate"), tags.get("StudyTime")),
            "status": "disponible",
            "viewer_url": f"{config['base_url'].rstrip('/')}{config['viewer_path']}{orthanc_study_id}",
            "dicom_metadata": {"MainDicomTags": tags, "SeriesMainDicomTags": series_tags},
        }
        data["deidentified_metadata"] = build_deidentified_metadata(
            explicit_metadata={},
            dicom_metadata={**tags, **series_tags},
            fallback={
                "StudyInstanceUID": data["study_instance_uid"],
                "SeriesInstanceUID": data["series_instance_uid"],
                "Modality": data["modality"],
                "StudyDescription": data["study_description"],
                "AccessionNumber": data["accession_number"],
            },
        )
        if existing:
            before = crud.model_to_dict(existing)
            for key, value in data.items():
                setattr(existing, key, value)
            db.commit()
            db.refresh(existing)
            crud.create_audit_log(
                db,
                action="sync_orthanc_imaging_study_update",
                entity_name="ImagingStudy",
                entity_id=str(existing.id),
                patient_id=existing.patient_id,
                before_data=before,
                after_data={"orthanc_study_id": existing.orthanc_study_id, "study_instance_uid": existing.study_instance_uid},
            )
            synced.append(existing)
        else:
            synced.append(create_imaging_study(db, schemas.ImagingStudyCreate(**data)))
    return synced


def fetch_orthanc_study_payload(config: dict[str, Any], orthanc_study_id: str) -> dict[str, Any] | None:
    try:
        response = httpx.get(
            f"{config['base_url'].rstrip('/')}/studies/{orthanc_study_id}",
            auth=(config["username"], config["password"]),
            timeout=15,
        )
        response.raise_for_status()
        return response.json()
    except Exception:
        return None


def fetch_orthanc_series_tags(config: dict[str, Any], series_id: str) -> dict[str, Any]:
    try:
        response = httpx.get(
            f"{config['base_url'].rstrip('/')}/series/{series_id}",
            auth=(config["username"], config["password"]),
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        return payload.get("MainDicomTags") or {}
    except Exception:
        return {}


def resolve_patient_for_orthanc_study(db: Session, study_payload: dict[str, Any]) -> models.Patient | None:
    patient_tags = study_payload.get("PatientMainDicomTags") or {}
    patient_id = patient_tags.get("PatientID")
    if patient_id:
        patient = (
            db.query(models.Patient)
            .filter(
                models.Patient.deleted_at.is_(None),
                (models.Patient.medical_record_number == patient_id) | (models.Patient.document_id == patient_id),
            )
            .first()
        )
        if patient:
            return patient
    return db.query(models.Patient).filter(models.Patient.deleted_at.is_(None)).order_by(models.Patient.id.asc()).first()


def parse_orthanc_study_datetime(study_date: str | None, study_time: str | None) -> datetime | None:
    if not study_date:
        return None
    time_part = (study_time or "000000").split(".")[0].ljust(6, "0")[:6]
    try:
        return datetime.strptime(f"{study_date}{time_part}", "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def build_deidentified_metadata(
    explicit_metadata: dict[str, Any],
    dicom_metadata: dict[str, Any],
    fallback: dict[str, Any],
) -> dict[str, Any]:
    safe_metadata = {key: value for key, value in dicom_metadata.items() if key not in IDENTIFIABLE_DICOM_KEYS}
    safe_metadata.update({key: value for key, value in explicit_metadata.items() if key not in IDENTIFIABLE_DICOM_KEYS})
    for key, value in fallback.items():
        if value is not None and key not in safe_metadata:
            safe_metadata[key] = value
    return safe_metadata


def create_ai_analysis(db: Session, study_id: int, payload: schemas.AiImagingAnalyzeRequest):
    study = crud.get_record(db, models.ImagingStudy, study_id)
    prompt = payload.prompt or build_default_medgemma_prompt(study)
    result = call_medgemma_adapter(study=study, prompt=prompt, model_name=payload.model_name, model_version=payload.model_version)
    analysis = models.AiImagingAnalysis(
        organization_id=study.organization_id,
        branch_id=study.branch_id,
        imaging_study_id=study.id,
        patient_id=study.patient_id,
        requested_by_id=payload.requested_by_id,
        prompt=prompt,
        model_name=payload.model_name,
        model_version=result["model_version"],
        result_type="preinforme_ia_no_validado",
        result_text=result["text"],
        status="borrador",
        metadata_json={
            "mode": result["mode"],
            "safety_notice": "Resultado preliminar generado por IA; requiere revisión profesional.",
            "orthanc_study_id": study.orthanc_study_id,
            "study_instance_uid": study.study_instance_uid,
            "deidentified": True,
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    crud.create_audit_log(
        db,
        action="ai_preliminary_analysis",
        entity_name="AiImagingAnalysis",
        entity_id=str(analysis.id),
        patient_id=study.patient_id,
        after_data={
            "imaging_study_id": study.id,
            "model_name": analysis.model_name,
            "model_version": analysis.model_version,
            "result_type": analysis.result_type,
            "status": analysis.status,
        },
    )
    return analysis


def review_ai_analysis(db: Session, analysis_id: int, payload: schemas.AiImagingReviewRequest):
    if payload.status not in AI_REVIEW_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid AI review status")

    analysis = crud.get_record(db, models.AiImagingAnalysis, analysis_id)
    before = crud.model_to_dict(analysis)
    analysis.status = payload.status
    analysis.reviewed_by_id = payload.reviewed_by_id
    analysis.physician_notes = payload.physician_notes
    analysis.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(analysis)

    if payload.status in {"aceptado", "corregido", "firmado"}:
        existing_report = (
            db.query(models.DiagnosticReport)
            .filter(models.DiagnosticReport.ai_analysis_id == analysis.id, models.DiagnosticReport.deleted_at.is_(None))
            .first()
        )
        study = crud.get_record(db, models.ImagingStudy, analysis.imaging_study_id)
        report_status = "firmado" if payload.status == "firmado" else "borrador"
        findings = payload.final_findings or payload.physician_notes or analysis.result_text
        conclusion = payload.final_conclusion or "Informe pendiente de validación clínica final."
        if existing_report:
            existing_report.status = report_status
            existing_report.findings = findings
            existing_report.conclusion = conclusion
            existing_report.signed_at = datetime.now(timezone.utc) if payload.status == "firmado" else None
            report = existing_report
        else:
            report = models.DiagnosticReport(
                organization_id=analysis.organization_id,
                branch_id=analysis.branch_id,
                patient_id=analysis.patient_id,
                imaging_study_id=analysis.imaging_study_id,
                consultation_id=study.consultation_id,
                provider_id=payload.reviewed_by_id,
                ai_analysis_id=analysis.id,
                report_type="imagen",
                status=report_status,
                findings=findings,
                conclusion=conclusion,
                recommendations="Correlacionar con clínica y estudios previos.",
                signed_at=datetime.now(timezone.utc) if payload.status == "firmado" else None,
            )
            db.add(report)
        db.commit()
        db.refresh(report)
        report.fhir_payload = build_diagnostic_report_fhir(report, study, analysis)
        db.commit()

    crud.create_audit_log(
        db,
        action="review_ai_analysis",
        entity_name="AiImagingAnalysis",
        entity_id=str(analysis.id),
        patient_id=analysis.patient_id,
        before_data=before,
        after_data={"status": analysis.status, "reviewed_by_id": analysis.reviewed_by_id},
    )
    return analysis


def build_default_medgemma_prompt(study: models.ImagingStudy) -> str:
    metadata = study.deidentified_metadata or {}
    return (
        "Analiza de forma preliminar este estudio médico desidentificado. "
        "No emitas diagnóstico definitivo. Resume hallazgos posibles, limitaciones y preguntas para revisión humana. "
        f"Modalidad: {study.modality or metadata.get('Modality', 'no especificada')}. "
        f"Descripción: {study.study_description or metadata.get('StudyDescription', 'sin descripción')}."
    )


def ai_gateway_base_candidates() -> list[str]:
    configured = os.getenv("AI_GATEWAY_URL") or os.getenv("MEDGEMMA_AI_GATEWAY_URL")
    candidates = [configured, "http://localhost:8010", "http://ai_gateway:8010"]
    normalized: list[str] = []
    for candidate in candidates:
        if not candidate:
            continue
        base = candidate.rstrip("/")
        if base.endswith("/analyze"):
            base = base[: -len("/analyze")]
        if base not in normalized:
            normalized.append(base)
    return normalized


def _ai_gateway_auth_headers() -> dict[str, str]:
    """Devuelve headers de autenticacion para el AI gateway si AI_GATEWAY_TOKEN esta definido."""
    token = (os.getenv("AI_GATEWAY_TOKEN") or "").strip()
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def ai_runtime_health() -> dict[str, Any]:
    medgemma_endpoint = os.getenv("MEDGEMMA_ENDPOINT")
    if medgemma_endpoint:
        return {
            "available": True,
            "status": "configured",
            "mode": "external_medgemma_endpoint",
            "endpoint": medgemma_endpoint,
            "message": "MEDGEMMA_ENDPOINT esta configurado. Los preinformes se enviaran al endpoint definido.",
        }

    last_error = ""
    for base in ai_gateway_base_candidates():
        try:
            # /health es publico por diseno (no necesita auth)
            response = httpx.get(f"{base}/health", timeout=2)
            response.raise_for_status()
            payload = response.json()
            return {
                "available": True,
                "status": "connected",
                "mode": payload.get("mode", "ai_gateway"),
                "endpoint": base,
                "message": "AI Gateway conectado. La IA queda disponible para preinformes no validados.",
                "details": payload,
            }
        except Exception as exc:
            last_error = str(exc)

    return {
        "available": False,
        "status": "safe_fallback",
        "mode": "configuration_required",
        "endpoint": None,
        "message": (
            "AI Gateway no esta conectado, pero DelMat sigue operativo: los estudios se guardan y el analisis queda pendiente. "
            "Para IA real configure MEDGEMMA_ENDPOINT o ejecute el servicio ai_gateway con Docker Compose."
        ),
        "details": {"last_error": last_error},
    }


def call_ai_gateway_adapter(study: models.ImagingStudy, prompt: str, model_name: str, model_version: str) -> dict[str, str] | None:
    payload = {
        "prompt": prompt,
        "model_name": model_name,
        "model_version": model_version,
        "study": {
            "id": study.id,
            "study_instance_uid": study.study_instance_uid,
            "modality": study.modality,
            "description": study.study_description,
            "deidentified_metadata": study.deidentified_metadata or {},
        },
        "safety": {
            "result_type": "preinforme_ia_no_validado",
            "requires_human_review": True,
            "deidentified_only": True,
        },
    }
    headers = _ai_gateway_auth_headers()
    for base in ai_gateway_base_candidates():
        try:
            response = httpx.post(f"{base}/analyze", json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            return {
                "mode": data.get("mode", "ai_gateway"),
                "model_version": data.get("model_version", model_version),
                "text": data.get("text") or data.get("result_text") or "AI Gateway respondio sin texto de resultado.",
            }
        except Exception:
            continue
    return None


def call_medgemma_adapter(study: models.ImagingStudy, prompt: str, model_name: str, model_version: str) -> dict[str, str]:
    endpoint = os.getenv("MEDGEMMA_ENDPOINT")
    if endpoint:
        try:
            response = httpx.post(
                endpoint,
                json={
                    "prompt": prompt,
                    "model_name": model_name,
                    "model_version": model_version,
                    "study": {
                        "id": study.id,
                        "study_instance_uid": study.study_instance_uid,
                        "modality": study.modality,
                        "description": study.study_description,
                        "deidentified_metadata": study.deidentified_metadata or {},
                    },
                    "safety": {
                        "result_type": "preinforme_ia_no_validado",
                        "requires_human_review": True,
                        "deidentified_only": True,
                    },
                },
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            return {
                "mode": payload.get("mode", "external_endpoint"),
                "model_version": payload.get("model_version", model_version),
                "text": payload.get("text") or payload.get("result_text") or "Endpoint IA sin texto de respuesta.",
            }
        except Exception as exc:
            return {
                "mode": "external_endpoint_error_safe_fallback",
                "model_version": model_version,
                "text": (
                    "No se pudo completar la llamada al endpoint MedGemma configurado. "
                    f"Se conserva modo seguro sin diagnostico final. Detalle tecnico: {exc}"
                ),
            }

    gateway_result = call_ai_gateway_adapter(study, prompt, model_name, model_version)
    if gateway_result:
        return gateway_result

    return {
        "mode": "configuration_required",
        "model_version": model_version or "not_configured",
        "text": (
            "No hay endpoint MedGemma ni AI Gateway conectado. El estudio fue registrado y queda pendiente de analisis IA real. "
            "Configure MEDGEMMA_ENDPOINT o ejecute ai_gateway para generar preinformes asistidos por IA."
        ),
    }


def build_imaging_study_fhir(study: models.ImagingStudy) -> dict[str, Any]:
    return {
        "resourceType": "ImagingStudy",
        "id": str(study.id),
        "status": "available" if study.status in {"disponible", "informado"} else "registered",
        "subject": {"reference": f"Patient/{study.patient_id}"},
        "started": study.study_date.isoformat() if study.study_date else None,
        "identifier": [
            {"system": "urn:dicom:uid", "value": study.study_instance_uid},
            {"system": "urn:orthanc:study", "value": study.orthanc_study_id},
        ],
        "modality": [{"system": "http://dicom.nema.org/resources/ontology/DCM", "code": study.modality or "OT"}],
        "description": study.study_description,
        "series": [
            {
                "uid": study.series_instance_uid,
                "modality": {"code": study.modality or "OT"},
                "instance": [{"uid": study.sop_instance_uid}] if study.sop_instance_uid else [],
            }
        ],
    }


def build_diagnostic_report_fhir(
    report: models.DiagnosticReport,
    study: models.ImagingStudy | None = None,
    analysis: models.AiImagingAnalysis | None = None,
) -> dict[str, Any]:
    return {
        "resourceType": "DiagnosticReport",
        "id": str(report.id),
        "status": "final" if report.status == "firmado" else "preliminary",
        "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/v2-0074", "code": "RAD"}]}],
        "subject": {"reference": f"Patient/{report.patient_id}"},
        "result": [],
        "imagingStudy": [{"reference": f"ImagingStudy/{report.imaging_study_id}"}] if report.imaging_study_id else [],
        "conclusion": report.conclusion,
        "presentedForm": [{"contentType": "application/pdf", "url": report.pdf_url}] if report.pdf_url else [],
        "extension": [
            {
                "url": "https://delmat.local/fhir/StructureDefinition/ai-review-status",
                "valueString": analysis.status if analysis else "sin_ia",
            },
            {
                "url": "https://delmat.local/fhir/StructureDefinition/study-uid",
                "valueString": study.study_instance_uid if study else None,
            },
        ],
    }


def create_ticket_print_job(db: Session, payload: schemas.PrintTicketRequest):
    amount = Decimal(payload.amount)
    qr_payload = payload.qr_payload or f"DELMAT|{payload.ticket_number}|{payload.patient_name}|{amount:.2f}"
    escpos_commands = [
        {"cmd": "align", "value": "center"},
        {"cmd": "text", "value": "CLINICA DELMAT"},
        {"cmd": "text", "value": "Cuidamos tu Salud, en Cada Etapa de tu Vida"},
        {"cmd": "separator"},
        {"cmd": "align", "value": "left"},
        {"cmd": "text", "value": f"Ticket: {payload.ticket_number}"},
        {"cmd": "text", "value": f"Paciente: {payload.patient_name}"},
        {"cmd": "text", "value": f"Servicio: {payload.service_name}"},
        {"cmd": "text", "value": f"Medico: {payload.provider_name}"},
        {"cmd": "text", "value": f"Monto: S/ {amount:.2f}"},
        {"cmd": "text", "value": f"Metodo: {payload.payment_method}"},
        {"cmd": "qr", "value": qr_payload},
        {"cmd": "cut"},
    ]
    job = models.PrintJob(
        organization_id=payload.organization_id,
        branch_id=payload.branch_id,
        patient_id=payload.patient_id,
        invoice_id=payload.invoice_id,
        payment_id=payload.payment_id,
        cash_session_id=payload.cash_session_id,
        requested_by_id=payload.requested_by_id,
        job_type="ticket",
        printer_name=payload.printer_name,
        status="pendiente",
        payload=payload.model_dump(mode="json"),
        escpos_commands=escpos_commands,
        qr_payload=qr_payload,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    crud.create_audit_log(
        db,
        action="create_print_ticket",
        entity_name="PrintJob",
        entity_id=str(job.id),
        patient_id=payload.patient_id,
        after_data={"job_type": "ticket", "status": job.status, "ticket_number": payload.ticket_number},
    )
    return job
