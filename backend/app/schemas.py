from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ReadBase(BaseModel):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OrganizationCreate(BaseModel):
    name: str
    legal_name: Optional[str] = None
    tax_id: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    brand_color: str = "#2563eb"
    feature_flags: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class OrganizationRead(OrganizationCreate, ReadBase):
    pass


class ClinicBranchCreate(BaseModel):
    organization_id: int = 1
    name: str
    code: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    timezone: str = "America/Lima"
    is_active: bool = True


class ClinicBranchRead(ClinicBranchCreate, ReadBase):
    pass


class UserCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = None
    email: str
    password: str = Field(min_length=8)
    full_name: str
    role_title: Optional[str] = None
    license_number: Optional[str] = None
    specialty: Optional[str] = None
    phone: Optional[str] = None
    two_factor_enabled: bool = False
    is_active: bool = True


class UserUpdate(BaseModel):
    branch_id: Optional[int] = None
    email: Optional[str] = None
    full_name: Optional[str] = None
    role_title: Optional[str] = None
    license_number: Optional[str] = None
    specialty: Optional[str] = None
    phone: Optional[str] = None
    two_factor_enabled: Optional[bool] = None
    is_active: Optional[bool] = None


class PasswordChangeRequest(BaseModel):
    new_password: str = Field(min_length=8)


class UserRead(ReadBase):
    organization_id: int
    branch_id: Optional[int] = None
    email: str
    full_name: str
    role_title: Optional[str] = None
    license_number: Optional[str] = None
    specialty: Optional[str] = None
    phone: Optional[str] = None
    two_factor_enabled: bool = False
    is_active: bool = True
    roles: list[dict[str, Any]] = Field(default_factory=list)
    effective_permissions: list[str] = Field(default_factory=list)


class RoleCreate(BaseModel):
    organization_id: Optional[int] = 1
    name: str
    description: Optional[str] = None
    scope: str = "organization"
    is_system: bool = False


class RoleRead(RoleCreate, ReadBase):
    permissions: list[dict[str, Any]] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    scope: Optional[str] = None
    is_system: Optional[bool] = None


class PermissionRead(ReadBase):
    code: str
    description: Optional[str] = None
    module: str


class RolePermissionUpdate(BaseModel):
    permission_ids: list[int] = Field(default_factory=list)


class UserRoleAssignment(BaseModel):
    role_ids: list[int] = Field(default_factory=list)
    branch_id: Optional[int] = None


class UserEffectivePermissions(BaseModel):
    user_id: int
    roles: list[dict[str, Any]] = Field(default_factory=list)
    permissions: list[PermissionRead] = Field(default_factory=list)
    permission_codes: list[str] = Field(default_factory=list)


class PatientCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = 1
    medical_record_number: Optional[str] = None
    first_name: str
    last_name: str
    document_type: str = "DNI"
    document_id: str
    birth_date: Optional[date] = None
    sex: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    photo_url: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    acquisition_source: Optional[str] = None
    preferred_language: str = "es"
    is_active: bool = True


class PatientUpdate(BaseModel):
    branch_id: Optional[int] = None
    medical_record_number: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    document_type: Optional[str] = None
    document_id: Optional[str] = None
    birth_date: Optional[date] = None
    sex: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    photo_url: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    acquisition_source: Optional[str] = None
    preferred_language: Optional[str] = None
    is_active: Optional[bool] = None


class PatientRead(PatientCreate, ReadBase):
    medical_record_number: str


class PatientContactCreate(BaseModel):
    patient_id: int
    name: str
    relationship: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    is_emergency: bool = False


class PatientContactRead(PatientContactCreate, ReadBase):
    pass


class AppointmentCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    provider_id: Optional[int] = None
    room_id: Optional[int] = None
    start_time: datetime
    end_time: datetime
    duration_minutes: int = 30
    status: str = "programada"
    appointment_type: str = "presencial"
    reason: Optional[str] = None
    recurrence_rule: Optional[str] = None
    telemedicine_url: Optional[str] = None
    billing_status: str = "pendiente"
    google_calendar_event_id: Optional[str] = None
    google_calendar_id: Optional[str] = None
    sync_status: str = "pending"
    google_meet_link: Optional[str] = None
    sync_error_message: Optional[str] = None
    sync_direction: str = "internal_to_google"


class AppointmentRead(AppointmentCreate, ReadBase):
    check_in_at: Optional[datetime] = None
    check_out_at: Optional[datetime] = None
    last_synced_at: Optional[datetime] = None


class ConsultationCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    appointment_id: Optional[int] = None
    provider_id: int
    status: str = "en_atencion"
    chief_complaint: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None


class ConsultationRead(ConsultationCreate, ReadBase):
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None


class ClinicalNoteCreate(BaseModel):
    patient_id: int
    consultation_id: Optional[int] = None
    appointment_id: Optional[int] = None
    provider_id: int
    note_type: str = "evolucion"
    content: str
    rich_text: dict[str, Any] = Field(default_factory=dict)
    template_id: Optional[str] = None


class ClinicalNoteRead(ClinicalNoteCreate, ReadBase):
    signed_at: Optional[datetime] = None


class VitalSignsCreate(BaseModel):
    patient_id: int
    consultation_id: Optional[int] = None
    recorded_by_id: Optional[int] = None
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    bmi: Optional[float] = None
    temperature_c: Optional[float] = None
    respiratory_rate: Optional[int] = None
    blood_pressure_systolic: Optional[int] = None
    blood_pressure_diastolic: Optional[int] = None
    heart_rate: Optional[int] = None
    oxygen_saturation: Optional[float] = None
    head_circumference_cm: Optional[float] = None
    muscle_mass_kg: Optional[float] = None
    body_fat_percentage: Optional[float] = None


class VitalSignsRead(VitalSignsCreate, ReadBase):
    recorded_at: Optional[datetime] = None


class MedicalHistoryCreate(BaseModel):
    patient_id: int
    category: str
    description: str
    onset_date: Optional[date] = None
    status: str = "activo"


class MedicalHistoryRead(MedicalHistoryCreate, ReadBase):
    pass


class AllergyCreate(BaseModel):
    patient_id: int
    allergen: str
    reaction: Optional[str] = None
    severity: str = "no_especificada"
    status: str = "activa"


class AllergyRead(AllergyCreate, ReadBase):
    pass


class DiagnosisCreate(BaseModel):
    patient_id: int
    consultation_id: Optional[int] = None
    code: str
    coding_system: str = "CIE-10"
    description: str
    diagnosis_type: str = "presuntivo"
    status: str = "activo"


class DiagnosisRead(DiagnosisCreate, ReadBase):
    pass


class TerminologyConceptCreate(BaseModel):
    organization_id: Optional[int] = 1
    system: str = "CIE-10"
    code: str
    display: str
    category: Optional[str] = None
    synonyms: list[str] = Field(default_factory=list)
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    source: Optional[str] = None
    source_version: Optional[str] = None
    is_active: bool = True


class TerminologyConceptRead(TerminologyConceptCreate, ReadBase):
    pass


class TerminologyImportUrlRequest(BaseModel):
    url: Optional[str] = None
    system: str = "CIE-10"
    organization_id: Optional[int] = 1


class MedicationCreate(BaseModel):
    patient_id: int
    name: str
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    route: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    active: bool = True


class MedicationRead(MedicationCreate, ReadBase):
    pass


class MedicationCatalogItemCreate(BaseModel):
    organization_id: Optional[int] = 1
    rxnorm_cui: Optional[str] = None
    name: str
    ingredient: Optional[str] = None
    dose_form: Optional[str] = None
    route: Optional[str] = None
    strength: Optional[str] = None
    source: str = "local"
    warnings: list[str] = Field(default_factory=list)
    contraindications: list[str] = Field(default_factory=list)
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class MedicationCatalogItemRead(MedicationCatalogItemCreate, ReadBase):
    pass


class PrescriptionCreate(BaseModel):
    patient_id: int
    consultation_id: Optional[int] = None
    provider_id: int
    medications: list[dict[str, Any]] = Field(default_factory=list)
    instructions: Optional[str] = None
    status: str = "emitida"
    pdf_url: Optional[str] = None


class PrescriptionRead(PrescriptionCreate, ReadBase):
    issued_at: Optional[datetime] = None


class ClinicalDecisionRuleCreate(BaseModel):
    organization_id: int = 1
    code: str
    name: str
    rule_type: str = "medication_safety"
    severity: str = "media"
    trigger: dict[str, Any] = Field(default_factory=dict)
    action: str = "warn"
    message: str
    evidence_url: Optional[str] = None
    is_active: bool = True


class ClinicalDecisionRuleRead(ClinicalDecisionRuleCreate, ReadBase):
    pass


class ClinicalAlertCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = None
    patient_id: int
    consultation_id: Optional[int] = None
    rule_id: Optional[int] = None
    severity: str = "media"
    status: str = "activa"
    title: str
    message: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    acknowledged_by_id: Optional[int] = None
    acknowledged_at: Optional[datetime] = None


class ClinicalAlertRead(ClinicalAlertCreate, ReadBase):
    pass


class PrescriptionSafetyRequest(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = 1
    patient_id: int
    consultation_id: Optional[int] = None
    medication_name: str
    ingredient: Optional[str] = None
    requested_by_id: Optional[int] = None


class PrescriptionSafetyResponse(BaseModel):
    allowed: bool
    alerts: list[ClinicalAlertRead] = Field(default_factory=list)


class LabOrderCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    consultation_id: Optional[int] = None
    provider_id: Optional[int] = None
    order_code: Optional[str] = None
    priority: str = "rutina"
    status: str = "solicitada"
    tests: list[str] = Field(default_factory=list)
    result_summary: Optional[str] = None


class LabOrderRead(LabOrderCreate, ReadBase):
    pass


class ImagingOrderCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    consultation_id: Optional[int] = None
    provider_id: Optional[int] = None
    order_code: Optional[str] = None
    modality: Optional[str] = None
    status: str = "solicitada"
    study_description: Optional[str] = None
    result_summary: Optional[str] = None


class ImagingOrderRead(ImagingOrderCreate, ReadBase):
    pass


class ClinicalEncounterCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    appointment_id: Optional[int] = None
    provider_id: int
    status: str = "en_atencion"
    complaint: dict[str, Any] = Field(default_factory=dict)
    vitals: dict[str, Any] = Field(default_factory=dict)
    topography: dict[str, Any] = Field(default_factory=dict)
    physical_exam: dict[str, Any] = Field(default_factory=dict)
    diagnosis_plan: dict[str, Any] = Field(default_factory=dict)


class ClinicalEncounterResponse(BaseModel):
    consultation: ConsultationRead
    note: ClinicalNoteRead
    vital_signs: Optional[VitalSignsRead] = None
    diagnosis: Optional[DiagnosisRead] = None
    medication: Optional[MedicationRead] = None
    prescription: Optional[PrescriptionRead] = None
    lab_order: Optional[LabOrderRead] = None
    imaging_order: Optional[ImagingOrderRead] = None


class ImagingStudyCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    imaging_order_id: Optional[int] = None
    consultation_id: Optional[int] = None
    provider_id: Optional[int] = None
    orthanc_study_id: Optional[str] = None
    study_instance_uid: str
    series_instance_uid: Optional[str] = None
    sop_instance_uid: Optional[str] = None
    accession_number: Optional[str] = None
    modality: Optional[str] = None
    body_site: Optional[str] = None
    study_description: Optional[str] = None
    study_date: Optional[datetime] = None
    status: str = "disponible"
    viewer_url: Optional[str] = None
    dicom_metadata: dict[str, Any] = Field(default_factory=dict)
    deidentified_metadata: dict[str, Any] = Field(default_factory=dict)


class ImagingStudyRead(ImagingStudyCreate, ReadBase):
    pass


class AiImagingAnalyzeRequest(BaseModel):
    requested_by_id: Optional[int] = None
    prompt: Optional[str] = None
    model_name: str = "MedGemma"
    model_version: str = "configured-endpoint"


class AiImagingAnalysisCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    imaging_study_id: int
    patient_id: int
    requested_by_id: Optional[int] = None
    reviewed_by_id: Optional[int] = None
    prompt: str
    model_name: str = "MedGemma"
    model_version: str = "configured-endpoint"
    result_type: str = "preinforme_ia_no_validado"
    result_text: str
    status: str = "borrador"
    physician_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class AiImagingAnalysisRead(AiImagingAnalysisCreate, ReadBase):
    pass


class AiImagingReviewRequest(BaseModel):
    # Auditoria 2026-05-26: reviewed_by_id ahora opcional (se completa con current_user.id)
    reviewed_by_id: Optional[int] = None
    status: str = Field(pattern="^(aceptado|corregido|descartado|firmado)$")
    physician_notes: Optional[str] = None
    final_findings: Optional[str] = None
    final_conclusion: Optional[str] = None


class DiagnosticReportCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    imaging_study_id: Optional[int] = None
    consultation_id: Optional[int] = None
    provider_id: int
    ai_analysis_id: Optional[int] = None
    report_type: str = "imagen"
    status: str = "borrador"
    findings: Optional[str] = None
    conclusion: Optional[str] = None
    recommendations: Optional[str] = None
    fhir_payload: dict[str, Any] = Field(default_factory=dict)
    pdf_url: Optional[str] = None
    signed_at: Optional[datetime] = None


class DiagnosticReportRead(DiagnosticReportCreate, ReadBase):
    pass


class ClinicalTemplateCreate(BaseModel):
    organization_id: int = 1
    code: str
    name: str
    specialty: str
    description: Optional[str] = None
    renderer: str = "openmrs-form-engine-compatible"
    schema_json: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class ClinicalTemplateRead(ClinicalTemplateCreate, ReadBase):
    pass


class FileAttachmentCreate(BaseModel):
    patient_id: int
    consultation_id: Optional[int] = None
    uploaded_by_id: Optional[int] = None
    filename: str
    content_type: Optional[str] = None
    storage_path: str
    category: Optional[str] = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class FileAttachmentRead(FileAttachmentCreate, ReadBase):
    pass


class FileUploadResponse(BaseModel):
    attachment: FileAttachmentRead


class PatientPhotoUploadResponse(BaseModel):
    patient: PatientRead
    photo_url: str


class ImagingStudyUploadResponse(BaseModel):
    attachment: FileAttachmentRead
    imaging_study: ImagingStudyRead


class ProductServiceCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = 1
    sku: str
    name: str
    category: str = "servicio"
    description: Optional[str] = None
    price: Decimal = Decimal("0.00")
    cost: Optional[Decimal] = None
    requires_inventory: bool = False
    is_active: bool = True


class ProductServiceRead(ProductServiceCreate, ReadBase):
    pass


class InventoryItemCreate(BaseModel):
    product_service_id: int
    branch_id: int = 1
    stock_quantity: float = 0
    min_stock: float = 0
    batch_number: Optional[str] = None
    expiration_date: Optional[date] = None
    location: Optional[str] = None


class InventoryItemRead(InventoryItemCreate, ReadBase):
    pass


class InvoiceCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    appointment_id: Optional[int] = None
    number: str
    due_date: Optional[date] = None
    status: str = "pendiente"
    subtotal: Decimal = Decimal("0.00")
    tax: Decimal = Decimal("0.00")
    total: Decimal = Decimal("0.00")
    balance: Decimal = Decimal("0.00")
    currency: str = "PEN"
    line_items: list[dict[str, Any]] = Field(default_factory=list)


class InvoiceRead(InvoiceCreate, ReadBase):
    issue_date: Optional[date] = None


class PaymentCreate(BaseModel):
    invoice_id: Optional[int] = None
    patient_id: int
    appointment_id: Optional[int] = None
    amount: Decimal
    method: str
    reference: Optional[str] = None
    status: str = "confirmado"


class PaymentRead(PaymentCreate, ReadBase):
    paid_at: Optional[datetime] = None


class CashSessionCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    opened_by_id: int
    closed_by_id: Optional[int] = None
    status: str = "abierta"
    opening_amount: Decimal = Decimal("0.00")
    expected_amount: Decimal = Decimal("0.00")
    closing_amount: Optional[Decimal] = None
    variance: Optional[Decimal] = None
    notes: Optional[str] = None


class CashSessionRead(CashSessionCreate, ReadBase):
    opened_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class PrintJobCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: Optional[int] = None
    invoice_id: Optional[int] = None
    payment_id: Optional[int] = None
    cash_session_id: Optional[int] = None
    requested_by_id: Optional[int] = None
    job_type: str = "ticket"
    printer_name: Optional[str] = None
    status: str = "pendiente"
    payload: dict[str, Any] = Field(default_factory=dict)
    escpos_commands: list[dict[str, Any]] = Field(default_factory=list)
    qr_payload: Optional[str] = None
    error_message: Optional[str] = None


class PrintTicketRequest(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: Optional[int] = None
    invoice_id: Optional[int] = None
    payment_id: Optional[int] = None
    cash_session_id: Optional[int] = None
    requested_by_id: Optional[int] = None
    printer_name: Optional[str] = None
    patient_name: str = "Paciente"
    service_name: str = "Consulta médica"
    provider_name: str = "Profesional de salud"
    amount: Decimal = Decimal("0.00")
    payment_method: str = "efectivo"
    ticket_number: str = "TICKET-DEMO"
    qr_payload: Optional[str] = None


class PrintJobRead(PrintJobCreate, ReadBase):
    printed_at: Optional[datetime] = None


class CRMLeadCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = 1
    patient_id: Optional[int] = None
    full_name: str
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    acquisition_channel: str = "otro"
    status: str = "nuevo"
    owner_id: Optional[int] = None
    next_follow_up: Optional[datetime] = None
    notes: Optional[str] = None


class CRMLeadRead(CRMLeadCreate, ReadBase):
    pass


class MarketingCampaignCreate(BaseModel):
    organization_id: int = 1
    name: str
    channel: str = "whatsapp"
    segment: dict[str, Any] = Field(default_factory=dict)
    status: str = "borrador"
    scheduled_at: Optional[datetime] = None
    metrics: dict[str, Any] = Field(default_factory=dict)


class MarketingCampaignRead(MarketingCampaignCreate, ReadBase):
    pass


class MessageLogCreate(BaseModel):
    organization_id: int = 1
    patient_id: Optional[int] = None
    lead_id: Optional[int] = None
    campaign_id: Optional[int] = None
    channel: str
    recipient: str
    subject: Optional[str] = None
    body: str
    status: str = "pendiente"
    sent_at: Optional[datetime] = None
    provider_response: dict[str, Any] = Field(default_factory=dict)


class MessageLogRead(MessageLogCreate, ReadBase):
    pass


class TelemedicineSessionCreate(BaseModel):
    appointment_id: int
    patient_id: int
    provider_id: int
    unique_link: str
    external_provider: Optional[str] = None
    consent_signed: bool = False
    status: str = "programada"
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    chat_transcript: list[dict[str, Any]] = Field(default_factory=list)
    attachment_ids: list[int] = Field(default_factory=list)
    clinical_note_id: Optional[int] = None


class TelemedicineSessionRead(TelemedicineSessionCreate, ReadBase):
    pass


class SupportTicketCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = 1
    patient_id: Optional[int] = None
    user_id: Optional[int] = None
    module: Optional[str] = None
    category: str
    priority: str = "media"
    status: str = "abierto"
    subject: str
    description: Optional[str] = None
    assigned_to_id: Optional[int] = None
    comments: list[dict[str, Any]] = Field(default_factory=list)


class SupportTicketRead(SupportTicketCreate, ReadBase):
    pass


class RoomCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    floor: Optional[str] = None
    service: Optional[str] = None
    name: str
    room_type: str = "consulta"
    status: str = "activa"


class RoomRead(RoomCreate, ReadBase):
    pass


class BedCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    room_id: int
    code: str
    status: str = "libre"
    current_patient_id: Optional[int] = None


class BedRead(BedCreate, ReadBase):
    pass


class HospitalAdmissionCreate(BaseModel):
    organization_id: int = 1
    branch_id: int = 1
    patient_id: int
    bed_id: int
    attending_physician_id: int
    service: str
    status: str = "admitido"
    reason: Optional[str] = None
    discharge_summary_id: Optional[int] = None


class HospitalAdmissionRead(HospitalAdmissionCreate, ReadBase):
    admitted_at: Optional[datetime] = None
    discharged_at: Optional[datetime] = None


class NursingNoteCreate(BaseModel):
    admission_id: int
    patient_id: int
    nurse_id: int
    note: str
    vital_signs: dict[str, Any] = Field(default_factory=dict)
    fluid_balance: dict[str, Any] = Field(default_factory=dict)


class NursingNoteRead(NursingNoteCreate, ReadBase):
    recorded_at: Optional[datetime] = None


class MedicalOrderCreate(BaseModel):
    admission_id: Optional[int] = None
    patient_id: int
    provider_id: int
    order_type: str
    instructions: str
    status: str = "activa"
    scheduled_for: Optional[datetime] = None


class MedicalOrderRead(MedicalOrderCreate, ReadBase):
    pass


class DischargeSummaryCreate(BaseModel):
    admission_id: int
    patient_id: int
    provider_id: int
    summary: str
    recommendations: Optional[str] = None
    follow_up_date: Optional[date] = None
    pdf_url: Optional[str] = None


class DischargeSummaryRead(DischargeSummaryCreate, ReadBase):
    pass


class IntegrationSettingCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = None
    provider: str
    integration_type: str
    config: dict[str, Any] = Field(default_factory=dict)
    status: str = "pendiente"
    last_sync_at: Optional[datetime] = None


class IntegrationSettingRead(IntegrationSettingCreate, ReadBase):
    pass


class ClinicConfigurationCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = None
    section: str
    config: dict[str, Any] = Field(default_factory=dict)
    status: str = "activo"


class ClinicConfigurationRead(ClinicConfigurationCreate, ReadBase):
    pass


class AdvancedSettingsPayload(BaseModel):
    general: dict[str, Any] = Field(default_factory=dict)
    branches: list[dict[str, Any]] = Field(default_factory=list)
    staff: dict[str, Any] = Field(default_factory=dict)
    clinical: dict[str, Any] = Field(default_factory=dict)
    agenda: dict[str, Any] = Field(default_factory=dict)
    billing: dict[str, Any] = Field(default_factory=dict)
    integrations: dict[str, Any] = Field(default_factory=dict)
    modules: dict[str, Any] = Field(default_factory=dict)


class GoogleOAuthStartRequest(BaseModel):
    organization_id: int = 1
    api_base_url: Optional[str] = None
    redirect_uri: Optional[str] = None


class GoogleOAuthStartResponse(BaseModel):
    status: str
    mode: str = "configuration_required"
    authorization_url: Optional[str] = None
    redirect_uri: Optional[str] = None
    scopes: list[str] = Field(default_factory=list)
    detail: str


class GoogleCalendarTestSyncRequest(BaseModel):
    organization_id: int = 1
    appointment_id: Optional[int] = None
    google_calendar_id: str = "primary"
    create_meet: bool = True


class GoogleCalendarTestSyncResponse(BaseModel):
    status: str
    mode: str = "configuration_required"
    appointment_id: Optional[int] = None
    google_calendar_event_id: Optional[str] = None
    google_meet_link: Optional[str] = None
    detail: str


class AiRuntimeSettingCreate(BaseModel):
    organization_id: int = 1
    name: str
    runtime_type: str
    model_family: str = "MedGemma"
    endpoint_url: Optional[str] = None
    hardware_profile: Optional[str] = None
    privacy_mode: str = "deidentified_only"
    status: str = "preparado"
    notes: Optional[str] = None
    config: dict[str, Any] = Field(default_factory=dict)


class AiRuntimeSettingRead(AiRuntimeSettingCreate, ReadBase):
    pass


class DataExportJobCreate(BaseModel):
    organization_id: int = 1
    branch_id: Optional[int] = None
    requested_by_id: Optional[int] = None
    export_type: str = "clinical_research"
    anonymized: bool = True
    status: str = "pendiente"
    filters: dict[str, Any] = Field(default_factory=dict)
    output_format: str = "csv"
    file_url: Optional[str] = None
    record_count: int = 0
    notes: Optional[str] = None


class DataExportJobRead(DataExportJobCreate, ReadBase):
    pass


class GoogleCalendarSyncRequest(BaseModel):
    google_calendar_id: str = "primary"
    sync_direction: str = "internal_to_google"
    create_meet: bool = True
    requested_by_id: Optional[int] = None


class IntegrationReadiness(BaseModel):
    module: str
    status: str
    detail: str


class AuditLogRead(BaseModel):
    id: int
    organization_id: int
    branch_id: Optional[int] = None
    user_id: Optional[int] = None
    patient_id: Optional[int] = None
    action: str
    entity_name: str
    entity_id: str
    before_data: dict[str, Any] = Field(default_factory=dict)
    after_data: dict[str, Any] = Field(default_factory=dict)
    ip_address: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PatientSummary(BaseModel):
    patient: PatientRead
    contacts: list[PatientContactRead] = Field(default_factory=list)
    vital_signs: list[VitalSignsRead] = Field(default_factory=list)
    histories: list[MedicalHistoryRead] = Field(default_factory=list)
    allergies: list[AllergyRead] = Field(default_factory=list)
    diagnoses: list[DiagnosisRead] = Field(default_factory=list)
    medications: list[MedicationRead] = Field(default_factory=list)
    notes: list[ClinicalNoteRead] = Field(default_factory=list)
    files: list[FileAttachmentRead] = Field(default_factory=list)
    appointments: list[AppointmentRead] = Field(default_factory=list)


class DashboardOverview(BaseModel):
    patients: int
    appointments_today: int
    consultations_month: int
    revenue_month: Decimal
    open_leads: int
    bed_occupancy_rate: float
    appointment_statuses: dict[str, int]
    frequent_diagnoses: list[dict[str, Any]]
    revenue_by_branch: list[dict[str, Any]]


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


# ---------------------------------------------------------------------------
# Nuevos schemas tipados (auditoria 2026-05-26)
# ---------------------------------------------------------------------------


class ReportExportRequest(BaseModel):
    """Solicitud tipada para exportar reportes CSV (sustituye payload: dict)."""

    report_type: str = Field(default="overview", description="overview | patients | appointments | diagnoses")
    organization_id: Optional[int] = None
    limit: int = Field(default=500, ge=1, le=5000)


class AppointmentUpdate(BaseModel):
    """Actualizacion parcial tipada de cita (sustituye payload: dict)."""

    branch_id: Optional[int] = None
    provider_id: Optional[int] = None
    room_id: Optional[int] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_minutes: Optional[int] = Field(default=None, ge=5, le=480)
    status: Optional[str] = None
    appointment_type: Optional[str] = None
    reason: Optional[str] = None
    recurrence_rule: Optional[str] = None
    telemedicine_url: Optional[str] = None
    billing_status: Optional[str] = None
    check_in_at: Optional[datetime] = None
    check_out_at: Optional[datetime] = None


class SystemDiagnosticsRequest(BaseModel):
    organization_id: Optional[int] = None
