from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.sql import func

from .database import Base


class TimestampMixin:
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(180), index=True, nullable=False)
    legal_name = Column(String(220), nullable=True)
    tax_id = Column(String(60), nullable=True)
    phone = Column(String(40), nullable=True)
    email = Column(String(180), nullable=True)
    brand_color = Column(String(20), default="#2563eb")
    feature_flags = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True, nullable=False)


class ClinicBranch(Base, TimestampMixin):
    __tablename__ = "clinic_branches"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    code = Column(String(40), nullable=True, index=True)
    address = Column(String(255), nullable=True)
    phone = Column(String(40), nullable=True)
    timezone = Column(String(80), default="America/Lima")
    is_active = Column(Boolean, default=True, nullable=False)


class Role(Base, TimestampMixin):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    scope = Column(String(40), default="organization")
    is_system = Column(Boolean, default=False, nullable=False)


class Permission(Base, TimestampMixin):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(120), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    module = Column(String(80), nullable=False)


class RolePermission(Base, TimestampMixin):
    __tablename__ = "role_permissions"

    id = Column(Integer, primary_key=True, index=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, index=True)
    permission_id = Column(Integer, ForeignKey("permissions.id"), nullable=False, index=True)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    email = Column(String(180), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(180), nullable=False)
    role_title = Column(String(120), nullable=True)
    license_number = Column(String(80), nullable=True)
    specialty = Column(String(120), nullable=True)
    phone = Column(String(40), nullable=True)
    two_factor_enabled = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class UserRole(Base, TimestampMixin):
    __tablename__ = "user_roles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)


class Patient(Base, TimestampMixin):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    medical_record_number = Column(String(80), unique=True, nullable=False, index=True)
    first_name = Column(String(120), nullable=False)
    last_name = Column(String(120), nullable=False)
    document_type = Column(String(40), default="DNI")
    document_id = Column(String(80), index=True, nullable=False)
    birth_date = Column(Date, nullable=True)
    sex = Column(String(40), nullable=True)
    phone = Column(String(40), nullable=True)
    email = Column(String(180), nullable=True)
    address = Column(String(255), nullable=True)
    photo_url = Column(String(500), nullable=True)
    emergency_contact_name = Column(String(180), nullable=True)
    emergency_contact_phone = Column(String(40), nullable=True)
    acquisition_source = Column(String(80), nullable=True)
    preferred_language = Column(String(40), default="es")
    is_active = Column(Boolean, default=True, nullable=False)


class PatientContact(Base, TimestampMixin):
    __tablename__ = "patient_contacts"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    relationship = Column(String(80), nullable=True)
    phone = Column(String(40), nullable=True)
    email = Column(String(180), nullable=True)
    address = Column(String(255), nullable=True)
    is_emergency = Column(Boolean, default=False, nullable=False)


class Appointment(Base, TimestampMixin):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=True, index=True)
    start_time = Column(DateTime(timezone=True), nullable=False, index=True)
    end_time = Column(DateTime(timezone=True), nullable=False)
    duration_minutes = Column(Integer, default=30)
    status = Column(String(40), default="programada", nullable=False, index=True)
    appointment_type = Column(String(40), default="presencial")
    reason = Column(String(255), nullable=True)
    recurrence_rule = Column(String(255), nullable=True)
    check_in_at = Column(DateTime(timezone=True), nullable=True)
    check_out_at = Column(DateTime(timezone=True), nullable=True)
    telemedicine_url = Column(String(255), nullable=True)
    billing_status = Column(String(40), default="pendiente")
    google_calendar_event_id = Column(String(180), nullable=True, index=True)
    google_calendar_id = Column(String(180), nullable=True)
    sync_status = Column(String(40), default="pending", nullable=False, index=True)
    google_meet_link = Column(String(255), nullable=True)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    sync_error_message = Column(Text, nullable=True)
    sync_direction = Column(String(40), default="internal_to_google")


class Consultation(Base, TimestampMixin):
    __tablename__ = "consultations"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    ended_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(40), default="en_atencion", nullable=False)
    chief_complaint = Column(Text, nullable=True)
    assessment = Column(Text, nullable=True)
    plan = Column(Text, nullable=True)


class ClinicalNote(Base, TimestampMixin):
    __tablename__ = "clinical_notes"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    note_type = Column(String(80), default="evolucion")
    content = Column(Text, nullable=False)
    rich_text = Column(JSON, default=dict)
    template_id = Column(String(80), nullable=True)
    signed_at = Column(DateTime(timezone=True), nullable=True)


class VitalSigns(Base, TimestampMixin):
    __tablename__ = "vital_signs"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now())
    height_cm = Column(Float, nullable=True)
    weight_kg = Column(Float, nullable=True)
    bmi = Column(Float, nullable=True)
    temperature_c = Column(Float, nullable=True)
    respiratory_rate = Column(Integer, nullable=True)
    blood_pressure_systolic = Column(Integer, nullable=True)
    blood_pressure_diastolic = Column(Integer, nullable=True)
    heart_rate = Column(Integer, nullable=True)
    oxygen_saturation = Column(Float, nullable=True)
    head_circumference_cm = Column(Float, nullable=True)
    muscle_mass_kg = Column(Float, nullable=True)
    body_fat_percentage = Column(Float, nullable=True)


class MedicalHistory(Base, TimestampMixin):
    __tablename__ = "medical_histories"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    category = Column(String(80), nullable=False, index=True)
    description = Column(Text, nullable=False)
    onset_date = Column(Date, nullable=True)
    status = Column(String(40), default="activo")


class Allergy(Base, TimestampMixin):
    __tablename__ = "allergies"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    allergen = Column(String(180), nullable=False)
    reaction = Column(String(255), nullable=True)
    severity = Column(String(40), default="no_especificada")
    status = Column(String(40), default="activa")


class Diagnosis(Base, TimestampMixin):
    __tablename__ = "diagnoses"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    code = Column(String(40), nullable=False, index=True)
    coding_system = Column(String(40), default="CIE-10")
    description = Column(String(255), nullable=False)
    diagnosis_type = Column(String(40), default="presuntivo")
    status = Column(String(40), default="activo")


class TerminologyConcept(Base, TimestampMixin):
    __tablename__ = "terminology_concepts"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True, index=True)
    system = Column(String(80), nullable=False, index=True)
    code = Column(String(80), nullable=False, index=True)
    display = Column(String(255), nullable=False)
    category = Column(String(80), nullable=True)
    synonyms = Column(JSON, default=list)
    metadata_json = Column(JSON, default=dict)
    source = Column(String(120), nullable=True)
    source_version = Column(String(80), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)


class Medication(Base, TimestampMixin):
    __tablename__ = "medications"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    dosage = Column(String(120), nullable=True)
    frequency = Column(String(120), nullable=True)
    route = Column(String(80), nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    active = Column(Boolean, default=True, nullable=False)


class MedicationCatalogItem(Base, TimestampMixin):
    __tablename__ = "medication_catalog_items"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True, index=True)
    rxnorm_cui = Column(String(80), nullable=True, index=True)
    name = Column(String(180), nullable=False, index=True)
    ingredient = Column(String(180), nullable=True, index=True)
    dose_form = Column(String(120), nullable=True)
    route = Column(String(80), nullable=True)
    strength = Column(String(80), nullable=True)
    source = Column(String(120), default="local")
    warnings = Column(JSON, default=list)
    contraindications = Column(JSON, default=list)
    metadata_json = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True, nullable=False)


class Prescription(Base, TimestampMixin):
    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    medications = Column(JSON, default=list)
    instructions = Column(Text, nullable=True)
    status = Column(String(40), default="emitida")
    pdf_url = Column(String(255), nullable=True)
    issued_at = Column(DateTime(timezone=True), server_default=func.now())


class ClinicalDecisionRule(Base, TimestampMixin):
    __tablename__ = "clinical_decision_rules"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    code = Column(String(120), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    rule_type = Column(String(80), default="medication_safety")
    severity = Column(String(40), default="media")
    trigger = Column(JSON, default=dict)
    action = Column(String(40), default="warn")
    message = Column(Text, nullable=False)
    evidence_url = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)


class ClinicalAlert(Base, TimestampMixin):
    __tablename__ = "clinical_alerts"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    rule_id = Column(Integer, ForeignKey("clinical_decision_rules.id"), nullable=True, index=True)
    severity = Column(String(40), default="media", nullable=False)
    status = Column(String(40), default="activa", nullable=False, index=True)
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    evidence = Column(JSON, default=dict)
    acknowledged_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)


class LabOrder(Base, TimestampMixin):
    __tablename__ = "lab_orders"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    order_code = Column(String(80), nullable=True, index=True)
    priority = Column(String(40), default="rutina")
    status = Column(String(40), default="solicitada")
    tests = Column(JSON, default=list)
    result_summary = Column(Text, nullable=True)


class ImagingOrder(Base, TimestampMixin):
    __tablename__ = "imaging_orders"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    order_code = Column(String(80), nullable=True, index=True)
    modality = Column(String(60), nullable=True)
    status = Column(String(40), default="solicitada")
    study_description = Column(String(255), nullable=True)
    result_summary = Column(Text, nullable=True)


class ImagingStudy(Base, TimestampMixin):
    __tablename__ = "imaging_studies"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    imaging_order_id = Column(Integer, ForeignKey("imaging_orders.id"), nullable=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    orthanc_study_id = Column(String(120), nullable=True, index=True)
    study_instance_uid = Column(String(180), nullable=False, index=True)
    series_instance_uid = Column(String(180), nullable=True, index=True)
    sop_instance_uid = Column(String(180), nullable=True, index=True)
    accession_number = Column(String(120), nullable=True, index=True)
    modality = Column(String(60), nullable=True)
    body_site = Column(String(120), nullable=True)
    study_description = Column(String(255), nullable=True)
    study_date = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(40), default="disponible", nullable=False)
    viewer_url = Column(String(500), nullable=True)
    dicom_metadata = Column(JSON, default=dict)
    deidentified_metadata = Column(JSON, default=dict)


class AiImagingAnalysis(Base, TimestampMixin):
    __tablename__ = "ai_imaging_analyses"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    imaging_study_id = Column(Integer, ForeignKey("imaging_studies.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    reviewed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    prompt = Column(Text, nullable=False)
    model_name = Column(String(120), default="MedGemma")
    model_version = Column(String(80), default="configured-endpoint")
    result_type = Column(String(80), default="preinforme_ia_no_validado", nullable=False)
    result_text = Column(Text, nullable=False)
    status = Column(String(40), default="borrador", nullable=False, index=True)
    physician_notes = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    metadata_json = Column(JSON, default=dict)


class DiagnosticReport(Base, TimestampMixin):
    __tablename__ = "diagnostic_reports"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    imaging_study_id = Column(Integer, ForeignKey("imaging_studies.id"), nullable=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    ai_analysis_id = Column(Integer, ForeignKey("ai_imaging_analyses.id"), nullable=True, index=True)
    report_type = Column(String(80), default="imagen")
    status = Column(String(40), default="borrador", nullable=False, index=True)
    findings = Column(Text, nullable=True)
    conclusion = Column(Text, nullable=True)
    recommendations = Column(Text, nullable=True)
    fhir_payload = Column(JSON, default=dict)
    pdf_url = Column(String(255), nullable=True)
    signed_at = Column(DateTime(timezone=True), nullable=True)


class ClinicalTemplate(Base, TimestampMixin):
    __tablename__ = "clinical_templates"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    code = Column(String(120), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    specialty = Column(String(120), nullable=False, index=True)
    description = Column(Text, nullable=True)
    renderer = Column(String(80), default="openmrs-form-engine-compatible")
    schema_json = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True, nullable=False)


class FileAttachment(Base, TimestampMixin):
    __tablename__ = "file_attachments"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(120), nullable=True)
    storage_path = Column(String(500), nullable=False)
    category = Column(String(80), nullable=True)
    metadata_json = Column(JSON, default=dict)


class ProductService(Base, TimestampMixin):
    __tablename__ = "product_services"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    sku = Column(String(80), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    category = Column(String(80), default="servicio")
    description = Column(Text, nullable=True)
    price = Column(Numeric(12, 2), nullable=False, default=0)
    cost = Column(Numeric(12, 2), nullable=True)
    requires_inventory = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class InventoryItem(Base, TimestampMixin):
    __tablename__ = "inventory_items"

    id = Column(Integer, primary_key=True, index=True)
    product_service_id = Column(Integer, ForeignKey("product_services.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    stock_quantity = Column(Float, default=0)
    min_stock = Column(Float, default=0)
    batch_number = Column(String(80), nullable=True)
    expiration_date = Column(Date, nullable=True)
    location = Column(String(120), nullable=True)


class Invoice(Base, TimestampMixin):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True, index=True)
    number = Column(String(80), nullable=False, unique=True, index=True)
    issue_date = Column(Date, server_default=func.current_date())
    due_date = Column(Date, nullable=True)
    status = Column(String(40), default="pendiente")
    subtotal = Column(Numeric(12, 2), nullable=False, default=0)
    tax = Column(Numeric(12, 2), nullable=False, default=0)
    total = Column(Numeric(12, 2), nullable=False, default=0)
    balance = Column(Numeric(12, 2), nullable=False, default=0)
    currency = Column(String(12), default="PEN")
    line_items = Column(JSON, default=list)


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True, index=True)
    amount = Column(Numeric(12, 2), nullable=False)
    method = Column(String(80), nullable=False)
    paid_at = Column(DateTime(timezone=True), server_default=func.now())
    reference = Column(String(120), nullable=True)
    status = Column(String(40), default="confirmado")


class CashSession(Base, TimestampMixin):
    __tablename__ = "cash_sessions"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    opened_by_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    closed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    opened_at = Column(DateTime(timezone=True), server_default=func.now())
    closed_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(40), default="abierta", nullable=False, index=True)
    opening_amount = Column(Numeric(12, 2), nullable=False, default=0)
    expected_amount = Column(Numeric(12, 2), nullable=False, default=0)
    closing_amount = Column(Numeric(12, 2), nullable=True)
    variance = Column(Numeric(12, 2), nullable=True)
    notes = Column(Text, nullable=True)


class PrintJob(Base, TimestampMixin):
    __tablename__ = "print_jobs"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True, index=True)
    payment_id = Column(Integer, ForeignKey("payments.id"), nullable=True, index=True)
    cash_session_id = Column(Integer, ForeignKey("cash_sessions.id"), nullable=True, index=True)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    job_type = Column(String(80), default="ticket")
    printer_name = Column(String(180), nullable=True)
    status = Column(String(40), default="pendiente", nullable=False, index=True)
    payload = Column(JSON, default=dict)
    escpos_commands = Column(JSON, default=list)
    qr_payload = Column(String(500), nullable=True)
    printed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)


class CRMLead(Base, TimestampMixin):
    __tablename__ = "crm_leads"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)
    full_name = Column(String(180), nullable=False)
    phone = Column(String(40), nullable=True)
    email = Column(String(180), nullable=True)
    acquisition_channel = Column(String(80), default="otro")
    status = Column(String(40), default="nuevo", index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    next_follow_up = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)


class MarketingCampaign(Base, TimestampMixin):
    __tablename__ = "marketing_campaigns"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    channel = Column(String(80), default="whatsapp")
    segment = Column(JSON, default=dict)
    status = Column(String(40), default="borrador")
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    metrics = Column(JSON, default=dict)


class MessageLog(Base, TimestampMixin):
    __tablename__ = "message_logs"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)
    lead_id = Column(Integer, ForeignKey("crm_leads.id"), nullable=True, index=True)
    campaign_id = Column(Integer, ForeignKey("marketing_campaigns.id"), nullable=True, index=True)
    channel = Column(String(80), nullable=False)
    recipient = Column(String(180), nullable=False)
    subject = Column(String(180), nullable=True)
    body = Column(Text, nullable=False)
    status = Column(String(40), default="pendiente")
    sent_at = Column(DateTime(timezone=True), nullable=True)
    provider_response = Column(JSON, default=dict)


class TelemedicineSession(Base, TimestampMixin):
    __tablename__ = "telemedicine_sessions"

    id = Column(Integer, primary_key=True, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    unique_link = Column(String(255), nullable=False, unique=True)
    external_provider = Column(String(80), nullable=True)
    consent_signed = Column(Boolean, default=False, nullable=False)
    status = Column(String(40), default="programada")
    started_at = Column(DateTime(timezone=True), nullable=True)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    chat_transcript = Column(JSON, default=list)
    attachment_ids = Column(JSON, default=list)
    clinical_note_id = Column(Integer, ForeignKey("clinical_notes.id"), nullable=True, index=True)


class SupportTicket(Base, TimestampMixin):
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    module = Column(String(80), nullable=True)
    category = Column(String(80), nullable=False)
    priority = Column(String(40), default="media")
    status = Column(String(40), default="abierto")
    subject = Column(String(180), nullable=False)
    description = Column(Text, nullable=True)
    assigned_to_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    comments = Column(JSON, default=list)


class Room(Base, TimestampMixin):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    floor = Column(String(80), nullable=True)
    service = Column(String(120), nullable=True)
    name = Column(String(120), nullable=False)
    room_type = Column(String(80), default="consulta")
    status = Column(String(40), default="activa")


class Bed(Base, TimestampMixin):
    __tablename__ = "beds"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False, index=True)
    code = Column(String(80), nullable=False, index=True)
    status = Column(String(40), default="libre", index=True)
    current_patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)


class HospitalAdmission(Base, TimestampMixin):
    __tablename__ = "hospital_admissions"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    bed_id = Column(Integer, ForeignKey("beds.id"), nullable=False, index=True)
    attending_physician_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    service = Column(String(120), nullable=False)
    admitted_at = Column(DateTime(timezone=True), server_default=func.now())
    discharged_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(40), default="admitido")
    reason = Column(Text, nullable=True)
    discharge_summary_id = Column(Integer, nullable=True)


class NursingNote(Base, TimestampMixin):
    __tablename__ = "nursing_notes"

    id = Column(Integer, primary_key=True, index=True)
    admission_id = Column(Integer, ForeignKey("hospital_admissions.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    nurse_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now())
    note = Column(Text, nullable=False)
    vital_signs = Column(JSON, default=dict)
    fluid_balance = Column(JSON, default=dict)


class MedicalOrder(Base, TimestampMixin):
    __tablename__ = "medical_orders"

    id = Column(Integer, primary_key=True, index=True)
    admission_id = Column(Integer, ForeignKey("hospital_admissions.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    order_type = Column(String(80), nullable=False)
    instructions = Column(Text, nullable=False)
    status = Column(String(40), default="activa")
    scheduled_for = Column(DateTime(timezone=True), nullable=True)


class DischargeSummary(Base, TimestampMixin):
    __tablename__ = "discharge_summaries"

    id = Column(Integer, primary_key=True, index=True)
    admission_id = Column(Integer, ForeignKey("hospital_admissions.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    provider_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    summary = Column(Text, nullable=False)
    recommendations = Column(Text, nullable=True)
    follow_up_date = Column(Date, nullable=True)
    pdf_url = Column(String(255), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)
    action = Column(String(80), nullable=False)
    entity_name = Column(String(120), nullable=False)
    entity_id = Column(String(80), nullable=False)
    before_data = Column(JSON, default=dict)
    after_data = Column(JSON, default=dict)
    ip_address = Column(String(80), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IntegrationSetting(Base, TimestampMixin):
    __tablename__ = "integration_settings"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    provider = Column(String(120), nullable=False)
    integration_type = Column(String(80), nullable=False)
    config = Column(JSON, default=dict)
    status = Column(String(40), default="pendiente")
    last_sync_at = Column(DateTime(timezone=True), nullable=True)


class ClinicConfiguration(Base, TimestampMixin):
    __tablename__ = "clinic_configurations"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    section = Column(String(80), nullable=False, index=True)
    config = Column(JSON, default=dict)
    status = Column(String(40), default="activo", nullable=False)


class AiRuntimeSetting(Base, TimestampMixin):
    __tablename__ = "ai_runtime_settings"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    runtime_type = Column(String(80), nullable=False, index=True)
    model_family = Column(String(120), default="MedGemma")
    endpoint_url = Column(String(500), nullable=True)
    hardware_profile = Column(String(180), nullable=True)
    privacy_mode = Column(String(80), default="deidentified_only")
    status = Column(String(40), default="preparado", nullable=False)
    notes = Column(Text, nullable=True)
    config = Column(JSON, default=dict)


class DataExportJob(Base, TimestampMixin):
    __tablename__ = "data_export_jobs"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("clinic_branches.id"), nullable=True, index=True)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    export_type = Column(String(80), default="clinical_research")
    anonymized = Column(Boolean, default=True, nullable=False)
    status = Column(String(40), default="pendiente", nullable=False, index=True)
    filters = Column(JSON, default=dict)
    output_format = Column(String(40), default="csv")
    file_url = Column(String(500), nullable=True)
    record_count = Column(Integer, default=0)
    notes = Column(Text, nullable=True)


class RefreshToken(Base, TimestampMixin):
    """Refresh token persistido (hash SHA-256) para rotacion en cookie httpOnly.

    El plano nunca se guarda: el cliente lleva el plano en cookie, el servidor
    busca por hash. `rotated_from_id` apunta al token anterior cuando se rota,
    util para auditar cadenas de refresh.
    """

    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    issued_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    rotated_from_id = Column(Integer, ForeignKey("refresh_tokens.id", ondelete="SET NULL"), nullable=True)
    user_agent = Column(String(255), nullable=True)
    ip_address = Column(String(64), nullable=True)


class AuthAttempt(Base, TimestampMixin):
    """Registro auditable de intentos de login para lockout suave y forenses.

    `reason` toma valores: 'ok', 'bad_password', 'user_disabled', 'unknown_user',
    'rate_limited', 'locked'. Solo 'bad_password' cuenta hacia el lockout (asi
    el rate-limit por IP no DOS-lockea cuentas de victimas).
    """

    __tablename__ = "auth_attempts"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False, index=True)
    ip_address = Column(String(64), nullable=True, index=True)
    success = Column(Boolean, nullable=False, default=False)
    reason = Column(String(64), nullable=False)
    user_agent = Column(String(255), nullable=True)
