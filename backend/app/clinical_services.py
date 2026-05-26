import os
import csv
import io
import re
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import HTTPException, UploadFile
from sqlalchemy import String, cast, func, or_
from sqlalchemy.orm import Session

from . import crud, imaging_services, models, schemas


SAFE_UPLOAD_EXTENSIONS = {
    ".dcm",
    ".dicom",
    ".jpg",
    ".jpeg",
    ".png",
    ".pdf",
    ".tif",
    ".tiff",
    ".webp",
}

SAFE_PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_CIE10_CATALOG_URL = "https://raw.githubusercontent.com/verasativa/CIE-10/master/cie-10.csv"
ICD10_CODE_PATTERN = re.compile(r"^[A-Z][0-9]{2}(?:\.?[0-9A-Z]{1,4})?$|^[A-Z][0-9]{2}-[A-Z][0-9]{2}$", re.IGNORECASE)


def sanitize_filename(filename: str) -> str:
    name = Path(filename or "archivo").name
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._") or "archivo"


async def create_file_attachment_from_upload(
    db: Session,
    file: UploadFile,
    patient_id: int,
    consultation_id: int | None = None,
    uploaded_by_id: int | None = None,
    category: str = "clinico",
) -> models.FileAttachment:
    crud.get_record(db, models.Patient, patient_id)
    filename = sanitize_filename(file.filename or "archivo")
    extension = Path(filename).suffix.lower()
    if extension and extension not in SAFE_UPLOAD_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Extension no permitida para carga clinica: {extension}")

    storage_root = Path(os.getenv("FILE_STORAGE_PATH", "./backend/storage"))
    target_dir = storage_root / "uploads" / f"patient-{patient_id}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{uuid.uuid4().hex}_{filename}"

    size = 0
    with target_path.open("wb") as destination:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            destination.write(chunk)

    attachment = models.FileAttachment(
        patient_id=patient_id,
        consultation_id=consultation_id,
        uploaded_by_id=uploaded_by_id,
        filename=filename,
        content_type=file.content_type,
        storage_path=str(target_path),
        category=category,
        metadata_json={"size_bytes": size, "upload_mode": "manual"},
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    crud.create_audit_log(
        db,
        action="upload_file",
        entity_name="FileAttachment",
        entity_id=str(attachment.id),
        patient_id=patient_id,
        user_id=uploaded_by_id,
        after_data={"filename": filename, "category": category, "size_bytes": size},
    )
    return attachment


async def upload_patient_photo(
    db: Session,
    patient_id: int,
    file: UploadFile,
    uploaded_by_id: int | None = None,
) -> models.Patient:
    patient = crud.get_record(db, models.Patient, patient_id)
    filename = sanitize_filename(file.filename or "foto-paciente.jpg")
    extension = Path(filename).suffix.lower()
    if extension not in SAFE_PHOTO_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Extension no permitida para foto de paciente: {extension}")

    storage_root = Path(os.getenv("FILE_STORAGE_PATH", "./backend/storage"))
    target_dir = storage_root / "patients" / f"patient-{patient_id}" / "photo"
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{uuid.uuid4().hex}_{filename}"

    size = 0
    with target_path.open("wb") as destination:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            destination.write(chunk)

    before = crud.model_to_dict(patient)
    patient.photo_url = f"/storage/patients/patient-{patient_id}/photo/{target_path.name}"
    db.commit()
    db.refresh(patient)
    crud.create_audit_log(
        db,
        action="upload_patient_photo",
        entity_name="Patient",
        entity_id=str(patient.id),
        patient_id=patient.id,
        user_id=uploaded_by_id,
        before_data={"photo_url": before.get("photo_url")},
        after_data={"photo_url": patient.photo_url, "filename": filename, "size_bytes": size},
    )
    return patient


async def create_imaging_study_from_upload(
    db: Session,
    file: UploadFile,
    patient_id: int,
    organization_id: int,
    branch_id: int,
    consultation_id: int | None = None,
    provider_id: int | None = None,
    uploaded_by_id: int | None = None,
    imaging_order_id: int | None = None,
    modality: str | None = None,
    study_description: str | None = None,
) -> tuple[models.FileAttachment, models.ImagingStudy]:
    attachment = await create_file_attachment_from_upload(
        db=db,
        file=file,
        patient_id=patient_id,
        consultation_id=consultation_id,
        uploaded_by_id=uploaded_by_id,
        category="imagen_medica_manual",
    )
    study_uid = f"2.25.{uuid.uuid4().int}"
    series_uid = f"{study_uid}.1"
    instance_uid = f"{series_uid}.1"
    study_payload = schemas.ImagingStudyCreate(
        organization_id=organization_id,
        branch_id=branch_id,
        patient_id=patient_id,
        imaging_order_id=imaging_order_id,
        consultation_id=consultation_id,
        provider_id=provider_id,
        study_instance_uid=study_uid,
        series_instance_uid=series_uid,
        sop_instance_uid=instance_uid,
        accession_number=f"UPLOAD-{attachment.id:06d}",
        modality=modality or infer_modality_from_file(attachment.filename),
        study_description=study_description or f"Carga manual: {attachment.filename}",
        study_date=datetime.now(timezone.utc),
        status="subido_manual_pendiente_orthanc",
        dicom_metadata={
            "SourceFile": attachment.filename,
            "ContentType": attachment.content_type,
            "FileAttachmentId": attachment.id,
            "ManualUpload": True,
        },
        deidentified_metadata={
            "SourceFile": attachment.filename,
            "ContentType": attachment.content_type,
            "ManualUpload": True,
        },
    )
    study = imaging_services.create_imaging_study(db, study_payload)
    attachment.metadata_json = {**(attachment.metadata_json or {}), "imaging_study_id": study.id}
    db.commit()
    db.refresh(attachment)
    return attachment, study


def infer_modality_from_file(filename: str) -> str:
    extension = Path(filename).suffix.lower()
    if extension in {".jpg", ".jpeg", ".png", ".webp"}:
        return "OT"
    if extension in {".tif", ".tiff"}:
        return "SM"
    if extension == ".pdf":
        return "DOC"
    return "OT"


def normalize_icd_code(value: str | None) -> str:
    return re.sub(r"[^A-Z0-9]+", "", (value or "").upper())


def fold_accents(value: str | None) -> str:
    normalized = unicodedata.normalize("NFKD", value or "")
    return "".join(character for character in normalized if not unicodedata.combining(character))


def normalized_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", fold_accents(value).strip().lower())


def terminology_text(concept: models.TerminologyConcept) -> str:
    synonyms = concept.synonyms if isinstance(concept.synonyms, list) else []
    return normalized_text(" ".join([concept.display or "", *[str(item) for item in synonyms]]))


def terminology_rank(concept: models.TerminologyConcept, raw_query: str, mode: str) -> tuple[int, str]:
    query = normalized_text(raw_query)
    code_query = normalize_icd_code(raw_query)
    code = normalize_icd_code(concept.code)
    display = normalized_text(concept.display)
    text = terminology_text(concept)

    if mode == "code":
        if code_query and code == code_query:
            return (0, concept.code)
        if code_query and code.startswith(code_query):
            return (1, concept.code)
        if code_query and code_query in code:
            return (2, concept.code)
        return (9, concept.code)

    if mode == "diagnosis":
        if query and display.startswith(query):
            return (0, concept.code)
        if query and query in display:
            return (1, concept.code)
        if query and query in text:
            return (2, concept.code)
        return (9, concept.code)

    if code_query and code == code_query:
        return (0, concept.code)
    if code_query and code.startswith(code_query):
        return (1, concept.code)
    if query and display.startswith(query):
        return (2, concept.code)
    if query and query in display:
        return (3, concept.code)
    if query and query in text:
        return (4, concept.code)
    return (9, concept.code)


def search_terminology(db: Session, system: str = "CIE-10", q: str = "", limit: int = 20, mode: str = "all"):
    mode = (mode or "all").lower()
    if mode not in {"code", "diagnosis", "all"}:
        raise HTTPException(status_code=422, detail="mode must be code, diagnosis or all")
    bounded_limit = max(1, min(limit, 100))
    query = db.query(models.TerminologyConcept).filter(
        models.TerminologyConcept.system == system,
        models.TerminologyConcept.is_active.is_(True),
        models.TerminologyConcept.deleted_at.is_(None),
    )
    if q:
        raw_query = q.strip()
        like = f"%{raw_query}%"
        code_like = f"{raw_query}%"
        normalized_code = normalize_icd_code(raw_query)
        normalized_code_like = f"{normalized_code}%"
        code_without_dot = func.replace(func.upper(models.TerminologyConcept.code), ".", "")
        code_conditions = [
            models.TerminologyConcept.code.ilike(code_like),
            models.TerminologyConcept.code.ilike(like),
        ]
        if normalized_code:
            code_conditions.append(code_without_dot.like(normalized_code_like))
        text_conditions = [
            models.TerminologyConcept.display.ilike(like),
            cast(models.TerminologyConcept.synonyms, String).ilike(like),
        ]
        if mode == "code":
            query = query.filter(or_(*code_conditions))
        elif mode == "diagnosis":
            query = query.filter(or_(*text_conditions))
        else:
            query = query.filter(or_(*(code_conditions + text_conditions)))
        candidates = query.limit(max(bounded_limit * 8, 50)).all()
        return sorted(candidates, key=lambda concept: terminology_rank(concept, raw_query, mode))[:bounded_limit]
    return query.order_by(models.TerminologyConcept.code.asc()).limit(bounded_limit).all()


def row_value(row: dict[str, Any], keys: list[str]) -> str:
    lookup = {str(key).strip().lower(): value for key, value in row.items() if key is not None}
    for key in keys:
        value = lookup.get(key.lower())
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def extract_terminology_row(row: dict[str, Any]) -> tuple[str, str, str | None, list[str], str | None, str | None]:
    code = row_value(row, ["code", "codigo", "cie10", "cie_10", "cve", "clave", "catalog_key", "cod_diag", "COD_DIAG"])
    display = row_value(row, ["display", "descripcion", "description", "diagnostico", "nombre", "title", "desc", "descrip"])
    category = row_value(row, ["category", "categoria", "chapter", "capitulo", "grupo"]) or None
    source = row_value(row, ["source", "fuente"]) or None
    source_version = row_value(row, ["source_version", "version", "release"]) or None
    synonym_text = row_value(row, ["synonyms", "sinonimos", "aliases", "terminos"])

    if not code or not display:
        values = [str(value).strip() for value in row.values() if value is not None and str(value).strip()]
        if not code:
            code = next((value for value in values if ICD10_CODE_PATTERN.match(value)), "")
        if not display:
            text_candidates = [value for value in values if value != code and not ICD10_CODE_PATTERN.match(value)]
            display = max(text_candidates, key=len) if text_candidates else ""

    synonyms = [item.strip() for item in re.split(r"[|;]", synonym_text) if item.strip()]
    folded_display = fold_accents(display)
    if folded_display and folded_display.lower() != display.lower():
        synonyms.append(folded_display)
    synonyms = list(dict.fromkeys([*synonyms, *[fold_accents(item) for item in synonyms if fold_accents(item) != item]]))
    return code.strip().upper(), display.strip(), category, synonyms, source, source_version


def parse_csv_rows(text: str) -> list[dict[str, Any]]:
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|") if sample else csv.excel
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.DictReader(io.StringIO(text), dialect=dialect))
    headers = [str(header or "").strip().lower() for header in (rows[0].keys() if rows else [])]
    known_headers = {"code", "codigo", "cie10", "display", "descripcion", "description", "diagnostico", "nombre"}
    if rows and known_headers.intersection(headers):
        return rows

    reader = csv.reader(io.StringIO(text), dialect=dialect)
    return [{str(index): value for index, value in enumerate(row)} for row in reader]


def upsert_terminology_rows(
    db: Session,
    rows: list[dict[str, Any]],
    system: str = "CIE-10",
    organization_id: int | None = 1,
    filename: str | None = None,
    default_source: str = "csv_import",
) -> dict[str, Any]:
    created = 0
    updated = 0
    skipped = 0
    for row in rows:
        code, display, category, synonyms, source, source_version = extract_terminology_row(row)
        if not code or not display or not ICD10_CODE_PATTERN.match(code):
            skipped += 1
            continue
        concept = (
            db.query(models.TerminologyConcept)
            .filter(models.TerminologyConcept.system == system, models.TerminologyConcept.code == code, models.TerminologyConcept.deleted_at.is_(None))
            .first()
        )
        if concept:
            concept.display = display
            concept.category = category or concept.category
            concept.synonyms = synonyms or concept.synonyms
            concept.source = source or concept.source or default_source
            concept.source_version = source_version or concept.source_version
            concept.is_active = True
            updated += 1
        else:
            db.add(
                models.TerminologyConcept(
                    organization_id=organization_id,
                    system=system,
                    code=code,
                    display=display,
                    category=category,
                    synonyms=synonyms,
                    source=source or default_source,
                    source_version=source_version,
                    is_active=True,
                )
            )
            created += 1
    db.commit()
    crud.create_audit_log(
        db,
        action="import_terminology",
        entity_name="TerminologyConcept",
        entity_id=f"{system}:bulk-import",
        after_data={"system": system, "created": created, "updated": updated, "skipped": skipped, "filename": filename, "source": default_source},
    )
    return {"system": system, "created": created, "updated": updated, "skipped": skipped, "source": default_source}


async def import_terminology_csv(
    db: Session,
    file: UploadFile,
    system: str = "CIE-10",
    organization_id: int | None = 1,
) -> dict[str, Any]:
    raw = await file.read()
    text = raw.decode("utf-8-sig", errors="replace")
    return upsert_terminology_rows(db, parse_csv_rows(text), system=system, organization_id=organization_id, filename=file.filename)


async def import_terminology_url(
    db: Session,
    url: str | None = None,
    system: str = "CIE-10",
    organization_id: int | None = 1,
) -> dict[str, Any]:
    catalog_url = url or os.getenv("CIE10_CATALOG_URL") or DEFAULT_CIE10_CATALOG_URL
    async with httpx.AsyncClient(timeout=45, follow_redirects=True) as client:
        response = await client.get(catalog_url)
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"No se pudo descargar catalogo CIE-10: HTTP {response.status_code}")
    text = response.content.decode(response.encoding or "utf-8-sig", errors="replace")
    result = upsert_terminology_rows(
        db,
        parse_csv_rows(text),
        system=system,
        organization_id=organization_id,
        filename=catalog_url.rsplit("/", 1)[-1],
        default_source=catalog_url,
    )
    result["url"] = catalog_url
    return result


def search_medication_catalog(db: Session, q: str = "", limit: int = 20):
    query = db.query(models.MedicationCatalogItem).filter(
        models.MedicationCatalogItem.is_active.is_(True),
        models.MedicationCatalogItem.deleted_at.is_(None),
    )
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                models.MedicationCatalogItem.name.ilike(like),
                models.MedicationCatalogItem.ingredient.ilike(like),
                models.MedicationCatalogItem.rxnorm_cui.ilike(like),
            )
        )
    return query.order_by(models.MedicationCatalogItem.name.asc()).limit(limit).all()


def evaluate_prescription_safety(db: Session, payload: schemas.PrescriptionSafetyRequest) -> schemas.PrescriptionSafetyResponse:
    crud.get_record(db, models.Patient, payload.patient_id)
    medication_text = f"{payload.medication_name} {payload.ingredient or ''}".lower()
    alerts: list[models.ClinicalAlert] = []

    allergy_alert = evaluate_allergies(db, payload, medication_text)
    if allergy_alert:
        alerts.append(allergy_alert)

    rules = (
        db.query(models.ClinicalDecisionRule)
        .filter(models.ClinicalDecisionRule.organization_id == payload.organization_id, models.ClinicalDecisionRule.is_active.is_(True))
        .all()
    )
    diagnoses = {
        diagnosis.code
        for diagnosis in db.query(models.Diagnosis).filter(models.Diagnosis.patient_id == payload.patient_id).all()
    }
    for rule in rules:
        trigger = rule.trigger or {}
        med_terms = [term.lower() for term in trigger.get("medication_contains", [])]
        diagnosis_codes = set(trigger.get("diagnosis_codes", []))
        if med_terms and not any(term in medication_text for term in med_terms):
            continue
        if diagnosis_codes and not diagnoses.intersection(diagnosis_codes):
            continue
        alert = create_clinical_alert_from_rule(db, payload, rule, {"medication": payload.medication_name, "diagnoses": list(diagnoses)})
        alerts.append(alert)

    return schemas.PrescriptionSafetyResponse(allowed=not any(alert.severity in {"alta", "critica"} for alert in alerts), alerts=alerts)


def evaluate_allergies(db: Session, payload: schemas.PrescriptionSafetyRequest, medication_text: str) -> models.ClinicalAlert | None:
    allergies = db.query(models.Allergy).filter(models.Allergy.patient_id == payload.patient_id, models.Allergy.status == "activa").all()
    penicillin_terms = {"penicilina", "penicillin", "amoxicilina", "ampicilina", "amoxicillin"}
    for allergy in allergies:
        allergen = (allergy.allergen or "").lower()
        if allergen in medication_text or (allergen in penicillin_terms and any(term in medication_text for term in penicillin_terms)):
            alert = models.ClinicalAlert(
                organization_id=payload.organization_id,
                branch_id=payload.branch_id,
                patient_id=payload.patient_id,
                consultation_id=payload.consultation_id,
                severity="alta",
                title="Alergia medicamentosa",
                message=f"El paciente registra alergia a {allergy.allergen}. Revise antes de prescribir {payload.medication_name}.",
                evidence={"allergy_id": allergy.id, "reaction": allergy.reaction, "medication": payload.medication_name},
            )
            db.add(alert)
            db.commit()
            db.refresh(alert)
            return alert
    return None


def create_clinical_alert_from_rule(
    db: Session,
    payload: schemas.PrescriptionSafetyRequest,
    rule: models.ClinicalDecisionRule,
    evidence: dict[str, Any],
) -> models.ClinicalAlert:
    alert = models.ClinicalAlert(
        organization_id=payload.organization_id,
        branch_id=payload.branch_id,
        patient_id=payload.patient_id,
        consultation_id=payload.consultation_id,
        rule_id=rule.id,
        severity=rule.severity,
        title=rule.name,
        message=rule.message,
        evidence=evidence,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def create_clinical_encounter(db: Session, payload: schemas.ClinicalEncounterCreate) -> schemas.ClinicalEncounterResponse:
    crud.get_record(db, models.Patient, payload.patient_id)
    complaint = payload.complaint or {}
    vitals = payload.vitals or {}
    topography = payload.topography or {}
    physical_exam = payload.physical_exam or {}
    diagnosis_plan = payload.diagnosis_plan or {}
    note_content = build_encounter_note_content(complaint, vitals, topography, physical_exam, diagnosis_plan)

    try:
        consultation = models.Consultation(
            organization_id=payload.organization_id,
            branch_id=payload.branch_id,
            patient_id=payload.patient_id,
            appointment_id=payload.appointment_id,
            provider_id=payload.provider_id,
            status=payload.status,
            chief_complaint=complaint.get("chiefComplaint") or None,
            assessment=diagnosis_plan.get("diagnosisDescription") or physical_exam.get("findings") or None,
            plan=diagnosis_plan.get("treatmentPlan") or diagnosis_plan.get("instructions") or None,
        )
        db.add(consultation)
        db.flush()

        vital_signs = models.VitalSigns(
            patient_id=payload.patient_id,
            consultation_id=consultation.id,
            recorded_by_id=payload.provider_id,
            height_cm=vitals.get("height_cm"),
            weight_kg=vitals.get("weight_kg"),
            bmi=vitals.get("bmi"),
            temperature_c=vitals.get("temperature_c"),
            respiratory_rate=vitals.get("respiratory_rate"),
            blood_pressure_systolic=vitals.get("blood_pressure_systolic"),
            blood_pressure_diastolic=vitals.get("blood_pressure_diastolic"),
            heart_rate=vitals.get("heart_rate"),
            oxygen_saturation=vitals.get("oxygen_saturation"),
            head_circumference_cm=vitals.get("head_circumference_cm"),
            muscle_mass_kg=vitals.get("muscle_mass_kg"),
            body_fat_percentage=vitals.get("body_fat_percentage"),
        )
        db.add(vital_signs)

        note = models.ClinicalNote(
            patient_id=payload.patient_id,
            consultation_id=consultation.id,
            appointment_id=payload.appointment_id,
            provider_id=payload.provider_id,
            note_type="consulta_integral_soap",
            content=note_content,
            rich_text={
                "complaint": complaint,
                "vitals": vitals,
                "topography": topography,
                "physical_exam": physical_exam,
                "diagnosis_plan": diagnosis_plan,
                "format": "SOAP",
            },
        )
        db.add(note)

        diagnosis = None
        diagnosis_code = (diagnosis_plan.get("diagnosisCode") or diagnosis_plan.get("code") or "").strip()
        diagnosis_text = (diagnosis_plan.get("diagnosis") or "").strip()
        diagnosis_description = (diagnosis_plan.get("diagnosisDescription") or diagnosis_plan.get("description") or "").strip()
        if diagnosis_code or diagnosis_text:
            code, description = (
                (diagnosis_code, diagnosis_description or diagnosis_text or diagnosis_code)
                if diagnosis_code
                else split_diagnosis_text(diagnosis_text, diagnosis_description)
            )
            diagnosis = models.Diagnosis(
                patient_id=payload.patient_id,
                consultation_id=consultation.id,
                code=code,
                coding_system=diagnosis_plan.get("diagnosisSystem") or "CIE-10",
                description=description,
                diagnosis_type="presuntivo",
            )
            db.add(diagnosis)

        medication = None
        prescription = None
        medication_name = (diagnosis_plan.get("medicationName") or "").strip()
        if medication_name:
            medication = models.Medication(
                patient_id=payload.patient_id,
                name=medication_name,
                dosage=diagnosis_plan.get("medicationDose") or None,
                frequency=diagnosis_plan.get("medicationFrequency") or None,
                active=True,
            )
            db.add(medication)
            prescription = models.Prescription(
                patient_id=payload.patient_id,
                consultation_id=consultation.id,
                provider_id=payload.provider_id,
                medications=[{"name": medication_name, "dose": diagnosis_plan.get("medicationDose"), "frequency": diagnosis_plan.get("medicationFrequency")}],
                instructions=diagnosis_plan.get("instructions") or None,
            )
            db.add(prescription)

        lab_order = None
        labs = [item.strip() for item in (diagnosis_plan.get("labs") or "").split(",") if item.strip()]
        if labs:
            lab_order = models.LabOrder(
                organization_id=payload.organization_id,
                branch_id=payload.branch_id,
                patient_id=payload.patient_id,
                consultation_id=consultation.id,
                provider_id=payload.provider_id,
                tests=labs,
            )
            db.add(lab_order)

        imaging_order = None
        if (diagnosis_plan.get("imaging") or "").strip():
            imaging_order = models.ImagingOrder(
                organization_id=payload.organization_id,
                branch_id=payload.branch_id,
                patient_id=payload.patient_id,
                consultation_id=consultation.id,
                provider_id=payload.provider_id,
                study_description=diagnosis_plan.get("imaging"),
                status="solicitada",
            )
            db.add(imaging_order)

        db.commit()
        for record in [consultation, vital_signs, note, diagnosis, medication, prescription, lab_order, imaging_order]:
            if record:
                db.refresh(record)
    except Exception:
        db.rollback()
        raise

    crud.create_audit_log(
        db,
        action="create_clinical_encounter",
        entity_name="Consultation",
        entity_id=str(consultation.id),
        patient_id=payload.patient_id,
        user_id=payload.provider_id,
        branch_id=payload.branch_id,
        after_data={"consultation_id": consultation.id, "note_id": note.id, "soap": True},
    )
    return schemas.ClinicalEncounterResponse(
        consultation=consultation,
        note=note,
        vital_signs=vital_signs,
        diagnosis=diagnosis,
        medication=medication,
        prescription=prescription,
        lab_order=lab_order,
        imaging_order=imaging_order,
    )


def build_encounter_note_content(
    complaint: dict[str, Any],
    vitals: dict[str, Any],
    topography: dict[str, Any],
    physical_exam: dict[str, Any],
    diagnosis_plan: dict[str, Any],
) -> str:
    diagnosis_code = diagnosis_plan.get("diagnosisCode") or ""
    diagnosis_description = diagnosis_plan.get("diagnosisDescription") or ""
    diagnosis_notes = diagnosis_plan.get("diagnosisNotes") or ""
    diagnosis_label = f"{diagnosis_code} {diagnosis_description}".strip() or diagnosis_plan.get("diagnosis") or "Diagnostico pendiente"
    return "\n\n".join(
        [
            f"S - Subjetivo: {complaint.get('chiefComplaint') or 'No especificado'}; {complaint.get('currentIllness') or 'Sin descripcion'}",
            f"O - Objetivo: signos vitales {vitals}; exploracion {topography}; examen fisico {physical_exam}",
            f"A - Analisis/Diagnostico: {diagnosis_label}; {diagnosis_notes}".strip("; "),
            f"P - Plan: {diagnosis_plan.get('treatmentPlan') or diagnosis_plan.get('instructions') or 'Plan pendiente'}",
        ]
    )


def split_diagnosis_text(diagnosis_text: str, explicit_description: str | None = None) -> tuple[str, str]:
    parts = diagnosis_text.split(" ", 1)
    code = parts[0]
    description = explicit_description or (parts[1] if len(parts) > 1 else diagnosis_text)
    return code, description


def sync_appointment_to_google(
    db: Session,
    appointment_id: int,
    payload: schemas.GoogleCalendarSyncRequest,
) -> models.Appointment:
    appointment = crud.get_record(db, models.Appointment, appointment_id)
    before = crud.model_to_dict(appointment)
    appointment.google_calendar_id = payload.google_calendar_id
    appointment.sync_direction = payload.sync_direction
    setting = (
        db.query(models.IntegrationSetting)
        .filter(models.IntegrationSetting.organization_id == appointment.organization_id, models.IntegrationSetting.integration_type == "calendar")
        .order_by(models.IntegrationSetting.id.desc())
        .first()
    )
    config = dict(setting.config or {}) if setting else {}
    access_token = config.get("access_token")
    calendar_id = payload.google_calendar_id or config.get("calendar_id") or "primary"

    if not access_token:
        appointment.sync_status = "pending_credentials"
        appointment.sync_error_message = "Google Calendar no tiene OAuth completo. Conecte la cuenta desde Configuracion > Agenda."
        db.commit()
        db.refresh(appointment)
        crud.create_audit_log(
            db,
            action="sync_google_calendar_pending_credentials",
            entity_name="Appointment",
            entity_id=str(appointment.id),
            patient_id=appointment.patient_id,
            user_id=payload.requested_by_id,
            branch_id=appointment.branch_id,
            before_data=before,
            after_data={"sync_status": appointment.sync_status, "sync_error_message": appointment.sync_error_message},
        )
        return appointment

    event_payload: dict[str, Any] = {
        "summary": "Cita medica",
        "description": "Evento sincronizado desde Clinica DelMat. Detalles clinicos protegidos en el EMR.",
        "start": {"dateTime": appointment.start_time.isoformat(), "timeZone": "America/Lima"},
        "end": {"dateTime": appointment.end_time.isoformat(), "timeZone": "America/Lima"},
    }
    if payload.create_meet and appointment.appointment_type in {"teleconsulta", "telemedicina"}:
        event_payload["conferenceData"] = {"createRequest": {"requestId": f"delmat-{appointment.id}-{uuid.uuid4().hex[:8]}"}}

    try:
        response = httpx.post(
            f"https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events",
            params={"conferenceDataVersion": 1},
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
            json=event_payload,
            timeout=20,
        )
        response.raise_for_status()
        event = response.json()
        appointment.google_calendar_id = calendar_id
        appointment.google_calendar_event_id = event.get("id")
        appointment.sync_status = "synced"
        appointment.last_synced_at = datetime.now(timezone.utc)
        appointment.sync_error_message = None
        for entry_point in event.get("conferenceData", {}).get("entryPoints", []):
            if entry_point.get("entryPointType") == "video" and entry_point.get("uri"):
                appointment.google_meet_link = entry_point["uri"]
                appointment.telemedicine_url = entry_point["uri"]
                break
    except Exception as exc:
        appointment.sync_status = "error"
        appointment.sync_error_message = f"No se pudo sincronizar con Google Calendar: {exc}"
    db.commit()
    db.refresh(appointment)
    crud.create_audit_log(
        db,
        action="sync_google_calendar",
        entity_name="Appointment",
        entity_id=str(appointment.id),
        patient_id=appointment.patient_id,
        user_id=payload.requested_by_id,
        branch_id=appointment.branch_id,
        before_data=before,
        after_data={
            "google_calendar_event_id": appointment.google_calendar_event_id,
            "sync_status": appointment.sync_status,
            "google_meet_link": appointment.google_meet_link,
        },
    )
    return appointment


def create_data_export_job(db: Session, payload: schemas.DataExportJobCreate) -> models.DataExportJob:
    record_count = db.query(models.Patient).filter(models.Patient.organization_id == payload.organization_id).count()
    data = payload.model_dump()
    data["record_count"] = record_count
    data["status"] = "preparado"
    data["notes"] = data.get("notes") or "Exportacion anonimizada preparada para investigacion/QA; no contiene identificadores directos."
    return crud.create_record(db, models.DataExportJob, data)


def integration_readiness(db: Session) -> list[schemas.IntegrationReadiness]:
    settings = {setting.integration_type: setting for setting in db.query(models.IntegrationSetting).all()}
    checks = [
        ("Orthanc PACS/RIS", "pacs_ris", "Recibe/carga imagenes y expone visor DICOM."),
        ("MedGemma/IA", "medical_ai", "Preinforme IA no validado con desidentificacion y revision humana."),
        ("FHIR R4", "hl7_fhir", "Exporta ImagingStudy y DiagnosticReport; ampliar a HAPI/Medplum."),
        ("Google Calendar/Meet", "calendar", "Sincronizacion externa con titulos neutros y Meet opcional."),
        ("Keycloak SSO", "sso", "OIDC centralizado para backend, frontend, Orthanc y servicios IA."),
        ("Terminologia DX/Rx", "terminology", "CIE-10, RxNorm/OpenFDA y reglas CDSS."),
        ("QA/Sentry", "qa_monitoring", "PyTest, Cypress/Playwright, SonarQube y monitoreo de errores."),
    ]
    return [
        schemas.IntegrationReadiness(
            module=name,
            status=settings.get(kind).status if settings.get(kind) else "pendiente",
            detail=detail,
        )
        for name, kind, detail in checks
    ]
