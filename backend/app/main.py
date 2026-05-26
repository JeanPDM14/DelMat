import os

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from . import clinical_services, crud, imaging_services, models, schemas, settings_services
from .database import SessionLocal, engine, get_db
from .security import create_access_token, verify_password
from .seed import ensure_demo_data as ensure_initial_data


models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Clinica DelMat Medical Platform API",
    description="API-first EMR, agenda, billing, telemedicine, CRM, hospitalization and interoperability platform.",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/storage", StaticFiles(directory=os.getenv("FILE_STORAGE_PATH", "./backend/storage"), check_dir=False), name="storage")


@app.on_event("startup")
def seed_initial_database() -> None:
    validate_runtime_configuration()
    db = SessionLocal()
    try:
        ensure_initial_data(db)
    finally:
        db.close()


def validate_runtime_configuration() -> None:
    required = ["DATABASE_URL", "JWT_SECRET", "FILE_STORAGE_PATH", "ORTHANC_URL", "ORTHANC_USERNAME", "ORTHANC_PASSWORD"]
    missing = [name for name in required if not os.getenv(name)]
    is_production = os.getenv("DELMAT_ENV", "development").lower() in {"production", "prod"}
    if is_production and missing:
        raise RuntimeError(f"Variables de entorno requeridas para produccion: {', '.join(missing)}")


@app.get("/", tags=["System"])
def read_root():
    return {"message": "Clinica DelMat Medical Platform API", "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}


@app.post("/api/auth/login", response_model=schemas.LoginResponse, tags=["Auth"])
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email, models.User.deleted_at.is_(None)).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(str(user.id), {"email": user.email, "role": user.role_title, "organization_id": user.organization_id})
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.get("/api/reports/overview", response_model=schemas.DashboardOverview, tags=["Analytics"])
def dashboard_overview(db: Session = Depends(get_db)):
    return crud.dashboard_overview(db)


@app.get("/api/settings", tags=["Settings"])
def get_advanced_settings(organization_id: int = 1, db: Session = Depends(get_db)):
    return settings_services.get_settings_bundle(db, organization_id)


@app.patch("/api/settings", tags=["Settings"])
def update_advanced_settings(payload: schemas.AdvancedSettingsPayload, organization_id: int = 1, db: Session = Depends(get_db)):
    return settings_services.update_settings_bundle(db, payload, organization_id)


@app.post("/api/settings/logo", tags=["Settings"])
async def upload_settings_logo(
    file: UploadFile = File(...),
    organization_id: int = Form(1),
    db: Session = Depends(get_db),
):
    return await settings_services.upload_logo(db, organization_id, file)


@app.post("/api/settings/google-calendar/oauth/start", response_model=schemas.GoogleOAuthStartResponse, tags=["Settings"])
def start_google_calendar_oauth(payload: schemas.GoogleOAuthStartRequest, db: Session = Depends(get_db)):
    return settings_services.start_google_oauth(db, payload)


@app.get("/api/settings/google-calendar/oauth/callback", tags=["Settings"])
def google_calendar_oauth_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    organization_id: int = 1,
    db: Session = Depends(get_db),
):
    return settings_services.handle_google_oauth_callback(db, code, state, error, organization_id)


@app.post("/api/settings/google-calendar/test-sync", response_model=schemas.GoogleCalendarTestSyncResponse, tags=["Settings"])
def google_calendar_test_sync(payload: schemas.GoogleCalendarTestSyncRequest, db: Session = Depends(get_db)):
    return settings_services.test_google_calendar_sync(db, payload)


@app.get("/api/organizations", response_model=list[schemas.OrganizationRead], tags=["Multi-clinic"])
def list_organizations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Organization, skip, limit)


@app.post("/api/organizations", response_model=schemas.OrganizationRead, tags=["Multi-clinic"])
def create_organization(payload: schemas.OrganizationCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Organization, payload.model_dump())


@app.get("/api/branches", response_model=list[schemas.ClinicBranchRead], tags=["Multi-clinic"])
def list_branches(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ClinicBranch, skip, limit)


@app.post("/api/branches", response_model=schemas.ClinicBranchRead, tags=["Multi-clinic"])
def create_branch(payload: schemas.ClinicBranchCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.ClinicBranch, payload.model_dump())


@app.get("/api/users", response_model=list[schemas.UserRead], tags=["Security"])
def list_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_users_with_roles(db, skip, limit)


@app.post("/api/users", response_model=schemas.UserRead, tags=["Security"])
def create_user(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    user = crud.create_user(db, payload)
    return crud.get_user_with_roles(db, user.id)


@app.get("/api/users/{user_id}", response_model=schemas.UserRead, tags=["Security"])
def get_user(user_id: int, db: Session = Depends(get_db)):
    return crud.get_user_with_roles(db, user_id)


@app.patch("/api/users/{user_id}", response_model=schemas.UserRead, tags=["Security"])
def update_user(user_id: int, payload: schemas.UserUpdate, db: Session = Depends(get_db)):
    return crud.update_user(db, user_id, payload)


@app.delete("/api/users/{user_id}", response_model=schemas.UserRead, tags=["Security"])
def deactivate_user(user_id: int, db: Session = Depends(get_db)):
    return crud.deactivate_user(db, user_id)


@app.put("/api/users/{user_id}/roles", response_model=schemas.UserRead, tags=["Security"])
def assign_user_roles(user_id: int, payload: schemas.UserRoleAssignment, db: Session = Depends(get_db)):
    return crud.assign_user_roles(db, user_id, payload)


@app.patch("/api/users/{user_id}/password", tags=["Security"])
def change_user_password(user_id: int, payload: schemas.PasswordChangeRequest, db: Session = Depends(get_db)):
    return crud.change_user_password(db, user_id, payload)


@app.get("/api/users/{user_id}/effective-permissions", response_model=schemas.UserEffectivePermissions, tags=["Security"])
def get_user_effective_permissions(user_id: int, db: Session = Depends(get_db)):
    return crud.get_effective_permissions(db, user_id)


@app.get("/api/permissions", response_model=list[schemas.PermissionRead], tags=["Security"])
def list_permissions(skip: int = 0, limit: int = 500, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Permission, skip, limit)


@app.get("/api/roles", response_model=list[schemas.RoleRead], tags=["Security"])
def list_roles(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_roles_with_permissions(db, skip, limit)


@app.get("/api/roles/{role_id}", response_model=schemas.RoleRead, tags=["Security"])
def get_role(role_id: int, db: Session = Depends(get_db)):
    return crud.get_role_with_permissions(db, role_id)


@app.post("/api/roles", response_model=schemas.RoleRead, tags=["Security"])
def create_role(payload: schemas.RoleCreate, db: Session = Depends(get_db)):
    role = crud.create_record(db, models.Role, payload.model_dump())
    return crud.get_role_with_permissions(db, role.id)


@app.patch("/api/roles/{role_id}", response_model=schemas.RoleRead, tags=["Security"])
def update_role(role_id: int, payload: schemas.RoleUpdate, db: Session = Depends(get_db)):
    return crud.update_role(db, role_id, payload)


@app.put("/api/roles/{role_id}/permissions", response_model=schemas.RoleRead, tags=["Security"])
def assign_role_permissions(role_id: int, payload: schemas.RolePermissionUpdate, db: Session = Depends(get_db)):
    return crud.assign_role_permissions(db, role_id, payload)


@app.get("/api/patients", response_model=list[schemas.PatientRead], tags=["Patients"])
def list_patients(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Patient, skip, limit)


@app.post("/api/patients", response_model=schemas.PatientRead, tags=["Patients"])
def create_patient(payload: schemas.PatientCreate, db: Session = Depends(get_db)):
    return crud.create_patient(db, payload)


@app.get("/api/patients/{patient_id}", response_model=schemas.PatientRead, tags=["Patients"])
def get_patient(patient_id: int, db: Session = Depends(get_db)):
    return crud.get_record(db, models.Patient, patient_id)


@app.patch("/api/patients/{patient_id}", response_model=schemas.PatientRead, tags=["Patients"])
def update_patient(patient_id: int, payload: schemas.PatientUpdate, db: Session = Depends(get_db)):
    return crud.update_record(db, models.Patient, patient_id, payload.model_dump(exclude_unset=True))


@app.post("/api/patients/{patient_id}/photo", response_model=schemas.PatientPhotoUploadResponse, tags=["Patients"])
async def upload_patient_photo(
    patient_id: int,
    file: UploadFile = File(...),
    uploaded_by_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    patient = await clinical_services.upload_patient_photo(db, patient_id, file, uploaded_by_id)
    return {"patient": patient, "photo_url": patient.photo_url}


@app.get("/api/patients/{patient_id}/summary", response_model=schemas.PatientSummary, tags=["Clinical Record"])
def get_patient_summary(patient_id: int, db: Session = Depends(get_db)):
    return crud.get_patient_summary(db, patient_id)


@app.delete("/api/patients/{patient_id}", tags=["Patients"])
def void_patient(patient_id: int, db: Session = Depends(get_db)):
    return crud.soft_delete_record(db, models.Patient, patient_id)


@app.get("/api/contacts", response_model=list[schemas.PatientContactRead], tags=["Patients"])
def list_contacts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.PatientContact, skip, limit)


@app.post("/api/contacts", response_model=schemas.PatientContactRead, tags=["Patients"])
def create_contact(payload: schemas.PatientContactCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.PatientContact, payload.model_dump())


@app.get("/api/appointments", response_model=list[schemas.AppointmentRead], tags=["Appointments"])
def list_appointments(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Appointment, skip, limit)


@app.post("/api/appointments", response_model=schemas.AppointmentRead, tags=["Appointments"])
def create_appointment(payload: schemas.AppointmentCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Appointment, payload.model_dump())


@app.patch("/api/appointments/{appointment_id}", response_model=schemas.AppointmentRead, tags=["Appointments"])
def update_appointment(appointment_id: int, payload: dict, db: Session = Depends(get_db)):
    return crud.update_record(db, models.Appointment, appointment_id, payload)


@app.post("/api/appointments/{appointment_id}/sync-google", response_model=schemas.AppointmentRead, tags=["Appointments"])
def sync_appointment_google(appointment_id: int, payload: schemas.GoogleCalendarSyncRequest, db: Session = Depends(get_db)):
    return clinical_services.sync_appointment_to_google(db, appointment_id, payload)


@app.get("/api/consultations", response_model=list[schemas.ConsultationRead], tags=["Clinical Record"])
def list_consultations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Consultation, skip, limit)


@app.post("/api/consultations", response_model=schemas.ConsultationRead, tags=["Clinical Record"])
def create_consultation(payload: schemas.ConsultationCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Consultation, payload.model_dump())


@app.post("/api/clinical-encounters", response_model=schemas.ClinicalEncounterResponse, tags=["Clinical Record"])
def create_clinical_encounter(payload: schemas.ClinicalEncounterCreate, db: Session = Depends(get_db)):
    return clinical_services.create_clinical_encounter(db, payload)


@app.get("/api/clinical-notes", response_model=list[schemas.ClinicalNoteRead], tags=["Clinical Record"])
def list_clinical_notes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ClinicalNote, skip, limit)


@app.post("/api/clinical-notes", response_model=schemas.ClinicalNoteRead, tags=["Clinical Record"])
def create_clinical_note(payload: schemas.ClinicalNoteCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.ClinicalNote, payload.model_dump())


@app.get("/api/vital-signs", response_model=list[schemas.VitalSignsRead], tags=["Clinical Record"])
def list_vital_signs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.VitalSigns, skip, limit)


@app.post("/api/vital-signs", response_model=schemas.VitalSignsRead, tags=["Clinical Record"])
def create_vital_signs(payload: schemas.VitalSignsCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.VitalSigns, payload.model_dump())


@app.get("/api/medical-histories", response_model=list[schemas.MedicalHistoryRead], tags=["Clinical Record"])
def list_medical_histories(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.MedicalHistory, skip, limit)


@app.post("/api/medical-histories", response_model=schemas.MedicalHistoryRead, tags=["Clinical Record"])
def create_medical_history(payload: schemas.MedicalHistoryCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.MedicalHistory, payload.model_dump())


@app.get("/api/allergies", response_model=list[schemas.AllergyRead], tags=["Clinical Record"])
def list_allergies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Allergy, skip, limit)


@app.post("/api/allergies", response_model=schemas.AllergyRead, tags=["Clinical Record"])
def create_allergy(payload: schemas.AllergyCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Allergy, payload.model_dump())


@app.get("/api/diagnoses", response_model=list[schemas.DiagnosisRead], tags=["Clinical Record"])
def list_diagnoses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Diagnosis, skip, limit)


@app.post("/api/diagnoses", response_model=schemas.DiagnosisRead, tags=["Clinical Record"])
def create_diagnosis(payload: schemas.DiagnosisCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Diagnosis, payload.model_dump())


@app.get("/api/terminology/concepts", response_model=list[schemas.TerminologyConceptRead], tags=["Terminology"])
def list_terminology_concepts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.TerminologyConcept, skip, limit)


@app.post("/api/terminology/concepts", response_model=schemas.TerminologyConceptRead, tags=["Terminology"])
def create_terminology_concept(payload: schemas.TerminologyConceptCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.TerminologyConcept, payload.model_dump())


@app.get("/api/terminology/concepts/search", response_model=list[schemas.TerminologyConceptRead], tags=["Terminology"])
def search_terminology_concepts(system: str = "CIE-10", q: str = "", limit: int = 20, mode: str = "all", db: Session = Depends(get_db)):
    return clinical_services.search_terminology(db, system=system, q=q, limit=limit, mode=mode)


@app.post("/api/terminology/concepts/import-csv", tags=["Terminology"])
async def import_terminology_concepts_csv(
    file: UploadFile = File(...),
    system: str = Form("CIE-10"),
    organization_id: int | None = Form(1),
    db: Session = Depends(get_db),
):
    return await clinical_services.import_terminology_csv(db, file=file, system=system, organization_id=organization_id)


@app.post("/api/terminology/concepts/import-url", tags=["Terminology"])
async def import_terminology_concepts_url(payload: schemas.TerminologyImportUrlRequest, db: Session = Depends(get_db)):
    return await clinical_services.import_terminology_url(db, url=payload.url, system=payload.system, organization_id=payload.organization_id)


@app.get("/api/medications", response_model=list[schemas.MedicationRead], tags=["Clinical Record"])
def list_medications(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Medication, skip, limit)


@app.post("/api/medications", response_model=schemas.MedicationRead, tags=["Clinical Record"])
def create_medication(payload: schemas.MedicationCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Medication, payload.model_dump())


@app.get("/api/medication-catalog", response_model=list[schemas.MedicationCatalogItemRead], tags=["Terminology"])
def list_medication_catalog(q: str = "", limit: int = 20, db: Session = Depends(get_db)):
    return clinical_services.search_medication_catalog(db, q=q, limit=limit)


@app.post("/api/medication-catalog", response_model=schemas.MedicationCatalogItemRead, tags=["Terminology"])
def create_medication_catalog_item(payload: schemas.MedicationCatalogItemCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.MedicationCatalogItem, payload.model_dump())


@app.get("/api/clinical-decision-rules", response_model=list[schemas.ClinicalDecisionRuleRead], tags=["CDSS"])
def list_clinical_decision_rules(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ClinicalDecisionRule, skip, limit)


@app.post("/api/clinical-decision-rules", response_model=schemas.ClinicalDecisionRuleRead, tags=["CDSS"])
def create_clinical_decision_rule(payload: schemas.ClinicalDecisionRuleCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.ClinicalDecisionRule, payload.model_dump())


@app.get("/api/clinical-alerts", response_model=list[schemas.ClinicalAlertRead], tags=["CDSS"])
def list_clinical_alerts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ClinicalAlert, skip, limit)


@app.post("/api/cdss/evaluate-prescription", response_model=schemas.PrescriptionSafetyResponse, tags=["CDSS"])
def evaluate_prescription(payload: schemas.PrescriptionSafetyRequest, db: Session = Depends(get_db)):
    return clinical_services.evaluate_prescription_safety(db, payload)


@app.get("/api/prescriptions", response_model=list[schemas.PrescriptionRead], tags=["Clinical Record"])
def list_prescriptions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Prescription, skip, limit)


@app.post("/api/prescriptions", response_model=schemas.PrescriptionRead, tags=["Clinical Record"])
def create_prescription(payload: schemas.PrescriptionCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Prescription, payload.model_dump())


@app.get("/api/lab-orders", response_model=list[schemas.LabOrderRead], tags=["Orders"])
def list_lab_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.LabOrder, skip, limit)


@app.post("/api/lab-orders", response_model=schemas.LabOrderRead, tags=["Orders"])
def create_lab_order(payload: schemas.LabOrderCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.LabOrder, payload.model_dump())


@app.get("/api/imaging-orders", response_model=list[schemas.ImagingOrderRead], tags=["Orders"])
def list_imaging_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ImagingOrder, skip, limit)


@app.post("/api/imaging-orders", response_model=schemas.ImagingOrderRead, tags=["Orders"])
def create_imaging_order(payload: schemas.ImagingOrderCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.ImagingOrder, payload.model_dump())


@app.get("/api/imaging/studies", response_model=list[schemas.ImagingStudyRead], tags=["Imaging + AI"])
def list_imaging_studies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ImagingStudy, skip, limit)


@app.post("/api/imaging/studies", response_model=schemas.ImagingStudyRead, tags=["Imaging + AI"])
def create_imaging_study(payload: schemas.ImagingStudyCreate, db: Session = Depends(get_db)):
    return imaging_services.create_imaging_study(db, payload)


@app.post("/api/imaging/studies/upload", response_model=schemas.ImagingStudyUploadResponse, tags=["Imaging + AI"])
async def upload_imaging_study(
    file: UploadFile = File(...),
    patient_id: int = Form(...),
    organization_id: int = Form(1),
    branch_id: int = Form(1),
    consultation_id: int | None = Form(None),
    provider_id: int | None = Form(None),
    uploaded_by_id: int | None = Form(None),
    imaging_order_id: int | None = Form(None),
    modality: str | None = Form(None),
    study_description: str | None = Form(None),
    db: Session = Depends(get_db),
):
    attachment, study = await clinical_services.create_imaging_study_from_upload(
        db=db,
        file=file,
        patient_id=patient_id,
        organization_id=organization_id,
        branch_id=branch_id,
        consultation_id=consultation_id,
        provider_id=provider_id,
        uploaded_by_id=uploaded_by_id,
        imaging_order_id=imaging_order_id,
        modality=modality,
        study_description=study_description,
    )
    return {"attachment": attachment, "imaging_study": study}


@app.post("/api/imaging/orthanc/sync", response_model=list[schemas.ImagingStudyRead], tags=["Imaging + AI"])
def sync_orthanc_studies(organization_id: int = 1, branch_id: int = 1, db: Session = Depends(get_db)):
    return imaging_services.sync_studies_from_orthanc(db, organization_id=organization_id, branch_id=branch_id)


@app.post("/api/imaging/studies/{study_id}/analyze", response_model=schemas.AiImagingAnalysisRead, tags=["Imaging + AI"])
def analyze_imaging_study(study_id: int, payload: schemas.AiImagingAnalyzeRequest, db: Session = Depends(get_db)):
    return imaging_services.create_ai_analysis(db, study_id, payload)


@app.get("/api/imaging/ai-analyses", response_model=list[schemas.AiImagingAnalysisRead], tags=["Imaging + AI"])
def list_ai_imaging_analyses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.AiImagingAnalysis, skip, limit)


@app.post("/api/imaging/ai-analyses/{analysis_id}/review", response_model=schemas.AiImagingAnalysisRead, tags=["Imaging + AI"])
def review_ai_imaging_analysis(analysis_id: int, payload: schemas.AiImagingReviewRequest, db: Session = Depends(get_db)):
    return imaging_services.review_ai_analysis(db, analysis_id, payload)


@app.get("/api/diagnostic-reports", response_model=list[schemas.DiagnosticReportRead], tags=["Imaging + AI"])
def list_diagnostic_reports(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.DiagnosticReport, skip, limit)


@app.post("/api/diagnostic-reports", response_model=schemas.DiagnosticReportRead, tags=["Imaging + AI"])
def create_diagnostic_report(payload: schemas.DiagnosticReportCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.DiagnosticReport, payload.model_dump())


@app.get("/api/fhir/imaging-studies/{study_id}", tags=["FHIR"])
def get_imaging_study_fhir(study_id: int, db: Session = Depends(get_db)):
    study = crud.get_record(db, models.ImagingStudy, study_id)
    return imaging_services.build_imaging_study_fhir(study)


@app.get("/api/fhir/diagnostic-reports/{report_id}", tags=["FHIR"])
def get_diagnostic_report_fhir(report_id: int, db: Session = Depends(get_db)):
    report = crud.get_record(db, models.DiagnosticReport, report_id)
    study = crud.get_record(db, models.ImagingStudy, report.imaging_study_id) if report.imaging_study_id else None
    analysis = crud.get_record(db, models.AiImagingAnalysis, report.ai_analysis_id) if report.ai_analysis_id else None
    return imaging_services.build_diagnostic_report_fhir(report, study, analysis)


@app.get("/api/files", response_model=list[schemas.FileAttachmentRead], tags=["Files"])
def list_files(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.FileAttachment, skip, limit)


@app.post("/api/files", response_model=schemas.FileAttachmentRead, tags=["Files"])
def create_file(payload: schemas.FileAttachmentCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.FileAttachment, payload.model_dump())


@app.post("/api/files/upload", response_model=schemas.FileUploadResponse, tags=["Files"])
async def upload_file_attachment(
    file: UploadFile = File(...),
    patient_id: int = Form(...),
    consultation_id: int | None = Form(None),
    uploaded_by_id: int | None = Form(None),
    category: str = Form("clinico"),
    db: Session = Depends(get_db),
):
    attachment = await clinical_services.create_file_attachment_from_upload(
        db=db,
        file=file,
        patient_id=patient_id,
        consultation_id=consultation_id,
        uploaded_by_id=uploaded_by_id,
        category=category,
    )
    return {"attachment": attachment}


@app.get("/api/products-services", response_model=list[schemas.ProductServiceRead], tags=["Billing"])
def list_products_services(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ProductService, skip, limit)


@app.post("/api/products-services", response_model=schemas.ProductServiceRead, tags=["Billing"])
def create_product_service(payload: schemas.ProductServiceCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.ProductService, payload.model_dump())


@app.get("/api/inventory", response_model=list[schemas.InventoryItemRead], tags=["Billing"])
def list_inventory(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.InventoryItem, skip, limit)


@app.post("/api/inventory", response_model=schemas.InventoryItemRead, tags=["Billing"])
def create_inventory(payload: schemas.InventoryItemCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.InventoryItem, payload.model_dump())


@app.get("/api/invoices", response_model=list[schemas.InvoiceRead], tags=["Billing"])
def list_invoices(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Invoice, skip, limit)


@app.post("/api/invoices", response_model=schemas.InvoiceRead, tags=["Billing"])
def create_invoice(payload: schemas.InvoiceCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Invoice, payload.model_dump())


@app.get("/api/payments", response_model=list[schemas.PaymentRead], tags=["Billing"])
def list_payments(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Payment, skip, limit)


@app.post("/api/payments", response_model=schemas.PaymentRead, tags=["Billing"])
def create_payment(payload: schemas.PaymentCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Payment, payload.model_dump())


@app.get("/api/cash-sessions", response_model=list[schemas.CashSessionRead], tags=["Billing"])
def list_cash_sessions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.CashSession, skip, limit)


@app.post("/api/cash-sessions", response_model=schemas.CashSessionRead, tags=["Billing"])
def create_cash_session(payload: schemas.CashSessionCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.CashSession, payload.model_dump())


@app.get("/api/print-jobs", response_model=list[schemas.PrintJobRead], tags=["Billing"])
def list_print_jobs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.PrintJob, skip, limit)


@app.post("/api/print-jobs/tickets", response_model=schemas.PrintJobRead, tags=["Billing"])
def create_ticket_print_job(payload: schemas.PrintTicketRequest, db: Session = Depends(get_db)):
    return imaging_services.create_ticket_print_job(db, payload)


@app.get("/api/leads", response_model=list[schemas.CRMLeadRead], tags=["CRM"])
def list_leads(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.CRMLead, skip, limit)


@app.post("/api/leads", response_model=schemas.CRMLeadRead, tags=["CRM"])
def create_lead(payload: schemas.CRMLeadCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.CRMLead, payload.model_dump())


@app.get("/api/marketing-campaigns", response_model=list[schemas.MarketingCampaignRead], tags=["CRM"])
def list_campaigns(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.MarketingCampaign, skip, limit)


@app.post("/api/marketing-campaigns", response_model=schemas.MarketingCampaignRead, tags=["CRM"])
def create_campaign(payload: schemas.MarketingCampaignCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.MarketingCampaign, payload.model_dump())


@app.get("/api/messages", response_model=list[schemas.MessageLogRead], tags=["CRM"])
def list_messages(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.MessageLog, skip, limit)


@app.post("/api/messages", response_model=schemas.MessageLogRead, tags=["CRM"])
def create_message(payload: schemas.MessageLogCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.MessageLog, payload.model_dump())


@app.get("/api/telemedicine-sessions", response_model=list[schemas.TelemedicineSessionRead], tags=["Telemedicine"])
def list_telemedicine_sessions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.TelemedicineSession, skip, limit)


@app.post("/api/telemedicine-sessions", response_model=schemas.TelemedicineSessionRead, tags=["Telemedicine"])
def create_telemedicine_session(payload: schemas.TelemedicineSessionCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.TelemedicineSession, payload.model_dump())


@app.get("/api/rooms", response_model=list[schemas.RoomRead], tags=["Hospitalization"])
def list_rooms(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Room, skip, limit)


@app.post("/api/rooms", response_model=schemas.RoomRead, tags=["Hospitalization"])
def create_room(payload: schemas.RoomCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Room, payload.model_dump())


@app.get("/api/beds", response_model=list[schemas.BedRead], tags=["Hospitalization"])
def list_beds(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.Bed, skip, limit)


@app.post("/api/beds", response_model=schemas.BedRead, tags=["Hospitalization"])
def create_bed(payload: schemas.BedCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.Bed, payload.model_dump())


@app.get("/api/hospital-admissions", response_model=list[schemas.HospitalAdmissionRead], tags=["Hospitalization"])
def list_hospital_admissions(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.HospitalAdmission, skip, limit)


@app.post("/api/hospital-admissions", response_model=schemas.HospitalAdmissionRead, tags=["Hospitalization"])
def create_hospital_admission(payload: schemas.HospitalAdmissionCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.HospitalAdmission, payload.model_dump())


@app.get("/api/nursing-notes", response_model=list[schemas.NursingNoteRead], tags=["Hospitalization"])
def list_nursing_notes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.NursingNote, skip, limit)


@app.post("/api/nursing-notes", response_model=schemas.NursingNoteRead, tags=["Hospitalization"])
def create_nursing_note(payload: schemas.NursingNoteCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.NursingNote, payload.model_dump())


@app.get("/api/medical-orders", response_model=list[schemas.MedicalOrderRead], tags=["Hospitalization"])
def list_medical_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.MedicalOrder, skip, limit)


@app.post("/api/medical-orders", response_model=schemas.MedicalOrderRead, tags=["Hospitalization"])
def create_medical_order(payload: schemas.MedicalOrderCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.MedicalOrder, payload.model_dump())


@app.get("/api/discharge-summaries", response_model=list[schemas.DischargeSummaryRead], tags=["Hospitalization"])
def list_discharge_summaries(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.DischargeSummary, skip, limit)


@app.post("/api/discharge-summaries", response_model=schemas.DischargeSummaryRead, tags=["Hospitalization"])
def create_discharge_summary(payload: schemas.DischargeSummaryCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.DischargeSummary, payload.model_dump())


@app.get("/api/clinical-templates", response_model=list[schemas.ClinicalTemplateRead], tags=["Clinical Templates"])
def list_clinical_templates(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.ClinicalTemplate, skip, limit)


@app.post("/api/clinical-templates", response_model=schemas.ClinicalTemplateRead, tags=["Clinical Templates"])
def create_clinical_template(payload: schemas.ClinicalTemplateCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.ClinicalTemplate, payload.model_dump())


@app.get("/api/support-tickets", response_model=list[schemas.SupportTicketRead], tags=["Support"])
def list_support_tickets(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.SupportTicket, skip, limit)


@app.post("/api/support-tickets", response_model=schemas.SupportTicketRead, tags=["Support"])
def create_support_ticket(payload: schemas.SupportTicketCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.SupportTicket, payload.model_dump())


@app.get("/api/integration-settings", response_model=list[schemas.IntegrationSettingRead], tags=["Integrations"])
def list_integration_settings(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.IntegrationSetting, skip, limit)


@app.post("/api/integration-settings", response_model=schemas.IntegrationSettingRead, tags=["Integrations"])
def create_integration_setting(payload: schemas.IntegrationSettingCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.IntegrationSetting, payload.model_dump())


@app.get("/api/integrations/readiness", response_model=list[schemas.IntegrationReadiness], tags=["Integrations"])
def get_integration_readiness(db: Session = Depends(get_db)):
    return clinical_services.integration_readiness(db)


@app.get("/api/ai-runtime-settings", response_model=list[schemas.AiRuntimeSettingRead], tags=["AI Runtime"])
def list_ai_runtime_settings(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.AiRuntimeSetting, skip, limit)


@app.post("/api/ai-runtime-settings", response_model=schemas.AiRuntimeSettingRead, tags=["AI Runtime"])
def create_ai_runtime_setting(payload: schemas.AiRuntimeSettingCreate, db: Session = Depends(get_db)):
    return crud.create_record(db, models.AiRuntimeSetting, payload.model_dump())


@app.get("/api/data-export-jobs", response_model=list[schemas.DataExportJobRead], tags=["Research ETL"])
def list_data_export_jobs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.list_records(db, models.DataExportJob, skip, limit)


@app.post("/api/data-export-jobs", response_model=schemas.DataExportJobRead, tags=["Research ETL"])
def create_data_export_job(payload: schemas.DataExportJobCreate, db: Session = Depends(get_db)):
    return clinical_services.create_data_export_job(db, payload)


@app.get("/api/audit-logs", response_model=list[schemas.AuditLogRead], tags=["Audit"])
def list_audit_logs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return db.query(models.AuditLog).order_by(models.AuditLog.id.desc()).offset(skip).limit(limit).all()
