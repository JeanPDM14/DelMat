import i18n from './i18n';
const t = i18n.t.bind(i18n);
import type { ButtonHTMLAttributes, ChangeEvent, FormEvent, InputHTMLAttributes, ReactNode, TextareaHTMLAttributes } from "react";
import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bed,
  Bell,
  Building2,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  CreditCard,
  DollarSign,
  Download,
  FileText,
  FolderOpen,
  HeartPulse,
  Home,
  Lock,
  LogOut,
  Mail,
  Menu,
  MessageCircle,
  MoreHorizontal,
  Package,
  PanelRightOpen,
  Paperclip,
  Pencil,
  Pill,
  Plus,
  Printer,
  Save,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Stethoscope,
  Ticket,
  Trash2,
  Upload,
  UserCog,
  Users,
  Video,
  X,
} from "lucide-react";
import {
  DEFAULT_API_BASE_URL,
  LOCAL_API_BASE_URL,
  apiAssetUrl,
  apiFetch,
  checkApiHealth,
  clearStoredApiBaseUrl,
  requireOk,
  resolveApiBaseUrl,
  setStoredApiBaseUrl,
  validateAndStoreApiBaseUrl,
} from "./apiClient";

type ViewKey =
  | "dashboard"
  | "patients"
  | "patientProfile"
  | "clinicalRecord"
  | "schedule"
  | "consultations"
  | "imagingAi"
  | "telemedicine"
  | "billing"
  | "products"
  | "cash"
  | "crm"
  | "marketing"
  | "hospitalization"
  | "beds"
  | "reports"
  | "analytics"
  | "clinicalTemplates"
  | "terminology"
  | "aiRuntime"
  | "settings"
  | "users"
  | "support";

type PanelKey = "patient" | "patientEdit" | "appointment" | "product" | "note" | null;

const LOGO_HORIZONTAL = "/assets/logo-delmat-horizontal.png";
const LOGO_SYMBOL = "/assets/logo-delmat-symbol.png";
const DEFAULT_CIE10_IMPORT_URL = "https://raw.githubusercontent.com/verasativa/CIE-10/master/cie-10.csv";

type Patient = {
  id: number;
  record: string;
  name: string;
  firstName?: string;
  lastName?: string;
  documentType?: string;
  documentId?: string;
  document: string;
  birthDate: string;
  birthDateIso?: string;
  sex: string;
  phone: string;
  email: string;
  address?: string;
  photoUrl?: string;
  emergencyContact?: string;
  emergencyPhone?: string;
  group?: string;
  source: string;
  lastVisit: string;
};

type Appointment = {
  id: number;
  patientId?: number;
  providerId?: number;
  startTime?: string;
  endTime?: string;
  durationMinutes?: number;
  time: string;
  patient: string;
  doctor: string;
  status: "programada" | "confirmada" | "llego" | "en atencion" | "atendida" | "no asistio" | "cancelada";
  type: "presencial" | "teleconsulta";
  room: string;
};

type Product = {
  id?: number;
  sku: string;
  name: string;
  category: string;
  branch: string;
  stock: string;
  price: string;
  status: "Activo" | "Inactivo";
};

type ClinicalNote = {
  id: number;
  patientId: number;
  providerId?: number;
  appointmentId?: number;
  noteType: string;
  content: string;
  createdAt?: string;
};

type AppNotice = {
  tone: "ok" | "warn" | "error";
  message: string;
};

type PanelSubmitPayload = Record<string, any>;

type Provider = {
  id: string;
  name: string;
  specialty: string;
};

type CurrentUser = {
  id: number;
  email: string;
  fullName: string;
  roleTitle?: string | null;
  specialty?: string | null;
  effectivePermissions?: string[];
};

type SystemDiagnosticIssue = {
  severity: "info" | "warn" | "error" | string;
  code: string;
  message: string;
  action?: string;
};

type SystemDiagnostics = {
  checked_at?: string;
  api?: { status?: string };
  database?: Record<string, unknown>;
  terminology?: { status?: string; cie10_count?: number };
  google_calendar?: Record<string, unknown>;
  ai_gateway?: Record<string, unknown>;
  orthanc?: Record<string, unknown>;
  issues?: SystemDiagnosticIssue[];
};

type AdminPermission = {
  id: number;
  code: string;
  module: string;
  description?: string | null;
};

type AdminRole = {
  id: number;
  organization_id?: number | null;
  name: string;
  description?: string | null;
  scope: string;
  is_system: boolean;
  permissions: AdminPermission[];
};

type AdminUser = {
  id: number;
  organization_id: number;
  branch_id?: number | null;
  email: string;
  full_name: string;
  role_title?: string | null;
  license_number?: string | null;
  specialty?: string | null;
  phone?: string | null;
  two_factor_enabled: boolean;
  is_active: boolean;
  deleted_at?: string | null;
  roles: Array<{ id: number; name: string; branch_id?: number | null; scope?: string; is_system?: boolean }>;
  effective_permissions: string[];
};

type UserEditorState = {
  id?: number;
  email: string;
  password: string;
  full_name: string;
  role_title: string;
  specialty: string;
  license_number: string;
  phone: string;
  branch_id: string;
  two_factor_enabled: boolean;
  is_active: boolean;
  role_ids: number[];
};

type BedRow = {
  code: string;
  room: string;
  floor: string;
  service: string;
  status: "libre" | "ocupada" | "limpieza" | "mantenimiento" | "reservada";
  patient?: string;
};

type ImagingStudyRow = {
  id: number;
  order: string;
  patient: string;
  modality: string;
  description: string;
  studyUid: string;
  orthancId: string;
  status: string;
  aiStatus: string;
};

type ClinicalTemplateRow = {
  code: string;
  specialty: string;
  sections: string[];
  renderer: string;
  active: boolean;
};

type TerminologyRow = {
  system: string;
  code: string;
  display: string;
  source: string;
  status: string;
  synonyms?: string[];
};

type AiRuntimeRow = {
  name: string;
  runtime: string;
  endpoint: string;
  hardware: string;
  status: string;
};

type RawRecord = Record<string, any>;

type PatientSummaryData = {
  patient?: RawRecord;
  contacts: RawRecord[];
  vital_signs: RawRecord[];
  histories: RawRecord[];
  allergies: RawRecord[];
  diagnoses: RawRecord[];
  medications: RawRecord[];
  notes: RawRecord[];
  files: RawRecord[];
  appointments: RawRecord[];
};

type DashboardOverview = {
  patients: number;
  appointments_today: number;
  consultations_month: number;
  revenue_month: number | string;
  open_leads: number;
  bed_occupancy_rate: number;
  appointment_statuses: Record<string, number>;
  frequent_diagnoses: Array<{ code: string; description?: string; count: number }>;
  revenue_by_branch: Array<{ branch: string; amount: number | string }>;
};

function dateLabel(value?: string | null) {
  if (!value) return "Sin fecha";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString("es-PE");
}

function formatCurrency(value?: number | string | null) {
  const parsed = Number(value ?? 0);
  return `S/ ${Number.isFinite(parsed) ? parsed.toFixed(2) : "0.00"}`;
}

function formatCount(value?: number | string | null) {
  const parsed = Number(value ?? 0);
  return Number.isFinite(parsed) ? parsed.toLocaleString("es-PE") : "0";
}

function timeLabel(value?: string | null) {
  if (!value) return "--:--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value).slice(11, 16) || "--:--";
  return date.toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit", hour12: false });
}

function toInputDate(value = new Date()) {
  const date = typeof value === "string" ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return new Date().toISOString().slice(0, 10);
  return date.toISOString().slice(0, 10);
}

function addMinutesToLocalDateTime(date: string, time: string, minutes: number) {
  const start = new Date(`${date}T${time || "08:00"}:00`);
  start.setMinutes(start.getMinutes() + minutes);
  return `${start.getFullYear()}-${String(start.getMonth() + 1).padStart(2, "0")}-${String(start.getDate()).padStart(2, "0")}T${String(start.getHours()).padStart(2, "0")}:${String(start.getMinutes()).padStart(2, "0")}:00`;
}

function normalizeAppointmentStatus(value?: string): Appointment["status"] {
  const normalized = (value || "programada").replace("_", " ") as Appointment["status"];
  return ["programada", "confirmada", "llego", "en atencion", "atendida", "no asistio", "cancelada"].includes(normalized) ? normalized : "programada";
}

function mapApiPatient(raw: Record<string, any>): Patient {
  const firstName = raw.first_name ?? "";
  const lastName = raw.last_name ?? "";
  return {
    id: Number(raw.id),
    record: raw.medical_record_number ?? `HC-${String(raw.id ?? 0).padStart(6, "0")}`,
    name: `${firstName} ${lastName}`.trim() || raw.full_name || "Paciente sin nombre",
    firstName,
    lastName,
    documentType: raw.document_type ?? "DNI",
    documentId: raw.document_id ?? "",
    document: [raw.document_type, raw.document_id].filter(Boolean).join(" ") || "Sin documento",
    birthDate: dateLabel(raw.birth_date),
    birthDateIso: raw.birth_date ?? "",
    sex: raw.sex ?? "No especificado",
    phone: raw.phone ?? "",
    email: raw.email ?? "",
    address: raw.address ?? "",
    photoUrl: raw.photo_url ?? "",
    emergencyContact: raw.emergency_contact_name ?? "",
    emergencyPhone: raw.emergency_contact_phone ?? "",
    group: raw.preferred_language ?? "",
    source: raw.acquisition_source ?? "Sin canal",
    lastVisit: dateLabel(raw.updated_at ?? raw.created_at),
  };
}

function mapApiAppointment(raw: Record<string, any>, patientLookup: Map<number, Patient>, providerLookup = new Map<string, Provider>()): Appointment {
  const patient = patientLookup.get(Number(raw.patient_id));
  const provider = raw.provider_id ? providerLookup.get(String(raw.provider_id)) : undefined;
  const isTelemedicine = String(raw.appointment_type ?? "").toLowerCase().includes("tele");
  return {
    id: Number(raw.id),
    patientId: Number(raw.patient_id),
    providerId: raw.provider_id ? Number(raw.provider_id) : undefined,
    startTime: raw.start_time,
    endTime: raw.end_time,
    durationMinutes: Number(raw.duration_minutes ?? 30),
    time: timeLabel(raw.start_time),
    patient: patient?.name ?? `Paciente #${raw.patient_id}`,
    doctor: provider?.name ?? (raw.provider_id ? `Profesional #${raw.provider_id}` : "Profesional por asignar"),
    status: normalizeAppointmentStatus(raw.status),
    type: isTelemedicine ? "teleconsulta" : "presencial",
    room: raw.room_id ? `Consultorio ${raw.room_id}` : (isTelemedicine ? "Sala virtual" : "Por asignar"),
  };
}

function mapApiProduct(raw: Record<string, any>): Product {
  return {
    id: Number(raw.id),
    sku: raw.sku ?? "",
    name: raw.name ?? "Item sin nombre",
    category: raw.category ?? "servicio",
    branch: raw.branch_id ? `Sede #${raw.branch_id}` : "Sede Central",
    stock: raw.requires_inventory ? "Control inventario" : "No aplica",
    price: `S/ ${Number(raw.price ?? 0).toFixed(2)}`,
    status: raw.is_active === false ? "Inactivo" : "Activo",
  };
}

function mapApiClinicalNote(raw: Record<string, any>): ClinicalNote {
  return {
    id: Number(raw.id),
    patientId: Number(raw.patient_id),
    providerId: raw.provider_id ? Number(raw.provider_id) : undefined,
    appointmentId: raw.appointment_id ? Number(raw.appointment_id) : undefined,
    noteType: raw.note_type ?? "evolucion",
    content: raw.content ?? "",
    createdAt: raw.created_at,
  };
}

function mapApiBed(raw: RawRecord, patientLookup: Map<number, Patient>): BedRow {
  const patient = raw.current_patient_id ? patientLookup.get(Number(raw.current_patient_id)) : undefined;
  return {
    code: raw.code ?? `BED-${raw.id ?? ""}`,
    room: raw.room_id ? `Habitacion ${raw.room_id}` : "Habitacion sin asignar",
    floor: raw.floor ?? "Piso por configurar",
    service: raw.service ?? "Servicio general",
    status: (raw.status ?? "libre") as BedRow["status"],
    patient: patient?.name,
  };
}

function mapApiImagingStudy(raw: RawRecord, patientLookup: Map<number, Patient>): ImagingStudyRow {
  const patient = patientLookup.get(Number(raw.patient_id));
  return {
    id: Number(raw.id),
    order: raw.accession_number ?? `IMG-${String(raw.id ?? 0).padStart(4, "0")}`,
    patient: patient?.name ?? `Paciente #${raw.patient_id}`,
    modality: raw.modality ?? "OT",
    description: raw.study_description ?? raw.body_site ?? "Estudio sin descripcion",
    studyUid: raw.study_instance_uid ?? "",
    orthancId: raw.orthanc_study_id ?? "pendiente",
    status: raw.status ?? "pendiente",
    aiStatus: raw.ai_status ?? "sin_analisis",
  };
}

function mapApiClinicalTemplate(raw: RawRecord): ClinicalTemplateRow {
  const rawSections = Array.isArray(raw.schema_json?.sections) ? raw.schema_json.sections : [];
  const sections = rawSections.map((section: RawRecord | string) => typeof section === "string" ? section : section.label ?? section.name ?? section.key).filter(Boolean);
  return {
    code: raw.code ?? `template-${raw.id ?? ""}`,
    specialty: raw.specialty ?? raw.name ?? "Especialidad",
    sections: sections.length ? sections : ["Motivo", "Antecedentes", "Examen fisico", "Plan"],
    renderer: raw.renderer ?? "openmrs-form-engine-compatible",
    active: raw.is_active !== false,
  };
}

function mapApiAiRuntime(raw: RawRecord): AiRuntimeRow {
  return {
    name: raw.name ?? "Runtime IA",
    runtime: raw.runtime_type ?? raw.model_family ?? "MedGemma",
    endpoint: raw.endpoint_url ?? "configuration_required",
    hardware: raw.hardware_profile ?? "CPU/GPU por configurar",
    status: raw.status ?? "preparado",
  };
}

type SettingsTab = "clinic" | "staff" | "clinical" | "agenda" | "billing" | "integrations";
type ClinicSettingsSection = "home" | "clinic" | "branches" | "roles" | "users" | "schedule" | "onlineBooking" | "labels" | "templates";

type BranchSetting = {
  id?: number;
  name: string;
  code?: string;
  address: string;
  phone?: string;
  hours: string;
  timezone?: string;
  is_active?: boolean;
};

type RoleSetting = {
  id?: number;
  name: string;
  permissions: { read: boolean; edit: boolean; delete: boolean };
};

type AdvancedSettings = {
  general: {
    clinic_name: string;
    legal_name: string;
    tax_id: string;
    address: string;
    phone: string;
    email: string;
    website: string;
    brand_color: string;
    logo_url: string;
    api_base_url: string;
  };
  branches: BranchSetting[];
  staff: {
    roles: RoleSetting[];
    shifts: Array<{ specialist: string; morning: boolean; afternoon: boolean; night: boolean; vacation: string; consultation_minutes: number }>;
  };
  clinical: {
    active_specialties: string[];
    template_editors: { anamnesis: string; evolucion: string; receta: string };
    catalogs: { cie10: boolean; cups: boolean; vademecum: boolean };
    labels: Record<string, string[]>;
  };
  agenda: {
    appointment_types: Array<{ name: string; duration_minutes: number; price: number; enabled: boolean }>;
    reminders: { sms: boolean; email: boolean; whatsapp: boolean; minutes_before: number };
    google_calendar: { status: string; calendar_id: string; client_id: string; client_secret: string; has_client_secret?: boolean; redirect_uri?: string };
    online_booking: {
      enabled: boolean;
      in_person: boolean;
      online_consultation: boolean;
      callback: boolean;
      ask_question: boolean;
      document_request: boolean;
      confirmation_method: string;
      required_patient_data: Record<string, boolean>;
      general_link: string;
      patient_account_link: string;
    };
  };
  billing: {
    insurance_plans: Array<{ name: string; deductible: number; copay: number; enabled: boolean }>;
    private_rates: Array<{ service: string; price: number }>;
    taxes: Array<{ name: string; rate: number; enabled: boolean }>;
    invoice_series: Array<{ type: string; prefix: string }>;
  };
  integrations: {
    api_base_url: string;
    items: Array<{ provider: string; integration_type: string; enabled: boolean; base_url?: string; status: string }>;
  };
  modules: Record<string, boolean>;
};

const patients: Patient[] = [
  {
    id: 1,
    record: "HC-000001",
    name: "María Rodríguez",
    document: "DNI 45881234",
    birthDate: "12/05/1988",
    sex: "Femenino",
    phone: "+51 988 111 222",
    email: "maria.rodriguez@example.com",
    source: "WhatsApp",
    lastVisit: "Hoy",
  },
  {
    id: 2,
    record: "HC-000002",
    name: "Carlos Mendoza",
    document: "DNI 40112233",
    birthDate: "03/11/1979",
    sex: "Masculino",
    phone: "+51 966 333 444",
    email: "carlos.mendoza@example.com",
    source: "Referido",
    lastVisit: "Ayer",
  },
  {
    id: 3,
    record: "HC-000003",
    name: "Lucía Fernández",
    document: "DNI 71234567",
    birthDate: "20/02/1996",
    sex: "Femenino",
    phone: "+51 944 555 666",
    email: "lucia.fernandez@example.com",
    source: "Google",
    lastVisit: "15/05/2026",
  },
];

const providers = [
  { id: "1", name: "Dra. Valeria Rios", specialty: "Medicina interna" },
  { id: "2", name: "Dr. Diego Paredes", specialty: "Traumatologia" },
  { id: "3", name: "Dra. Paula Leon", specialty: "Pediatria" },
  { id: "4", name: "Lic. Mateo Vargas", specialty: "Enfermeria" },
];

function mapApiProviders(rows: RawRecord[]): Provider[] {
  const mapped = rows
    .filter((user) => user?.is_active !== false && !user?.deleted_at)
    .filter((user) => {
      const text = `${user.role_title ?? ""} ${user.specialty ?? ""} ${(user.roles ?? []).map((role: RawRecord) => role.name).join(" ")}`.toLowerCase();
      return /medic|doctor|dra|dr\.|enfer|especial|pediatr|cardio|trauma|gine|obst|derma|uro|fisio|psico|nutri/.test(text);
    })
    .map((user) => ({
      id: String(user.id),
      name: user.full_name ?? user.email ?? `Profesional #${user.id}`,
      specialty: user.specialty ?? user.role_title ?? "Profesional clinico",
    }));
  return mapped.length ? mapped : providers;
}

function mapCurrentUser(raw: RawRecord | null | undefined): CurrentUser | null {
  if (!raw?.id) return null;
  return {
    id: Number(raw.id),
    email: raw.email ?? "",
    fullName: raw.full_name ?? raw.email ?? `Usuario #${raw.id}`,
    roleTitle: raw.role_title ?? null,
    specialty: raw.specialty ?? null,
    effectivePermissions: Array.isArray(raw.effective_permissions) ? raw.effective_permissions : [],
  };
}

function getStoredCurrentUser(): CurrentUser | null {
  try {
    return mapCurrentUser(JSON.parse(localStorage.getItem("delmatCurrentUser") ?? "null"));
  } catch {
    return null;
  }
}

const appointments: Appointment[] = [
  { id: 1, time: "09:00", patient: "María Rodríguez", doctor: "Dra. Valeria Ríos", status: "confirmada", type: "presencial", room: "Consultorio 101" },
  { id: 2, time: "10:00", patient: "Carlos Mendoza", doctor: "Dra. Valeria Ríos", status: "en atencion", type: "presencial", room: "Consultorio 102" },
  { id: 3, time: "11:00", patient: "Lucía Fernández", doctor: "Dra. Valeria Ríos", status: "programada", type: "teleconsulta", room: "Sala virtual" },
  { id: 4, time: "12:00", patient: "Sofía Herrera", doctor: "Dr. Diego Paredes", status: "programada", type: "presencial", room: "Consultorio 103" },
];

const products: Product[] = [
  { sku: "CONS-MI-001", name: "Consulta medicina interna", category: "Servicio", branch: "Sede Central", stock: "No aplica", price: "S/ 150.00", status: "Activo" },
  { sku: "IMG-US-ABD", name: "Ecografía abdominal", category: "Procedimiento", branch: "Sede Central", stock: "No aplica", price: "S/ 220.00", status: "Activo" },
  { sku: "MED-PAR-500", name: "Paracetamol 500 mg", category: "Medicamento", branch: "Farmacia", stock: "250", price: "S/ 1.20", status: "Activo" },
  { sku: "LAB-HEM-001", name: "Hemograma completo", category: "Laboratorio", branch: "Laboratorio", stock: "No aplica", price: "S/ 45.00", status: "Activo" },
];

const beds: BedRow[] = [
  { code: "201-A", room: "Habitación 201", floor: "Piso 2", service: "Medicina interna", status: "ocupada", patient: "Carlos Mendoza" },
  { code: "201-B", room: "Habitación 201", floor: "Piso 2", service: "Medicina interna", status: "libre" },
  { code: "202-A", room: "Habitación 202", floor: "Piso 2", service: "Cirugía", status: "limpieza" },
  { code: "203-A", room: "Habitación 203", floor: "Piso 2", service: "Observación", status: "mantenimiento" },
  { code: "301-A", room: "Habitación 301", floor: "Piso 3", service: "Pediatría", status: "reservada" },
];

const imagingStudies: ImagingStudyRow[] = [
  {
    id: 1,
    order: "IMG-0001",
    patient: "María Rodríguez",
    modality: "US",
    description: "Ecografía abdominal completa",
    studyUid: "1.2.826.0.1.3680043.10.543.202605210001",
    orthancId: "orthanc-study-001",
    status: "disponible",
    aiStatus: "preinforme_ia_no_validado",
  },
  {
    id: 2,
    order: "IMG-0002",
    patient: "Carlos Mendoza",
    modality: "CR",
    description: "Radiografía de tórax PA",
    studyUid: "1.2.826.0.1.3680043.10.543.202605210002",
    orthancId: "orthanc-study-002",
    status: "pendiente",
    aiStatus: "sin_analisis",
  },
];

const clinicalTemplates: ClinicalTemplateRow[] = [
  { code: "medicina-general", specialty: "Medicina general", sections: ["Motivo", "Antecedentes", "Examen físico", "CIE-10", "Plan"], renderer: "OpenMRS Form Engine", active: true },
  { code: "urgencias", specialty: "Emergencia/urgencias", sections: ["Triaje", "ABCDE", "Glasgow", "Procedimiento", "Destino"], renderer: "OpenMRS Form Engine", active: true },
  { code: "pediatria", specialty: "Pediatría", sections: ["Peso/talla", "Vacunas", "Desarrollo", "Alimentación"], renderer: "OpenMRS Form Engine", active: true },
  { code: "ginecologia", specialty: "Ginecología", sections: ["FUR", "MAC", "Examen ginecológico", "Ecografía"], renderer: "OpenMRS Form Engine", active: true },
  { code: "hospitalizacion", specialty: "Hospitalización", sections: ["Ingreso", "Evolución diaria", "Balance", "Alta", "Epicrisis"], renderer: "OpenMRS Form Engine", active: true },
];

const terminologyRows: TerminologyRow[] = [
  { system: "CIE-10", code: "J00", display: "Rinofaringitis aguda [resfriado comun]", source: "clinia/icd10-starter", status: "activo", synonyms: ["resfriado", "catarro", "rinofaringitis"] },
  { system: "CIE-10", code: "J02", display: "Faringitis aguda", source: "clinia/icd10-starter", status: "activo", synonyms: ["faringitis", "dolor de garganta"] },
  { system: "CIE-10", code: "J02.9", display: "Faringitis aguda, no especificada", source: "clinia/icd10", status: "activo", synonyms: ["faringitis", "dolor de garganta"] },
  { system: "CIE-10", code: "J09", display: "Influenza debida a ciertos virus de la influenza identificados", source: "clinia/icd10-starter", status: "activo", synonyms: ["gripe", "influenza", "virus influenza identificado"] },
  { system: "CIE-10", code: "J10", display: "Influenza debida a otro virus de la influenza identificado", source: "clinia/icd10-starter", status: "activo", synonyms: ["gripe", "influenza"] },
  { system: "CIE-10", code: "J11", display: "Influenza debida a virus no identificado", source: "clinia/icd10-starter", status: "activo", synonyms: ["gripe", "influenza no identificada"] },
  { system: "CIE-10", code: "M60", display: "Miositis", source: "clinia/icd10-starter", status: "activo", synonyms: ["inflamacion muscular", "dolor muscular inflamatorio"] },
  { system: "CIE-10", code: "M62", display: "Otros trastornos de los musculos", source: "clinia/icd10-starter", status: "activo", synonyms: ["trastorno muscular", "miopatia"] },
  { system: "CIE-10", code: "M62.4", display: "Contractura muscular", source: "clinia/icd10-starter", status: "activo", synonyms: ["contractura", "contractura de musculo", "musculo contraido"] },
  { system: "CIE-10", code: "M62.5", display: "Atrofia y desgaste muscular no clasificados en otra parte", source: "clinia/icd10-starter", status: "activo", synonyms: ["atrofia muscular", "desgaste muscular"] },
  { system: "CIE-10", code: "M62.6", display: "Distension muscular", source: "clinia/icd10-starter", status: "activo", synonyms: ["distension muscular", "strain of muscle"] },
  { system: "CIE-10", code: "E11", display: "Diabetes mellitus tipo 2", source: "OpenEMR ICD-10", status: "activo", synonyms: ["diabetes", "dm2"] },
  { system: "SNOMED-CT", code: "91936005", display: "Alergia a penicilina", source: "Snowstorm", status: "activo" },
  { system: "RxNorm", code: "308182", display: "Amoxicilina 500 mg", source: "RxNav/OpenFDA", status: "activo" },
];

const aiRuntimeRows: AiRuntimeRow[] = [
  { name: "AI Gateway Docker", runtime: "FastAPI seguro", endpoint: "http://ai_gateway:8010/analyze", hardware: "CPU / GPU opcional", status: "preparado" },
  { name: "MedGemma local", runtime: "Python + PyTorch/Transformers", endpoint: "localhost GPU", hardware: "NVIDIA recomendada", status: "validacion" },
  { name: "Vertex AI Model Garden", runtime: "HTTPS escalable", endpoint: "MEDGEMMA_ENDPOINT", hardware: "Cloud administrado", status: "produccion futura" },
  { name: "Colab/Notebook", runtime: "experimentos y fine tuning", endpoint: "manual", hardware: "GPU notebook", status: "laboratorio" },
];

function normalizeCieCode(value: string) {
  return value.toUpperCase().replace(/[^A-Z0-9]/g, "");
}

function normalizeSearchText(value: string) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
}

function terminologySearchText(row: TerminologyRow) {
  return normalizeSearchText([row.display, ...(row.synonyms ?? [])].join(" "));
}

function mapTerminologyRow(raw: RawRecord): TerminologyRow | null {
  const code = String(raw.code ?? "").trim();
  const display = String(raw.display ?? raw.description ?? "").trim();
  if (!code || !display) return null;
  return {
    system: String(raw.system ?? "CIE-10"),
    code,
    display,
    source: String(raw.source ?? "PostgreSQL"),
    status: raw.is_active === false ? "inactivo" : String(raw.status ?? "activo"),
    synonyms: Array.isArray(raw.synonyms) ? raw.synonyms.map(String) : [],
  };
}

function localCie10Matches(query: string, mode: "code" | "diagnosis" | "all", limit = 12) {
  const codeQuery = normalizeCieCode(query);
  const textQuery = normalizeSearchText(query);
  if (!codeQuery && !textQuery) return [];
  return terminologyRows
    .filter((row) => {
      if (row.system !== "CIE-10") return false;
      const code = normalizeCieCode(row.code);
      const text = terminologySearchText(row);
      const codeMatch = codeQuery ? code === codeQuery || code.startsWith(codeQuery) || code.includes(codeQuery) : false;
      const textMatch = textQuery ? text.includes(textQuery) : false;
      return mode === "code" ? codeMatch : mode === "diagnosis" ? textMatch : codeMatch || textMatch;
    })
    .slice(0, limit);
}

function mergeTerminologyRows(primary: TerminologyRow[], secondary: TerminologyRow[], limit = 12) {
  const seen = new Set<string>();
  return [...primary, ...secondary]
    .filter((row) => {
      const key = `${row.system}:${normalizeCieCode(row.code)}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .slice(0, limit);
}

const defaultAdvancedSettings: AdvancedSettings = {
  general: {
    clinic_name: "Clinica DelMat",
    legal_name: "Clinica DelMat SAC",
    tax_id: "RUC-00000000001",
    address: "Av. Salud 123, Lima",
    phone: "+51 999 000 000",
    email: "admin@delmat.local",
    website: "https://delmat.local",
    brand_color: "#1C6F8A",
    logo_url: LOGO_HORIZONTAL,
    api_base_url: DEFAULT_API_BASE_URL,
  },
  branches: [
    { id: 1, name: "Sede Central", code: "CENTRAL", address: "Av. Salud 123, Lima", phone: "+51 1 555 0000", hours: "Lun-Vie 08:00-18:00", timezone: "America/Lima", is_active: true },
  ],
  staff: {
    roles: [
      { name: "Administrador", permissions: { read: true, edit: true, delete: true } },
      { name: "Medico", permissions: { read: true, edit: true, delete: false } },
      { name: "Enfermeria", permissions: { read: true, edit: true, delete: false } },
      { name: "Recepcion", permissions: { read: true, edit: false, delete: false } },
    ],
    shifts: [
      { specialist: "Dra. Valeria Rios", morning: true, afternoon: true, night: false, vacation: "Sin vacaciones", consultation_minutes: 30 },
      { specialist: "Lic. Mateo Vargas", morning: true, afternoon: false, night: true, vacation: "10/06/2026-15/06/2026", consultation_minutes: 20 },
    ],
  },
  clinical: {
    active_specialties: ["Medicina general", "Pediatria", "Cardiologia", "Ginecologia", "Odontologia", "Hospitalizacion"],
    template_editors: {
      anamnesis: "Motivo de consulta, enfermedad actual, antecedentes, revision por sistemas.",
      evolucion: "SOAP: subjetivo, objetivo, analisis, plan, diagnosticos CIE-10 y ordenes.",
      receta: "Medicamento, dosis, frecuencia, duracion, advertencias y firma.",
    },
    catalogs: { cie10: true, cups: true, vademecum: true },
    labels: {
      acquisition_channels: ["Facebook", "Google", "WhatsApp", "Referido", "Web", "Presencial"],
      patient: ["VIP", "Pediatria", "Crónico", "Control anual"],
      appointment: ["Primera vez", "Control", "Teleconsulta", "Urgente"],
      cancellation: ["No asistio", "Reprogramada", "Seguro pendiente"],
      packages: ["Chequeo preventivo", "Paquete cardiologico"],
      tasks: ["Administrativo", "Clinico", "Facturacion"],
      contracts: ["Convenio empresa", "Aseguradora"],
      cash_accounts: ["Caja principal", "BCP", "Yape"],
      payment_methods: ["Efectivo", "Tarjeta", "Transferencia"],
      articles: ["Insumos", "Medicamentos"],
      payments: ["Pagado", "Pendiente", "Deuda"],
    },
  },
  agenda: {
    appointment_types: [
      { name: "Presencial", duration_minutes: 30, price: 150, enabled: true },
      { name: "Telemedicina", duration_minutes: 30, price: 120, enabled: true },
      { name: "Domicilio", duration_minutes: 60, price: 250, enabled: false },
    ],
    reminders: { sms: false, email: true, whatsapp: true, minutes_before: 1440 },
    google_calendar: { status: "pendiente", calendar_id: "primary", client_id: "", client_secret: "", redirect_uri: `${DEFAULT_API_BASE_URL}/api/settings/google-calendar/oauth/callback` },
    online_booking: {
      enabled: true,
      in_person: true,
      online_consultation: false,
      callback: false,
      ask_question: false,
      document_request: false,
      confirmation_method: "email",
      required_patient_data: { name: true, phone: true, email: false },
      general_link: `${DEFAULT_API_BASE_URL}/patient/book`,
      patient_account_link: `${DEFAULT_API_BASE_URL}/patient/account`,
    },
  },
  billing: {
    insurance_plans: [
      { name: "Particular", deductible: 0, copay: 0, enabled: true },
      { name: "Convenio corporativo", deductible: 30, copay: 20, enabled: true },
    ],
    private_rates: [
      { service: "Consulta medicina interna", price: 150 },
      { service: "Teleconsulta", price: 120 },
      { service: "Ecografia abdominal", price: 220 },
    ],
    taxes: [{ name: "IGV", rate: 18, enabled: true }],
    invoice_series: [{ type: "Boleta", prefix: "B001" }, { type: "Factura", prefix: "F001" }],
  },
  integrations: {
    api_base_url: DEFAULT_API_BASE_URL,
    items: [
      { provider: "Google Calendar", integration_type: "calendar", enabled: false, base_url: "https://www.googleapis.com/calendar/v3", status: "pendiente" },
      { provider: "OpenEMR/OpenMRS", integration_type: "openmrs", enabled: false, base_url: "", status: "pendiente" },
      { provider: "Orthanc PACS/RIS", integration_type: "pacs_ris", enabled: true, base_url: "http://localhost:8042", status: "activo" },
      { provider: "FHIR R4", integration_type: "hl7_fhir", enabled: true, base_url: "", status: "activo" },
      { provider: "WhatsApp Business", integration_type: "whatsapp", enabled: false, base_url: "", status: "pendiente" },
      { provider: "SMTP", integration_type: "email", enabled: false, base_url: "", status: "pendiente" },
      { provider: "Ticketera ESC/POS", integration_type: "printer", enabled: true, base_url: "local", status: "activo" },
      { provider: "Pasarela de pago", integration_type: "payments", enabled: false, base_url: "", status: "pendiente" },
    ],
  },
  modules: {
    emr: true,
    appointments: true,
    billing: true,
    imaging_ai: true,
    telemedicine: true,
    crm: true,
    hospitalization: true,
    analytics: true,
  },
};

const statusStyles: Record<string, string> = {
  programada: "bg-slate-100 text-slate-700",
  confirmada: "bg-brand-50 text-brand-700",
  llego: "bg-cyan-50 text-cyan-700",
  "en atencion": "bg-amber-50 text-amber-700",
  atendida: "bg-emerald-50 text-emerald-700",
  "no asistio": "bg-rose-50 text-rose-700",
  cancelada: "bg-slate-200 text-slate-600",
  libre: "bg-emerald-50 text-emerald-700",
  ocupada: "bg-rose-50 text-rose-700",
  limpieza: "bg-amber-50 text-amber-700",
  mantenimiento: "bg-slate-100 text-slate-700",
  reservada: "bg-brand-50 text-brand-700",
  Activo: "bg-emerald-50 text-emerald-700",
  Inactivo: "bg-slate-100 text-slate-600",
  abierto: "bg-rose-50 text-rose-700",
  "en proceso": "bg-amber-50 text-amber-700",
  resuelto: "bg-emerald-50 text-emerald-700",
  disponible: "bg-emerald-50 text-emerald-700",
  pendiente: "bg-amber-50 text-amber-700",
  borrador: "bg-amber-50 text-amber-700",
  aceptado: "bg-emerald-50 text-emerald-700",
  corregido: "bg-brand-50 text-brand-700",
  descartado: "bg-rose-50 text-rose-700",
  firmado: "bg-emerald-50 text-emerald-700",
  abierta: "bg-emerald-50 text-emerald-700",
  preinforme_ia_no_validado: "bg-amber-50 text-amber-700",
  sin_analisis: "bg-slate-100 text-slate-700",
  activo: "bg-emerald-50 text-emerald-700",
  preparado: "bg-emerald-50 text-emerald-700",
  validacion: "bg-amber-50 text-amber-700",
  "produccion futura": "bg-brand-50 text-brand-700",
  laboratorio: "bg-cyan-50 text-cyan-700",
  synced: "bg-emerald-50 text-emerald-700",
  pending: "bg-amber-50 text-amber-700",
};

const navGroups = [
  {
    label: "Operación",
    items: [
      { key: "dashboard" as ViewKey, label: "Dashboard", icon: Home },
      { key: "patients" as ViewKey, label: "Pacientes", icon: Users },
      { key: "schedule" as ViewKey, label: "Agenda", icon: Calendar },
      { key: "consultations" as ViewKey, label: "Consultas", icon: Stethoscope },
      { key: "imagingAi" as ViewKey, label: "Imágenes + IA", icon: Activity },
      { key: "telemedicine" as ViewKey, label: "Telemedicina", icon: Video },
    ],
  },
  {
    label: "Gestión",
    items: [
      { key: "billing" as ViewKey, label: "Facturación", icon: FileText },
      { key: "cash" as ViewKey, label: "Caja", icon: CreditCard },
      { key: "products" as ViewKey, label: "Productos", icon: Package },
      { key: "crm" as ViewKey, label: "CRM", icon: MessageCircle },
      { key: "marketing" as ViewKey, label: "Marketing", icon: Mail },
    ],
  },
  {
    label: "Clínica",
    items: [
      { key: "hospitalization" as ViewKey, label: "Hospitalización", icon: ClipboardList },
      { key: "beds" as ViewKey, label: "Camas", icon: Bed },
      { key: "reports" as ViewKey, label: "Reportes", icon: Download },
      { key: "analytics" as ViewKey, label: "Analítica", icon: BarChart3 },
      { key: "clinicalTemplates" as ViewKey, label: "Plantillas", icon: ClipboardList },
      { key: "terminology" as ViewKey, label: "Terminologia + CDSS", icon: ShieldCheck },
    ],
  },
  {
    label: "Sistema",
    items: [
      { key: "aiRuntime" as ViewKey, label: "IA y sincronizacion", icon: Activity },
      { key: "settings" as ViewKey, label: "Configuración", icon: Settings },
      { key: "users" as ViewKey, label: "Usuarios", icon: UserCog },
      { key: "support" as ViewKey, label: "Soporte", icon: Ticket },
    ],
  },
];

function cx(...classes: Array<string | false | undefined>) {
  return classes.filter(Boolean).join(" ");
}

function Badge({ children, tone }: { children: string; tone?: string }) {
  return <span className={cx("inline-flex items-center rounded px-2 py-1 text-xs font-semibold", tone ?? Object.getOwnPropertyDescriptor(statusStyles, children)?.value ?? "bg-slate-100 text-slate-700")}>{children}</span>;
}

function Card({ title, action, children, className }: { title?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx("rounded-lg border border-slate-200 bg-white shadow-sm", className)}>
      {(title || action) && (
        <div className="flex min-h-12 items-center justify-between gap-3 border-b border-slate-100 px-5 py-3">
          {title && <h3 className="text-sm font-semibold text-slate-800">{title}</h3>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

function PrimaryButton({ children, icon, className, disabled, onClick, type = "button" }: ButtonHTMLAttributes<HTMLButtonElement> & { children: ReactNode; icon?: ReactNode }) {
  return (
    <button type={type} disabled={disabled} onClick={onClick} className={cx("inline-flex h-10 items-center justify-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-60", className)}>
      {icon}
      {children}
    </button>
  );
}

function SecondaryButton({ children, icon, className, disabled, onClick, type = "button" }: ButtonHTMLAttributes<HTMLButtonElement> & { children: ReactNode; icon?: ReactNode }) {
  return (
    <button type={type} disabled={disabled} onClick={onClick} className={cx("inline-flex h-10 items-center justify-center gap-2 rounded-md border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60", className)}>
      {icon}
      {children}
    </button>
  );
}

function StatCard({ label, value, icon, trend, accent }: { label: string; value: string; icon: ReactNode; trend: string; accent: string }) {
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
        </div>
        <div className={cx("flex h-10 w-10 items-center justify-center rounded-lg", accent)}>{icon}</div>
      </div>
      <p className="mt-4 text-sm text-slate-500">{trend}</p>
    </Card>
  );
}

function HeaderAction({ icon, label, onClick }: { icon: ReactNode; label: string; onClick?: () => void }) {
  return (
    <button title={label} aria-label={label} onClick={onClick} className="flex h-10 w-10 items-center justify-center rounded-md border border-slate-200 bg-white text-slate-600 transition hover:border-brand-200 hover:text-brand-700">
      {icon}
    </button>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="grid gap-1.5 text-sm font-medium text-slate-700">
      {label}
      {children}
    </label>
  );
}

function Input({ className, type = "text", value, onChange, placeholder, onKeyDown, name, readOnly, checked, min, max, step }: InputHTMLAttributes<HTMLInputElement>) {
  return <input type={type} value={value} onChange={onChange} placeholder={placeholder} onKeyDown={onKeyDown} name={name} readOnly={readOnly} checked={checked} min={min} max={max} step={step} className={cx("h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-100", className)} />;
}

function TextArea({ className, value, onChange, placeholder, name, rows }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea value={value} onChange={onChange} placeholder={placeholder} name={name} rows={rows} className={cx("min-h-28 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-100", className)} />;
}

function NoticeBanner({ notice }: { notice: AppNotice | null }) {
  if (!notice) return null;
  const toneMap = {
    ok: "border-emerald-200 bg-emerald-50 text-emerald-800",
    warn: "border-amber-200 bg-amber-50 text-amber-800",
    error: "border-rose-200 bg-rose-50 text-rose-800",
  };
  const tone = Object.getOwnPropertyDescriptor(toneMap, notice.tone)?.value;
  return <div className={cx("rounded-lg border px-4 py-3 text-sm font-medium", tone)}>{notice.message}</div>;
}

function LoginScreen({ onLogin, loading, notice }: { onLogin: (email: string, password: string) => Promise<void>; loading: boolean; notice: AppNotice | null }) {
  const [email, setEmail] = useState("doctor@delmat.local");
  const [password, setPassword] = useState("Demo2026!");
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onLogin(email, password);
  };

  return (
    <main className="flex min-h-screen bg-slate-50">
      <section className="hidden w-[46%] flex-col justify-between bg-gradient-to-br from-brand-800 to-brand-600 p-10 text-white lg:flex">
        <div className="w-full max-w-md rounded-lg bg-white p-4 shadow-xl">
          <img src={LOGO_HORIZONTAL} alt="Clinica DelMat" className="h-auto w-full" />
        </div>
        <div className="max-w-md">
          <p className="text-sm font-semibold uppercase tracking-wide text-brand-100">{t('emrGestionClinica')}</p>
          <h1 className="mt-4 text-4xl font-bold leading-tight">{t('operacionMedicaCompletaParaCli')}</h1>
          <div className="mt-8 grid gap-3 text-sm text-brand-50">
            <div className="flex items-center gap-3"><ShieldCheck className="h-5 w-5" /> Auditoria clinica y control de permisos</div>
            <div className="flex items-center gap-3"><Calendar className="h-5 w-5" /> Agenda, caja, CRM y hospitalizacion</div>
            <div className="flex items-center gap-3"><Building2 className="h-5 w-5" /> Multi-clinica y multi-sede desde el modelo base</div>
          </div>
        </div>
        <p className="text-sm text-brand-100">{t('conectadoAFastapiUsuariosPermi')}</p>
      </section>

      <section className="flex flex-1 items-center justify-center p-6">
        <Card className="w-full max-w-md p-7">
          <div className="mb-7">
            <div className="mb-5 lg:hidden">
              <img src={LOGO_HORIZONTAL} alt="Clinica DelMat" className="h-auto w-64 max-w-full" />
            </div>
            <h2 className="text-2xl font-bold text-slate-900">{t('iniciarSesion')}</h2>
            <p className="mt-2 text-sm text-slate-500">{t('accesoSeguroParaEquiposMedicos')}</p>
          </div>
          <form className="grid gap-4" onSubmit={submit}>
            <NoticeBanner notice={notice} />
            <Field label="Correo">
              <Input value={email} onChange={(event) => setEmail(event.target.value)} placeholder="doctor@delmat.local" />
            </Field>
            <Field label="Contrasena">
              <Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Contrasena" />
            </Field>
            <div className="flex items-center justify-between text-sm">
              <label className="flex items-center gap-2 text-slate-600">
                <input type="checkbox" className="h-4 w-4 rounded border-slate-300 text-brand-600" />
                Mantener sesion
              </label>
              <button type="button" className="font-semibold text-brand-700">2FA</button>
            </div>
            <PrimaryButton type="submit" disabled={loading} icon={<Lock className="h-4 w-4" />}>{loading ? "Validando..." : "Entrar"}</PrimaryButton>
          </form>
        </Card>
      </section>
    </main>
  );
}

function Sidebar({ activeView, setActiveView, onClose }: { activeView: ViewKey; setActiveView: (view: ViewKey) => void; onClose?: () => void }) {
  return (
    <aside className="flex h-full w-72 flex-col border-r border-slate-200 bg-white">
      <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5">
        <div className="flex min-w-0 items-center gap-3">
          <img src={LOGO_HORIZONTAL} alt="Clinica DelMat" className="h-auto w-52 max-w-full" />
        </div>
        {onClose && <HeaderAction label="Cerrar menu" icon={<X className="h-4 w-4" />} onClick={onClose} />}
      </div>
      <nav className="flex-1 overflow-y-auto px-3 py-4">
        {navGroups.map((group) => (
          <div key={group.label} className="mb-5">
            <p className="mb-2 px-3 text-[11px] font-bold uppercase tracking-wide text-slate-400">{group.label}</p>
            <div className="grid gap-1">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = activeView === item.key || (activeView === "patientProfile" && item.key === "patients") || (activeView === "clinicalRecord" && item.key === "patients");
                return (
                  <button
                    key={item.key}
                    onClick={() => {
                      setActiveView(item.key);
                      onClose?.();
                    }}
                    className={cx(
                      "flex h-10 items-center gap-3 rounded-md px-3 text-sm font-medium transition",
                      active ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900",
                    )}
                  >
                    <Icon className={cx("h-4 w-4", active ? "text-brand-700" : "text-slate-400")} />
                    <span className="truncate">{item.label}</span>
                    {active && <ChevronRight className="ml-auto h-4 w-4" />}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
      <div className="border-t border-slate-100 p-4">
        <div className="flex items-center gap-3 rounded-lg bg-slate-50 p-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-600 text-sm font-bold text-white">VR</div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900">{t('draValeriaRios')}</p>
            <p className="text-xs text-slate-500">{t('medicinaInterna')}</p>
          </div>
        </div>
      </div>
    </aside>
  );
}

function AppShell({
  activeView,
  setActiveView,
  children,
  onOpenPanel,
  onLogout,
}: {
  activeView: ViewKey;
  setActiveView: (view: ViewKey) => void;
  children: ReactNode;
  onOpenPanel: (panel: PanelKey) => void;
  onLogout: () => void;
}) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      <div className="hidden lg:block">
        <Sidebar activeView={activeView} setActiveView={setActiveView} />
      </div>
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <button className="flex-1 bg-slate-900/30" aria-label="Cerrar menu" onClick={() => setMobileNavOpen(false)} />
          <Sidebar activeView={activeView} setActiveView={setActiveView} onClose={() => setMobileNavOpen(false)} />
        </div>
      )}
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center gap-3 border-b border-slate-200 bg-white px-4 shadow-sm md:px-6">
          <div className="lg:hidden"><HeaderAction label="Menu" icon={<Menu className="h-4 w-4" />} onClick={() => setMobileNavOpen(true)} /></div>
          <img src={LOGO_SYMBOL} alt="Clinica DelMat" className="h-10 w-auto lg:hidden" />
          <div className="relative min-w-0 flex-1 md:max-w-xl">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input className="h-10 w-full rounded-md border border-slate-300 bg-slate-50 pl-9 pr-3 text-sm outline-none transition focus:border-brand-500 focus:bg-white focus:ring-2 focus:ring-brand-100" placeholder="Buscar pacientes, citas, documentos o facturas" />
          </div>
          <div className="hidden items-center gap-2 md:flex">
            <SecondaryButton icon={<Building2 className="h-4 w-4" />}>{t('sedeCentral')}</SecondaryButton>
            <HeaderAction label="Nueva nota rapida" icon={<PanelRightOpen className="h-4 w-4" />} onClick={() => onOpenPanel("note")} />
            <HeaderAction label="Notificaciones" icon={<Bell className="h-4 w-4" />} />
            <HeaderAction label="Cerrar sesion" icon={<LogOut className="h-4 w-4" />} onClick={onLogout} />
          </div>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto p-4 md:p-6">{children}</div>
      </main>
    </div>
  );
}

function DashboardView({
  overview,
  openPanel,
  goTo,
}: {
  overview: DashboardOverview | null;
  openPanel: (panel: PanelKey) => void;
  goTo: (view: ViewKey) => void;
}) {
  const appointmentChart = Object.entries(overview?.appointment_statuses ?? {}).map(([label, value]) => [label, value] as [string, number]);
  const diagnosisChart = (overview?.frequent_diagnoses ?? []).map((item) => [item.code, item.count] as [string, number]);
  return (
    <div className="grid gap-6">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <p className="text-sm font-semibold text-brand-700">{t('operacionClinica')}</p>
          <h1 className="text-2xl font-bold text-slate-900">{t('dashboardGeneral')}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={() => openPanel("appointment")}>{t('nuevaCita')}</PrimaryButton>
          <SecondaryButton icon={<Users className="h-4 w-4" />} onClick={() => goTo("patients")}>{t('pacientes')}</SecondaryButton>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Pacientes activos" value={formatCount(overview?.patients)} trend="Fuente: /api/reports/overview" accent="bg-brand-50 text-brand-700" icon={<Users className="h-5 w-5" />} />
        <StatCard label="Consultas del mes" value={formatCount(overview?.consultations_month)} trend={`${formatCount(overview?.appointments_today)} citas registradas`} accent="bg-emerald-50 text-emerald-700" icon={<Stethoscope className="h-5 w-5" />} />
        <StatCard label="Ingresos del mes" value={formatCurrency(overview?.revenue_month)} trend="Facturas reales del backend" accent="bg-amber-50 text-amber-700" icon={<DollarSign className="h-5 w-5" />} />
        <StatCard label="Ocupacion camas" value={`${overview?.bed_occupancy_rate ?? 0}%`} trend={`${formatCount(overview?.open_leads)} leads abiertos`} accent="bg-rose-50 text-rose-700" icon={<Bed className="h-5 w-5" />} />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.3fr_0.7fr]">
        <Card title="Citas por estado" action={<Badge tone="bg-brand-50 text-brand-700">{t('backend')}</Badge>}>
          {appointmentChart.length ? <ChartBars data={appointmentChart} /> : <SimpleList rows={["Sin citas registradas todavia"]} />}
        </Card>
        <Card title="Riesgos operativos">
          <div className="grid gap-3 p-5">
            {[
              { label: "Diagnosticos frecuentes", value: formatCount(diagnosisChart.length), tone: "text-amber-700", icon: AlertTriangle },
              { label: "Leads abiertos", value: formatCount(overview?.open_leads), tone: "text-rose-700", icon: Ticket },
              { label: "Inventario bajo", value: "Ver productos", tone: "text-amber-700", icon: Package },
              { label: "Auditorias clinicas", value: "Audit log", tone: "text-brand-700", icon: ShieldCheck },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.label} className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center gap-3">
                    <Icon className={cx("h-5 w-5", item.tone)} />
                    <p className="text-sm font-medium text-slate-700">{item.label}</p>
                  </div>
                  <p className="text-sm font-bold text-slate-900">{item.value}</p>
                </div>
              );
            })}
          </div>
        </Card>
      </div>
    </div>
  );
}

function PatientActionButton({ label, icon, danger, onClick }: { label: string; icon: ReactNode; danger?: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={(event) => {
        event.stopPropagation();
        onClick();
      }}
      className={cx(
        "group relative inline-flex h-8 w-8 items-center justify-center rounded-full border bg-white transition",
        danger ? "border-rose-300 text-rose-600 hover:bg-rose-50" : "border-slate-300 text-brand-600 hover:border-brand-500 hover:bg-brand-50",
      )}
    >
      {icon}
      <span className="pointer-events-none absolute top-10 z-10 hidden whitespace-nowrap rounded bg-slate-800 px-2 py-1 text-xs font-semibold text-white shadow-lg group-hover:block">{label}</span>
    </button>
  );
}

function PatientsView({
  patients,
  openPanel,
  selectPatient,
  editPatient,
  deletePatient,
  startConsultation,
}: {
  patients: Patient[];
  openPanel: (panel: PanelKey) => void;
  selectPatient: (id: number) => void;
  editPatient: (id: number) => void;
  deletePatient: (id: number) => void;
  startConsultation: (id: number) => void;
}) {
  const [query, setQuery] = useState("");
  const filteredPatients = patients.filter((patient) => {
    const haystack = `${patient.name} ${patient.email} ${patient.phone} ${patient.document} ${patient.record}`.toLowerCase();
    return haystack.includes(query.toLowerCase());
  });
  const initials = (name: string) => name.split(" ").map((part) => part[0]).join("").slice(0, 2);

  return (
    <div className="grid gap-6">
      <PageHeader
        title="Pacientes"
        subtitle="Directorio editable con busqueda global, acciones rapidas, perfil y consulta."
        action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={() => openPanel("patient")}>{t('nuevoPaciente')}</PrimaryButton>}
      />
      <Card>
        <div className="grid gap-3 border-b border-slate-100 p-4 md:grid-cols-[minmax(260px,720px)_auto] md:items-center md:justify-between">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-5 w-5 text-slate-400" />
            <Input className="pl-10" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Buscar paciente por nombre, email, celular, DNI/CURP, registro medico" />
          </div>
          <SecondaryButton icon={<ChevronDown className="h-4 w-4" />} onClick={() => openPanel("patient")}>{t('nuevoPaciente')}</SecondaryButton>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-3 font-semibold">{t('nombres')}</th>
                <th className="px-5 py-3 font-semibold">{t('fechaDeNacimiento')}</th>
                <th className="px-5 py-3 font-semibold">{t('sexo')}</th>
                <th className="px-5 py-3 font-semibold">{t('email')}</th>
                <th className="px-5 py-3 font-semibold">{t('telefono')}</th>
                <th className="px-5 py-3 font-semibold">{t('acciones')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredPatients.map((patient) => (
                <tr key={patient.id} className="cursor-pointer transition hover:bg-brand-50/60" onClick={() => selectPatient(patient.id)}>
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-3">
                      <div className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full bg-amber-100 text-sm font-bold text-amber-700">
                        {patient.photoUrl ? <img src={apiAssetUrl(patient.photoUrl)} alt="" className="h-full w-full object-cover" /> : initials(patient.name)}
                      </div>
                      <div>
                        <p className="font-semibold text-slate-900">{patient.name}</p>
                        <p className="text-xs text-slate-500">{patient.record}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-4 text-slate-600">{patient.birthDate}</td>
                  <td className="px-5 py-4 text-slate-600">{patient.sex}</td>
                  <td className="px-5 py-4"><Badge tone="bg-brand-50 text-brand-700">{patient.email || "sin email"}</Badge></td>
                  <td className="px-5 py-4 text-slate-600">{patient.phone || "sin celular"}</td>
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-2">
                      <PatientActionButton label="Iniciar consulta" icon={<Plus className="h-4 w-4" />} onClick={() => startConsultation(patient.id)} />
                      <PatientActionButton label="Editar paciente" icon={<Pencil className="h-4 w-4" />} onClick={() => editPatient(patient.id)} />
                      <PatientActionButton label="Ver perfil del paciente" icon={<FolderOpen className="h-4 w-4" />} onClick={() => selectPatient(patient.id)} />
                      <PatientActionButton label="Borrar paciente" icon={<Trash2 className="h-4 w-4" />} danger onClick={() => deletePatient(patient.id)} />
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function PatientProfileView({
  patient,
  summary,
  goToClinical,
  editPatient,
  startConsultation,
}: {
  patient: Patient;
  summary: PatientSummaryData | null;
  goToClinical: () => void;
  editPatient: (id: number) => void;
  startConsultation: (id: number) => void;
}) {
  const latestVitals = summary?.vital_signs?.[0];
  const bloodPressure = latestVitals?.blood_pressure_systolic || latestVitals?.blood_pressure_diastolic
    ? `${latestVitals?.blood_pressure_systolic ?? "--"}/${latestVitals?.blood_pressure_diastolic ?? "--"}`
    : "--/--";
  const allergyRows = summary?.allergies?.length
    ? summary.allergies.map((allergy) => `${allergy.substance ?? "Alergia"}${allergy.reaction ? `: ${allergy.reaction}` : ""}${allergy.severity ? ` (${allergy.severity})` : ""}`)
    : ["Sin alergias activas registradas"];
  const diagnosisRows = summary?.diagnoses?.length
    ? summary.diagnoses.map((diagnosis) => `${diagnosis.code ?? "CIE-10"} ${diagnosis.description ?? ""}`.trim())
    : ["Sin problemas activos registrados"];
  const medicationRows = summary?.medications?.length
    ? summary.medications.map((medication) => `${medication.name ?? "Medicamento"} ${[medication.dosage, medication.frequency].filter(Boolean).join(", ")}`)
    : ["Sin medicamentos activos"];
  const historyRows = summary?.histories?.length
    ? summary.histories.map((history) => `${history.category ?? "Antecedente"}: ${history.description ?? "Sin detalle"}`)
    : ["Sin antecedentes estructurados"];
  const fileRows = summary?.files?.length
    ? summary.files.map((file) => `${file.filename ?? "Archivo"}${file.category ? ` · ${file.category}` : ""}`)
    : ["Sin adjuntos clinicos"];
  return (
    <div className="grid gap-6 xl:grid-cols-[320px_1fr]">
      <aside className="grid gap-4">
        <Card className="p-5">
          <div className="flex flex-col items-center text-center">
            <div className="flex h-20 w-20 items-center justify-center overflow-hidden rounded-full bg-brand-50 text-2xl font-bold text-brand-700">
              {patient.photoUrl ? <img src={apiAssetUrl(patient.photoUrl)} alt="Foto del paciente" className="h-full w-full object-cover" /> : patient.name.split(" ").map((part) => part[0]).join("").slice(0, 2)}
            </div>
            <h1 className="mt-4 text-xl font-bold text-slate-900">{patient.name}</h1>
            <p className="text-sm text-slate-500">{patient.record}</p>
          </div>
          <div className="mt-5 grid gap-3 text-sm">
            <InfoRow label="Documento" value={patient.document} />
            <InfoRow label="Nacimiento" value={patient.birthDate} />
            <InfoRow label="Sexo" value={patient.sex} />
            <InfoRow label="Telefono" value={patient.phone} />
            <InfoRow label="Email" value={patient.email} />
          </div>
          <div className="mt-5 grid gap-2">
            <PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={() => startConsultation(patient.id)}>{t('iniciarConsulta')}</PrimaryButton>
            <SecondaryButton icon={<Pencil className="h-4 w-4" />} onClick={() => editPatient(patient.id)}>{t('editarPaciente')}</SecondaryButton>
            <SecondaryButton icon={<HeartPulse className="h-4 w-4" />} onClick={goToClinical}>{t('historiaClinica')}</SecondaryButton>
          </div>
        </Card>
        <Card title="Alertas">
          <div className="grid gap-3 p-4 text-sm">
            {allergyRows.map((row) => <div key={row} className="rounded-lg bg-rose-50 p-3 text-rose-800">{row}</div>)}
            <div className="rounded-lg bg-amber-50 p-3 text-amber-800">{summary ? `Resumen cargado desde /api/patients/${patient.id}/summary.` : "Resumen clinico pendiente de cargar desde el backend."}</div>
          </div>
        </Card>
      </aside>
      <section className="grid gap-6">
        <div className="grid gap-4 md:grid-cols-3">
          <StatCard label="Presion arterial" value={bloodPressure} trend={latestVitals ? dateLabel(latestVitals.created_at) : "Sin registro"} accent="bg-brand-50 text-brand-700" icon={<HeartPulse className="h-5 w-5" />} />
          <StatCard label="IMC" value={latestVitals?.bmi ? String(latestVitals.bmi) : "Sin dato"} trend={latestVitals?.weight_kg ? `${latestVitals.weight_kg} kg` : "Antropometria pendiente"} accent="bg-amber-50 text-amber-700" icon={<Activity className="h-5 w-5" />} />
          <StatCard label="Saturacion" value={latestVitals?.oxygen_saturation ? `${latestVitals.oxygen_saturation}%` : "Sin dato"} trend={latestVitals?.heart_rate ? `FC ${latestVitals.heart_rate} bpm` : "Sin registro"} accent="bg-emerald-50 text-emerald-700" icon={<CheckCircle2 className="h-5 w-5" />} />
        </div>
        <div className="grid gap-6 xl:grid-cols-2">
          <Card title="Problemas activos">
            <SimpleList rows={diagnosisRows} />
          </Card>
          <Card title="Medicamentos activos">
            <SimpleList rows={medicationRows} />
          </Card>
          <Card title="Vacunas y antecedentes">
            <SimpleList rows={historyRows} />
          </Card>
          <Card title="Archivos">
            <SimpleList rows={fileRows} />
          </Card>
        </div>
      </section>
    </div>
  );
}

function ClinicalRecordView({ patient, summary, notes, openPanel, onSaved, currentUser, providers }: { patient: Patient; summary: PatientSummaryData | null; notes: ClinicalNote[]; openPanel: (panel: PanelKey) => void; onSaved: () => Promise<void>; currentUser: CurrentUser | null; providers: Provider[] }) {
  if (patient.id >= 0) return <ClinicalEncounterView patient={patient} summary={summary} notes={notes} openPanel={openPanel} onSaved={onSaved} currentUser={currentUser} providers={providers} />;
  return (
    <div className="grid gap-6">
      <PageHeader title="Historia clinica" subtitle={`${patient.name} · ${patient.record}`} action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={() => openPanel("note")}>{t('nuevaNota')}</PrimaryButton>} />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Ultima evolucion" value="Hoy 09:42" trend="SOAP firmado por Dra. Valeria" accent="bg-brand-50 text-brand-700" icon={<FileText className="h-5 w-5" />} />
        <StatCard label="Alergias activas" value="1" trend="Penicilina - riesgo alto" accent="bg-rose-50 text-rose-700" icon={<AlertTriangle className="h-5 w-5" />} />
        <StatCard label="Medicamentos" value="3" trend="1 requiere conciliacion" accent="bg-amber-50 text-amber-700" icon={<Pill className="h-5 w-5" />} />
        <StatCard label="Ordenes abiertas" value="2" trend="Laboratorio e imagenes" accent="bg-cyan-50 text-cyan-700" icon={<ClipboardList className="h-5 w-5" />} />
      </div>
      <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
        <Card title="Nota clinica enriquecida">
          <div className="grid gap-4 p-5">
            <div className="flex flex-wrap gap-2">
              {["SOAP", "Medicina interna", "Teleconsulta", "Control"].map((template) => <Badge key={template} tone="bg-slate-100 text-slate-700">{template}</Badge>)}
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="Subjetivo"><TextArea placeholder="Motivo, sintomas, evolucion percibida y antecedentes relevantes..." /></Field>
              <Field label="Objetivo"><TextArea placeholder="Examen fisico, signos vitales, hallazgos positivos y negativos..." /></Field>
              <Field label="Analisis"><TextArea placeholder="Impresion diagnostica, severidad, diferenciales y factores de riesgo..." /></Field>
              <Field label="Plan"><TextArea placeholder="Tratamiento, educacion, controles, interconsultas y signos de alarma..." /></Field>
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              <Field label="Diagnostico CIE-10"><Input placeholder="R10.4 Dolor abdominal no especificado" /></Field>
              <Field label="Procedimiento CUPS"><Input placeholder="890201 Consulta primera vez" /></Field>
              <Field label="Prioridad"><Input placeholder="Ambulatorio / urgente / control" /></Field>
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              <Field label="Receta"><TextArea placeholder="Medicamento, concentracion, dosis, frecuencia, duracion e indicaciones..." /></Field>
              <Field label="Ordenes"><TextArea placeholder="Hemograma, perfil tiroideo, ecografia, interconsulta..." /></Field>
              <Field label="Adjuntos"><TextArea placeholder="Resultados, imagenes, consentimientos e informes externos..." /></Field>
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              <SecondaryButton icon={<Download className="h-4 w-4" />} onClick={() => window.print()}>{t('imprimirPdf')}</SecondaryButton>
              <PrimaryButton icon={<ShieldCheck className="h-4 w-4" />} onClick={() => openPanel("note")}>{t('guardarEvolucion')}</PrimaryButton>
            </div>
          </div>
        </Card>
        <div className="grid gap-6">
          <Card title="Evoluciones guardadas">
            <SimpleList rows={(notes.length ? notes.slice(0, 4).map((note) => `${dateLabel(note.createdAt)} · ${note.noteType}: ${note.content.slice(0, 120)}`) : ["Sin evoluciones registradas para este paciente"])} />
          </Card>
          <Card title="Auditoria clinica">
            <SimpleList rows={["Creacion de nota por Dra. Valeria Rios", "Actualizacion de signos vitales por Enfermeria", "Adjunto PDF de laboratorio"]} />
          </Card>
          <Card title="Antecedentes">
            <SimpleList rows={["Patologico: hipotiroidismo", "Quirurgico: apendicectomia", "Alergico: penicilina", "Habitos: no fumadora"]} />
          </Card>
          <Card title="Signos vitales completos">
            <SimpleList rows={["Talla: 1.62 m", "Peso: 67 kg - IMC 25.5", "PA: 118/76 mmHg - FC 74 lpm", "FR: 16 rpm - Temp: 36.7 C - SatO2: 98%", "Masa muscular: 42% - grasa corporal: 29%"]} />
          </Card>
          <Card title="Problemas, medicamentos y alergias">
            <SimpleList rows={["R10.4 Dolor abdominal no especificado - activo", "E03.9 Hipotiroidismo - cronico controlado", "Levotiroxina 50 mcg VO cada manana", "Paracetamol 500 mg VO si dolor", "Alergia penicilina: urticaria documentada"]} />
          </Card>
        </div>
      </div>
    </div>
  );
}

type ClinicalRecordTab = "historial" | "padecimiento" | "topografica" | "fisico" | "diagnostico" | "cargos";

function decimalValue(value: string) {
  const parsed = Number(String(value).replace(",", "."));
  return Number.isFinite(parsed) ? parsed : undefined;
}

function integerValue(value: string) {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function ClinicalEncounterView({ patient, summary, notes, openPanel, onSaved, currentUser, providers }: { patient: Patient; summary: PatientSummaryData | null; notes: ClinicalNote[]; openPanel: (panel: PanelKey) => void; onSaved: () => Promise<void>; currentUser: CurrentUser | null; providers: Provider[] }) {
  const [activeTab, setActiveTab] = useState<ClinicalRecordTab>("padecimiento");
  const [notice, setNotice] = useState<AppNotice | null>(null);
  const [saving, setSaving] = useState(false);
  const [attachmentFiles, setAttachmentFiles] = useState<File[]>([]);
  const [selectedProviderId, setSelectedProviderId] = useState(String(currentUser?.id ?? providers[0]?.id ?? ""));
  const [vitals, setVitals] = useState({ heightM: "1.70", weightKg: "70.00", temperatureC: "37.00", respiratoryRate: "17", systolic: "120", diastolic: "80", heartRate: "80", oxygenSaturation: "98", headCircumference: "36.00", muscleMass: "15.00", bodyFat: "20.00" });
  const [complaint, setComplaint] = useState({ chiefComplaint: "", currentIllness: "", nutrition: "", notes: "" });
  const [topography, setTopography] = useState({ region: "", laterality: "", finding: "" });
  const [physicalExam, setPhysicalExam] = useState({ subsystem: "", findings: "" });
  const [diagnosisPlan, setDiagnosisPlan] = useState({ diagnosis: "", diagnosisCode: "", diagnosisDescription: "", diagnosisSystem: "CIE-10", labs: "", imaging: "", procedures: "", medicationName: "", medicationDose: "", medicationFrequency: "", instructions: "", treatmentPlan: "", chargeService: "Consulta medicina interna", chargeAmount: "150.00" });
  const heightMeters = decimalValue(vitals.heightM);
  const weightKg = decimalValue(vitals.weightKg);
  const bmi = heightMeters && weightKg ? (weightKg / (heightMeters * heightMeters)).toFixed(2) : "";

  const updateVitals = (key: string, value: string) => setVitals((current) => ({ ...current, [key]: value } as typeof current));
  const updateComplaint = (key: string, value: string) => setComplaint((current) => ({ ...current, [key]: value } as typeof current));
  const updateTopography = (key: string, value: string) => setTopography((current) => ({ ...current, [key]: value } as typeof current));
  const updatePhysicalExam = (key: string, value: string) => setPhysicalExam((current) => ({ ...current, [key]: value } as typeof current));
  const updateDiagnosisPlan = (key: string, value: string) => setDiagnosisPlan((current) => ({ ...current, [key]: value } as typeof current));

  useEffect(() => {
    if (selectedProviderId && providers.some((provider) => provider.id === selectedProviderId)) return;
    setSelectedProviderId(String(currentUser?.id ?? providers[0]?.id ?? ""));
  }, [currentUser?.id, providers, selectedProviderId]);

  const saveEncounter = async () => {
    const providerId = Number(selectedProviderId || currentUser?.id || providers[0]?.id || 0);
    if (!providerId) {
      setNotice({ tone: "error", message: "Seleccione el profesional responsable antes de guardar la evolucion." });
      return;
    }
    if (!diagnosisPlan.diagnosisCode || !diagnosisPlan.diagnosisDescription) {
      setActiveTab("diagnostico");
      setNotice({ tone: "error", message: "Seleccione un diagnostico CIE-10 de la lista antes de terminar la consulta." });
      return;
    }
    setSaving(true);
    setNotice(null);
    try {
      const encounterResponse = await apiFetch("/api/clinical-encounters", {
        method: "POST",
        body: JSON.stringify({
          patient_id: patient.id,
          provider_id: providerId,
          status: "en_atencion",
          complaint,
          topography,
          physical_exam: physicalExam,
          diagnosis_plan: diagnosisPlan,
          vitals: {
            height_cm: heightMeters ? heightMeters * 100 : null,
            weight_kg: weightKg ?? null,
            bmi: bmi ? Number(bmi) : null,
            temperature_c: decimalValue(vitals.temperatureC) ?? null,
            respiratory_rate: integerValue(vitals.respiratoryRate) ?? null,
            blood_pressure_systolic: integerValue(vitals.systolic) ?? null,
            blood_pressure_diastolic: integerValue(vitals.diastolic) ?? null,
            heart_rate: integerValue(vitals.heartRate) ?? null,
            oxygen_saturation: decimalValue(vitals.oxygenSaturation) ?? null,
            head_circumference_cm: decimalValue(vitals.headCircumference) ?? null,
            muscle_mass_kg: decimalValue(vitals.muscleMass) ?? null,
            body_fat_percentage: decimalValue(vitals.bodyFat) ?? null,
          },
        }),
      });
      await requireOk(encounterResponse, "No se pudo guardar la consulta integral");
      const encounter = await encounterResponse.json();
      const consultation = encounter.consultation;
      const requests: Promise<Response>[] = [];
      attachmentFiles.forEach((file) => {
        const uploadBody = new FormData();
        uploadBody.append("file", file);
        uploadBody.append("patient_id", String(patient.id));
        uploadBody.append("consultation_id", String(consultation.id));
        uploadBody.append("uploaded_by_id", String(providerId));
        uploadBody.append("category", "consulta");
        requests.push(apiFetch("/api/files/upload", { method: "POST", body: uploadBody }));
      });
      const results = await Promise.all(requests);
      await Promise.all(results.map((response) => requireOk(response, "No se pudo subir un adjunto de la consulta")));
      setAttachmentFiles([]);
      setNotice({ tone: "ok", message: `Consulta guardada: signos vitales, nota, diagnostico, receta, ordenes y ${attachmentFiles.length} adjuntos vinculados al paciente.` });
      await onSaved();
    } catch {
      setNotice({ tone: "error", message: "No se pudo guardar la consulta completa. Revise el backend y campos obligatorios." });
    } finally {
      setSaving(false);
    }
  };

  const tabs: Array<{ key: ClinicalRecordTab; label: string }> = [
    { key: "historial", label: "Historial" },
    { key: "padecimiento", label: "Notas de Padecimiento" },
    { key: "topografica", label: "Exploracion Topografica" },
    { key: "fisico", label: "Examen Fisico" },
    { key: "diagnostico", label: "Diagnostico y Tratamiento" },
    { key: "cargos", label: "Cargos" },
  ];

  return (
    <div className="grid gap-6">
      <NoticeBanner notice={notice} />
      <section className="rounded-lg border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-col gap-4 border-b border-slate-100 p-4 xl:flex-row xl:items-center xl:justify-between">
          <div className="flex items-center gap-4">
            <div className="flex h-14 w-14 items-center justify-center overflow-hidden rounded-full bg-slate-100 text-lg font-bold text-slate-500">
              {patient.photoUrl ? <img src={apiAssetUrl(patient.photoUrl)} alt="Foto del paciente" className="h-full w-full object-cover" /> : patient.name.split(" ").map((part) => part[0]).join("").slice(0, 2)}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-bold text-slate-900">{patient.name}</h1>
                <Badge tone="bg-brand-50 text-brand-700">{patient.source}</Badge>
                <Badge tone="bg-pink-50 text-pink-700">{toInputDate()}</Badge>
              </div>
              <p className="mt-1 text-sm text-slate-500">{patient.birthDate} · {patient.sex} · {patient.email || "sin email"} · {patient.phone || "sin celular"}</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Field label="Profesional responsable">
              <select value={selectedProviderId} onChange={(event) => setSelectedProviderId(event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
                {providers.map((provider) => <option key={provider.id} value={provider.id}>{provider.name} - {provider.specialty}</option>)}
              </select>
            </Field>
            <SecondaryButton icon={<MoreHorizontal className="h-4 w-4" />} onClick={() => openPanel("note")}>{t('notaRapida')}</SecondaryButton>
            <PrimaryButton icon={<CheckCircle2 className="h-4 w-4" />} onClick={() => void saveEncounter()} disabled={saving}>{saving ? "Guardando..." : "Terminar consulta"}</PrimaryButton>
          </div>
        </div>
        <div className="flex gap-2 overflow-x-auto px-4">
          {tabs.map((tab) => <button key={tab.key} onClick={() => setActiveTab(tab.key)} className={cx("h-12 shrink-0 border-b-2 px-3 text-sm font-semibold transition", activeTab === tab.key ? "border-brand-600 text-slate-900" : "border-transparent text-slate-500 hover:text-brand-700")}>{tab.label}</button>)}
        </div>
      </section>
      {activeTab === "historial" && <ClinicalHistoryTab summary={summary} notes={notes} />}
      {activeTab === "padecimiento" && <ComplaintTab vitals={vitals} bmi={bmi} updateVitals={updateVitals} complaint={complaint} updateComplaint={updateComplaint} attachmentFiles={attachmentFiles} setAttachmentFiles={setAttachmentFiles} />}
      {activeTab === "topografica" && <TopographicTab topography={topography} updateTopography={updateTopography} />}
      {activeTab === "fisico" && <PhysicalExamTab physicalExam={physicalExam} updatePhysicalExam={updatePhysicalExam} />}
      {activeTab === "diagnostico" && <DiagnosisTreatmentTab diagnosisPlan={diagnosisPlan} updateDiagnosisPlan={updateDiagnosisPlan} saving={saving} saveEncounter={saveEncounter} />}
      {activeTab === "cargos" && <ChargesTab diagnosisPlan={diagnosisPlan} updateDiagnosisPlan={updateDiagnosisPlan} />}
    </div>
  );
}

function ClinicalHistoryTab({ summary, notes }: { summary: PatientSummaryData | null; notes: ClinicalNote[] }) {
  const sections = [
    ["Archivos adjuntos", `${summary?.files?.length ?? 0} resultados, imagenes, consentimientos o recetas PDF.`, Paperclip],
    ["Lista de problemas", `${summary?.diagnoses?.length ?? 0} diagnosticos CIE-10 activos o resueltos.`, ClipboardList],
    ["Notas de Historia Clinica", notes.length ? `${notes.length} notas registradas.` : "Sin notas registradas.", FileText],
    ["Consultas Pasadas", `${summary?.appointments?.length ?? 0} atenciones previas en linea de tiempo.`, Calendar],
    ["Antecedentes Clinicos", `${summary?.histories?.length ?? 0} antecedentes estructurados: patologicos, quirurgicos, alergicos, familiares y habitos.`, Stethoscope],
    ["Notas de Padecimiento", "Motivo de consulta y enfermedad actual.", HeartPulse],
    ["Nutricion", "Dieta, antropometria y seguimiento nutricional.", Activity],
    ["Exploracion Topografica", "Marcaje corporal anterior/posterior.", Search],
    ["Examen Fisico", "Revision por sistemas y hallazgos.", ClipboardList],
    ["Diagnostico y Tratamiento", "CIE-10, ordenes, receta y plan.", Pill],
  ] as const;

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_420px]">
      <Card title="Resumen clinico">
        <div className="divide-y divide-slate-100">
          {sections.map(([title, description, Icon]) => (
            <details key={title} className="group">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4">
                <span className="flex items-center gap-3 font-semibold text-slate-900"><Icon className="h-5 w-5 text-brand-600" />{title}</span>
                <ChevronDown className="h-4 w-4 text-slate-400 transition group-open:rotate-180" />
              </summary>
              <div className="px-14 pb-4 text-sm text-slate-500">{description}</div>
            </details>
          ))}
        </div>
      </Card>
      <Card title="Evoluciones guardadas">
        <SimpleList rows={(notes.length ? notes.slice(0, 8).map((note) => `${dateLabel(note.createdAt)} · ${note.noteType}: ${note.content.slice(0, 140)}`) : ["Sin evoluciones registradas para este paciente"])} />
      </Card>
    </div>
  );
}

function VitalRow({ label, value, unit, icon, onChange, readOnly }: { label: string; value: string; unit: string; icon: ReactNode; onChange?: (value: string) => void; readOnly?: boolean }) {
  return (
    <div className="grid grid-cols-[24px_1fr_110px_70px] items-center gap-3 border-b border-slate-100 px-4 py-3 text-sm">
      <span className="text-brand-600">{icon}</span>
      <span className="text-slate-600">{label}</span>
      <Input className="h-8 text-right" value={value} onChange={(event) => onChange?.(event.target.value)} readOnly={readOnly} />
      <span className="text-slate-500">{unit}</span>
    </div>
  );
}

function ComplaintTab({
  vitals,
  bmi,
  updateVitals,
  complaint,
  updateComplaint,
  attachmentFiles,
  setAttachmentFiles,
}: {
  vitals: Record<string, string>;
  bmi: string;
  updateVitals: (key: string, value: string) => void;
  complaint: Record<string, string>;
  updateComplaint: (key: string, value: string) => void;
  attachmentFiles: File[];
  setAttachmentFiles: (files: File[]) => void;
}) {
  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_1fr]">
      <Card title="Signos vitales">
        <div className="border-b border-slate-100 px-4 py-3 text-xs font-semibold uppercase text-slate-500">{t('vistaCronologicaEditable')}</div>
        <VitalRow label="Estatura" value={vitals.heightM} unit="m" icon={<Activity className="h-4 w-4" />} onChange={(value) => updateVitals("heightM", value)} />
        <VitalRow label="Peso" value={vitals.weightKg} unit="kg" icon={<Activity className="h-4 w-4" />} onChange={(value) => updateVitals("weightKg", value)} />
        <VitalRow label="Masa Corporal" value={bmi} unit="kg/m2" icon={<Activity className="h-4 w-4" />} readOnly />
        <VitalRow label="Temperatura" value={vitals.temperatureC} unit="C" icon={<HeartPulse className="h-4 w-4" />} onChange={(value) => updateVitals("temperatureC", value)} />
        <VitalRow label="Frecuencia Respiratoria" value={vitals.respiratoryRate} unit="r/m" icon={<HeartPulse className="h-4 w-4" />} onChange={(value) => updateVitals("respiratoryRate", value)} />
        <VitalRow label="Sistolica" value={vitals.systolic} unit="mmHg" icon={<HeartPulse className="h-4 w-4" />} onChange={(value) => updateVitals("systolic", value)} />
        <VitalRow label="Diastolica" value={vitals.diastolic} unit="mmHg" icon={<HeartPulse className="h-4 w-4" />} onChange={(value) => updateVitals("diastolic", value)} />
        <VitalRow label="Frecuencia Cardiaca" value={vitals.heartRate} unit="bpm" icon={<HeartPulse className="h-4 w-4" />} onChange={(value) => updateVitals("heartRate", value)} />
        <VitalRow label="Porcentaje de Grasa Corporal" value={vitals.bodyFat} unit="%" icon={<Activity className="h-4 w-4" />} onChange={(value) => updateVitals("bodyFat", value)} />
        <VitalRow label="Masa Muscular" value={vitals.muscleMass} unit="kg" icon={<Activity className="h-4 w-4" />} onChange={(value) => updateVitals("muscleMass", value)} />
        <VitalRow label="Perimetro Cefalico" value={vitals.headCircumference} unit="cm" icon={<Activity className="h-4 w-4" />} onChange={(value) => updateVitals("headCircumference", value)} />
        <VitalRow label="Saturacion de Oxigeno" value={vitals.oxygenSaturation} unit="%" icon={<HeartPulse className="h-4 w-4" />} onChange={(value) => updateVitals("oxygenSaturation", value)} />
      </Card>
      <div className="grid gap-6">
        <Card title="Notas de padecimiento">
          <div className="grid gap-4 p-5">
            <Field label="Motivo de consulta"><Input value={complaint.chiefComplaint} onChange={(event) => updateComplaint("chiefComplaint", event.target.value)} placeholder="Ej. dolor abdominal, fiebre, control" /></Field>
            <Field label="Enfermedad actual"><TextArea value={complaint.currentIllness} onChange={(event) => updateComplaint("currentIllness", event.target.value)} placeholder="Inicio, duracion, sintomas asociados, tratamientos previos..." /></Field>
            <Field label="Nutricion"><TextArea value={complaint.nutrition} onChange={(event) => updateComplaint("nutrition", event.target.value)} placeholder="Dieta, apetito, hidratacion, habitos y restricciones." /></Field>
            <Field label="Notas internas de la consulta"><TextArea value={complaint.notes} onChange={(event) => updateComplaint("notes", event.target.value)} placeholder="Observaciones para el equipo clinico." /></Field>
          </div>
        </Card>
        <Card title="Resultados y formularios">
          <div className="grid gap-4 p-5">
            <div className="rounded-lg border border-dashed border-brand-300 bg-brand-50 p-8 text-center text-sm font-semibold text-brand-700">
              <Paperclip className="mx-auto mb-2 h-6 w-6" />
              {attachmentFiles.length ? `${attachmentFiles.length} archivo(s) listos para subir al terminar consulta` : "Adjuntar archivos, resultados o formularios"}
            </div>
            <Input type="file" multiple onChange={(event) => setAttachmentFiles(Array.from(event.target.files ?? []))} />
            {attachmentFiles.length > 0 && (
              <div className="grid gap-2">
                {attachmentFiles.map((file) => <div key={`${file.name}-${file.size}`} className="rounded border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600">{file.name}</div>)}
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}

function BodyMap({ title, stroke }: { title: string; stroke: string }) {
  return (
    <div className="grid place-items-center gap-3">
      <p className="text-xs font-semibold uppercase text-slate-500">{title}</p>
      <svg viewBox="0 0 160 360" className="h-[360px] w-full max-w-[180px]" fill="none" stroke={stroke} strokeWidth="2">
        <ellipse cx="80" cy="35" rx="25" ry="30" />
        <path d="M55 70 C45 95 42 125 45 155 L32 205 M105 70 C115 95 118 125 115 155 L128 205" />
        <path d="M52 88 C68 100 92 100 108 88 M55 165 C70 185 90 185 105 165" />
        <path d="M60 185 C58 230 58 270 50 330 M100 185 C102 230 102 270 110 330" />
        <path d="M45 155 C35 178 25 190 20 215 M115 155 C125 178 135 190 140 215" />
        <path d="M45 330 C38 342 48 350 60 340 M115 330 C122 342 112 350 100 340" />
        <circle cx="80" cy="150" r="2" />
      </svg>
    </div>
  );
}

function TopographicTab({ topography, updateTopography }: { topography: Record<string, string>; updateTopography: (key: string, value: string) => void }) {
  return (
    <Card title="Exploracion topografica">
      <div className="grid gap-6 p-5 xl:grid-cols-[1fr_520px]">
        <div className="grid gap-4">
          <Field label="Region / sistema">
            <select value={topography.region} onChange={(event) => updateTopography("region", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
              <option value="">{t('busqueOSeleccioneUnaRegion')}</option>
              {["Cabeza y cuello", "Torax", "Abdomen", "Columna", "Miembro superior", "Miembro inferior", "Piel y faneras"].map((item) => <option key={item}>{item}</option>)}
            </select>
          </Field>
          <Field label="Lateralidad"><Input value={topography.laterality} onChange={(event) => updateTopography("laterality", event.target.value)} placeholder="Derecha, izquierda, bilateral, central" /></Field>
          <Field label="Hallazgo topografico"><TextArea value={topography.finding} onChange={(event) => updateTopography("finding", event.target.value)} placeholder="Dolor, lesion, irradiacion, edema, cicatriz, masa, eritema..." /></Field>
        </div>
        <div className="grid grid-cols-2 gap-6 rounded-lg border border-slate-200 bg-white p-5">
          <BodyMap title="Anterior" stroke="#64748b" />
          <BodyMap title="Posterior" stroke="#64748b" />
        </div>
      </div>
    </Card>
  );
}

function PhysicalExamTab({ physicalExam, updatePhysicalExam }: { physicalExam: Record<string, string>; updatePhysicalExam: (key: string, value: string) => void }) {
  return (
    <Card title="Examen fisico">
      <div className="grid gap-4 p-5">
        <Field label="Subsistemas">
          <select value={physicalExam.subsystem} onChange={(event) => updatePhysicalExam("subsystem", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
            <option value="">{t('busqueOSeleccioneUnaOpcion')}</option>
            {["General", "Cabeza y cuello", "Cardiovascular", "Respiratorio", "Abdomen", "Neurologico", "Musculoesqueletico", "Piel"].map((item) => <option key={item}>{item}</option>)}
          </select>
        </Field>
        <Field label="Hallazgos"><TextArea value={physicalExam.findings} onChange={(event) => updatePhysicalExam("findings", event.target.value)} placeholder="Describir hallazgos positivos y negativos relevantes." /></Field>
      </div>
    </Card>
  );
}

function EditorToolbar() {
  return <div className="flex flex-wrap gap-2 border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-600">{["H", "B", "I", "-", "•", "1.", "☑", "↦", "↤", "▦", "🔗"].map((item) => <span key={item} className="rounded px-1.5 py-1 hover:bg-white">{item}</span>)}</div>;
}

function ClinicalMiniPanel({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-200">
      <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2 text-xs font-bold uppercase text-slate-600">{title}<span className="flex gap-3 text-brand-600">{action}</span></div>
      <div className="grid gap-3 p-3">{children}</div>
    </div>
  );
}

function DiagnosisTreatmentTab({ diagnosisPlan, updateDiagnosisPlan, saving, saveEncounter }: { diagnosisPlan: Record<string, string>; updateDiagnosisPlan: (key: string, value: string) => void; saving: boolean; saveEncounter: () => Promise<void> }) {
  const [searchMode, setSearchMode] = useState<"code" | "diagnosis">("code");
  const [codeQuery, setCodeQuery] = useState(diagnosisPlan.diagnosisCode || "");
  const [textQuery, setTextQuery] = useState(diagnosisPlan.diagnosisDescription || "");
  const [diagnosisOptions, setDiagnosisOptions] = useState<TerminologyRow[]>([]);
  const [searchState, setSearchState] = useState<"idle" | "loading" | "ready" | "starter" | "empty" | "error">("idle");
  const [searchMessage, setSearchMessage] = useState("Busque por codigo CIE-10 o por diagnostico y seleccione una opcion codificada.");
  const [templateMessage, setTemplateMessage] = useState("");
  const activeQuery = (searchMode === "code" ? codeQuery : textQuery).trim();

  const clearSelectedDiagnosis = () => {
    if (!diagnosisPlan.diagnosisCode && !diagnosisPlan.diagnosisDescription) return;
    updateDiagnosisPlan("diagnosisCode", "");
    updateDiagnosisPlan("diagnosisDescription", "");
    updateDiagnosisPlan("diagnosisSystem", "CIE-10");
    updateDiagnosisPlan("diagnosis", "");
  };

  const updateCodeQuery = (value: string) => {
    setCodeQuery(value);
    if (normalizeCieCode(value) !== normalizeCieCode(diagnosisPlan.diagnosisCode || "")) clearSelectedDiagnosis();
  };

  const updateTextQuery = (value: string) => {
    setTextQuery(value);
    if (normalizeSearchText(value) !== normalizeSearchText(diagnosisPlan.diagnosisDescription || "")) clearSelectedDiagnosis();
  };

  useEffect(() => {
    let active = true;
    if (activeQuery.length < 2) {
      setDiagnosisOptions([]);
      setSearchState("idle");
      setSearchMessage("Escriba al menos 2 caracteres para buscar en CIE-10.");
      return () => { active = false; };
    }

    const starterMatches = localCie10Matches(activeQuery, searchMode, 12);
    setDiagnosisOptions(starterMatches);
    setSearchState(starterMatches.length ? "starter" : "loading");
    setSearchMessage(starterMatches.length ? "Mostrando resultados iniciales mientras se consulta PostgreSQL..." : "Buscando en PostgreSQL CIE-10...");
    apiFetch(`/api/terminology/concepts/search?system=CIE-10&mode=${searchMode}&q=${encodeURIComponent(activeQuery)}&limit=12`)
      .then(async (response) => {
        if (!response.ok) throw new Error("No se pudo consultar el backend de terminologia.");
        return response.json();
      })
      .then((rows) => {
        if (!active || !Array.isArray(rows)) return;
        const mapped = rows.map(mapTerminologyRow).filter((row): row is TerminologyRow => Boolean(row));
        const merged = mergeTerminologyRows(mapped, starterMatches, 12);
        if (merged.length) {
          setDiagnosisOptions(merged);
          setSearchState("ready");
          setSearchMessage(mapped.length ? `${mapped.length} resultado(s) desde PostgreSQL. Seleccione un diagnostico para guardar.` : "PostgreSQL no devolvio resultados; se muestran coincidencias iniciales para no detener la atencion.");
          return;
        }
        setDiagnosisOptions([]);
        setSearchState("empty");
        setSearchMessage("Sin resultados. Revise el codigo/diagnostico o importe el catalogo CIE-10 completo desde Terminologia + CDSS.");
      })
      .catch((error) => {
        if (!active) return;
        setDiagnosisOptions(starterMatches);
        setSearchState(starterMatches.length ? "starter" : "error");
        setSearchMessage(starterMatches.length ? "No se pudo consultar PostgreSQL ahora; seleccione una coincidencia inicial o revise la URL del API." : error instanceof Error ? error.message : "No se pudo consultar CIE-10.");
      });
    return () => { active = false; };
  }, [activeQuery, searchMode]);

  const chooseDiagnosis = (diagnosis: TerminologyRow) => {
    updateDiagnosisPlan("diagnosisCode", diagnosis.code);
    updateDiagnosisPlan("diagnosisDescription", diagnosis.display);
    updateDiagnosisPlan("diagnosisSystem", diagnosis.system || "CIE-10");
    updateDiagnosisPlan("diagnosis", `${diagnosis.code} ${diagnosis.display}`);
    setCodeQuery(diagnosis.code);
    setTextQuery(diagnosis.display);
    setDiagnosisOptions([]);
    setSearchState("ready");
    setSearchMessage(`Seleccionado ${diagnosis.code}. Se guardara como diagnostico codificado.`);
  };

  const applyPrescriptionTemplate = () => {
    updateDiagnosisPlan("instructions", "Tomar medicacion segun indicacion. Acudir a emergencia si presenta signos de alarma o empeoramiento.");
    updateDiagnosisPlan("treatmentPlan", diagnosisPlan.treatmentPlan || "Control medico segun evolucion clinica.");
    setTemplateMessage("Plantilla de indicaciones insertada. Puede editarla libremente antes de guardar.");
  };

  const saveInstructionsAsTemplate = () => {
    const savedTemplates = JSON.parse(localStorage.getItem("delmatPrescriptionTemplates") || "[]") as string[];
    const template = diagnosisPlan.instructions.trim();
    if (!template) {
      setTemplateMessage("Escriba instrucciones medicas antes de guardarlas como plantilla.");
      return;
    }
    localStorage.setItem("delmatPrescriptionTemplates", JSON.stringify([...savedTemplates, template]));
    setTemplateMessage("Plantilla guardada localmente para reutilizarla en esta estacion.");
  };

  return (
    <div className="grid gap-6">
      <Card title="Diagnostico y tratamiento">
        <div className="grid gap-4 p-5">
          <Field label="Diagnosticos CIE-10">
            <div className="grid gap-3">
              <div className="inline-flex w-fit rounded-md border border-slate-200 bg-slate-50 p-1">
                <button type="button" onClick={() => setSearchMode("code")} className={cx("rounded px-3 py-2 text-sm font-semibold", searchMode === "code" ? "bg-brand-600 text-white shadow-sm" : "text-slate-600 hover:text-brand-700")}>{t('porCodigo')}</button>
                <button type="button" onClick={() => setSearchMode("diagnosis")} className={cx("rounded px-3 py-2 text-sm font-semibold", searchMode === "diagnosis" ? "bg-brand-600 text-white shadow-sm" : "text-slate-600 hover:text-brand-700")}>{t('porDiagnostico')}</button>
              </div>
              {searchMode === "code" ? (
                <Input value={codeQuery} onChange={(event) => updateCodeQuery(event.target.value)} placeholder="Ej.: M62.4, M624, J09" />
              ) : (
                <Input value={textQuery} onChange={(event) => updateTextQuery(event.target.value)} placeholder="Ej.: contractura, influenza, faringitis" />
              )}
              <p className={cx("text-sm", searchState === "error" ? "text-rose-600" : searchState === "starter" ? "text-amber-700" : "text-slate-500")}>{searchMessage}</p>
              {diagnosisOptions.length > 0 && (
                <div role="listbox" aria-label="Resultados CIE-10" className="max-h-72 overflow-y-auto rounded-md border border-slate-200 bg-white shadow-sm">
                  {diagnosisOptions.map((diagnosis) => (
                    <button key={`${diagnosis.system}-${diagnosis.code}`} role="option" type="button" onClick={() => chooseDiagnosis(diagnosis)} className="block w-full border-b border-slate-100 px-3 py-2 text-left text-sm last:border-b-0 hover:bg-brand-50">
                      <span className="font-bold text-brand-700">{diagnosis.code}</span> <span className="text-slate-700">{diagnosis.display}</span>
                      <span className="ml-2 text-xs text-slate-400">{diagnosis.source}</span>
                    </button>
                  ))}
                </div>
              )}
              <div className={cx("rounded-lg border p-3 text-sm", diagnosisPlan.diagnosisCode ? "border-emerald-200 bg-emerald-50 text-emerald-900" : "border-amber-200 bg-amber-50 text-amber-900")}>
                {diagnosisPlan.diagnosisCode ? (
                  <div className="grid gap-1">
                    <span className="font-bold">{diagnosisPlan.diagnosisSystem || "CIE-10"} {diagnosisPlan.diagnosisCode}</span>
                    <span>{diagnosisPlan.diagnosisDescription}</span>
                  </div>
                ) : "Debe seleccionar un diagnostico CIE-10 antes de guardar la consulta."}
              </div>
            </div>
          </Field>
          <Field label="Sustento clinico"><TextArea value={diagnosisPlan.diagnosisNotes || ""} onChange={(event) => updateDiagnosisPlan("diagnosisNotes", event.target.value)} placeholder="Impresion clinica, diferenciales y sustento del diagnostico seleccionado." /></Field>
          <div className="grid gap-4 xl:grid-cols-2">
            <ClinicalMiniPanel title="Solicitudes de laboratorio e imagenes">
              <Input value={diagnosisPlan.labs} onChange={(event) => updateDiagnosisPlan("labs", event.target.value)} placeholder="Estudios de laboratorio separados por coma" />
              <Input value={diagnosisPlan.imaging} onChange={(event) => updateDiagnosisPlan("imaging", event.target.value)} placeholder="Estudios de imagenologia" />
            </ClinicalMiniPanel>
            <ClinicalMiniPanel title="Procedimientos">
              <Input value={diagnosisPlan.procedures} onChange={(event) => updateDiagnosisPlan("procedures", event.target.value)} placeholder="Procedimientos" />
            </ClinicalMiniPanel>
          </div>
        </div>
      </Card>
      <Card title="Receta de medicamentos" action={<SecondaryButton icon={<Printer className="h-4 w-4" />} onClick={() => window.print()}>{t('imprimir')}</SecondaryButton>}>
        <div className="grid gap-4 p-5">
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Medicamento"><Input value={diagnosisPlan.medicationName} onChange={(event) => updateDiagnosisPlan("medicationName", event.target.value)} placeholder="Medicamentos" /></Field>
            <Field label="Dosis"><Input value={diagnosisPlan.medicationDose} onChange={(event) => updateDiagnosisPlan("medicationDose", event.target.value)} placeholder="500 mg" /></Field>
            <Field label="Frecuencia"><Input value={diagnosisPlan.medicationFrequency} onChange={(event) => updateDiagnosisPlan("medicationFrequency", event.target.value)} placeholder="Cada 8 horas" /></Field>
          </div>
          <div className="rounded-lg border border-slate-200">
            <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2 text-xs font-bold uppercase text-slate-600">{t('instruccionesMedicas')}<button type="button" onClick={applyPrescriptionTemplate} className="text-brand-600">{t('plantillas')}</button></div>
            <EditorToolbar />
            <TextArea className="min-h-32 rounded-none border-0 focus:ring-0" value={diagnosisPlan.instructions} onChange={(event) => updateDiagnosisPlan("instructions", event.target.value)} placeholder="Empieza a escribir..." />
            <div className="flex items-center justify-between border-t border-slate-100 px-3 py-2">
              <button type="button" onClick={saveInstructionsAsTemplate} className="text-xs font-bold uppercase text-brand-600">+ Agregar como plantilla</button>
              <SecondaryButton icon={<Save className="h-4 w-4" />} onClick={() => void saveEncounter()} disabled={saving}>{saving ? "Guardando..." : "Guardar"}</SecondaryButton>
            </div>
          </div>
          {templateMessage && <div className="rounded-lg border border-brand-100 bg-brand-50 p-3 text-sm text-brand-800">{templateMessage}</div>}
          <div className="rounded-lg border border-slate-200">
            <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2 text-xs font-bold uppercase text-slate-600">{t('planDeTratamiento')}</div>
            <EditorToolbar />
            <TextArea className="min-h-32 rounded-none border-0 focus:ring-0" value={diagnosisPlan.treatmentPlan} onChange={(event) => updateDiagnosisPlan("treatmentPlan", event.target.value)} placeholder="Empieza a escribir..." />
            <div className="flex justify-end border-t border-slate-100 px-3 py-2">
              <PrimaryButton icon={<Save className="h-4 w-4" />} onClick={() => void saveEncounter()} disabled={saving}>{saving ? "Guardando..." : "Guardar consulta"}</PrimaryButton>
            </div>
          </div>
        </div>
      </Card>
    </div>
  );
}

function ChargesTab({ diagnosisPlan, updateDiagnosisPlan }: { diagnosisPlan: Record<string, string>; updateDiagnosisPlan: (key: string, value: string) => void }) {
  return (
    <Card title="Cargos de la consulta">
      <div className="grid gap-4 p-5">
        <Field label="Buscar cargos"><Input value={diagnosisPlan.chargeService} onChange={(event) => updateDiagnosisPlan("chargeService", event.target.value)} placeholder="Consulta, procedimiento, laboratorio, paquete" /></Field>
        <Field label="Monto"><Input type="number" value={diagnosisPlan.chargeAmount} onChange={(event) => updateDiagnosisPlan("chargeAmount", event.target.value)} /></Field>
        <div className="rounded-lg border border-slate-200 p-4 text-sm text-slate-600">{t('losCargosSeDejanPreparadosPara')}</div>
      </div>
    </Card>
  );
}

function ScheduleView({
  appointments,
  patients,
  providers,
  saving,
  openPanel,
  onCreateAppointment,
  onSyncGoogle,
}: {
  appointments: Appointment[];
  patients: Patient[];
  providers: Provider[];
  saving: boolean;
  openPanel: (panel: PanelKey) => void;
  onCreateAppointment: (payload: PanelSubmitPayload) => Promise<void>;
  onSyncGoogle: (appointmentId?: number) => void;
}) {
  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
      <div className="grid gap-6">
        <PageHeader
          title="Agenda"
          subtitle="Vista semanal con citas presenciales, teleconsultas y estados operativos."
          action={<div className="flex flex-wrap gap-2"><SecondaryButton icon={<Calendar className="h-4 w-4" />} onClick={() => onSyncGoogle()}>{t('sincronizarGoogleCalendar')}</SecondaryButton><PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={() => openPanel("appointment")}>{t('nuevaCita')}</PrimaryButton></div>}
        />
        <Card>
          <div className="grid min-w-[900px] grid-cols-[90px_repeat(5,1fr)] overflow-x-auto text-sm">
            <div className="border-b border-slate-100 bg-slate-50 p-3 font-semibold text-slate-500">{t('hora')}</div>
            {["Lun 18", "Mar 19", "Mie 20", "Jue 21", "Vie 22"].map((day) => <div key={day} className="border-b border-l border-slate-100 bg-slate-50 p-3 font-semibold text-slate-700">{day}</div>)}
            {["08:00", "09:00", "10:00", "11:00", "12:00", "13:00"].map((hour) => (
              <ScheduleRow key={hour} hour={hour} appointments={appointments} onSyncGoogle={onSyncGoogle} />
            ))}
          </div>
        </Card>
      </div>
      <AppointmentPanel patients={patients} providers={providers} saving={saving} onSubmit={onCreateAppointment} />
    </div>
  );
}

function ScheduleRow({ hour, appointments, onSyncGoogle }: { hour: string; appointments: Appointment[]; onSyncGoogle: (appointmentId: number) => void }) {
  return (
    <>
      <div className="border-b border-slate-100 p-3 text-xs font-semibold text-slate-500">{hour}</div>
      {[0, 1, 2, 3, 4].map((dayIndex) => {
        const match = appointments.find((appointment) => appointment.time === hour && dayIndex === appointment.id % 5);
        return (
          <div key={`${hour}-${dayIndex}`} className="min-h-24 border-b border-l border-slate-100 p-2">
            {match && (
              <div className="rounded-lg border border-brand-100 bg-brand-50 p-3">
                <p className="font-semibold text-slate-900">{match.patient}</p>
                <p className="text-xs text-slate-500">{match.doctor}</p>
                <div className="mt-2 flex flex-wrap gap-1">
                  <Badge>{match.status}</Badge>
                  <Badge tone="bg-white text-brand-700">{match.type}</Badge>
                </div>
                <button type="button" onClick={() => onSyncGoogle(match.id)} className="mt-2 text-xs font-bold text-brand-700">{t('sincronizarGoogle')}</button>
              </div>
            )}
          </div>
        );
      })}
    </>
  );
}

function AppointmentPanel({ patients, providers, saving, onSubmit }: { patients: Patient[]; providers: Provider[]; saving: boolean; onSubmit: (payload: PanelSubmitPayload) => Promise<void> }) {
  return (
    <Card title="Nueva cita rapida">
      <div className="grid gap-4 p-5">
        <AppointmentForm patients={patients} providers={providers} saving={saving} onSubmit={onSubmit} compact />
      </div>
    </Card>
  );
}

function ConsultationsView({ openPanel, goTo, selectPatient }: { openPanel: (panel: PanelKey) => void; goTo: (view: ViewKey) => void; selectPatient: (id: number) => void }) {
  return (
    <div className="grid gap-6">
      <PageHeader title="Consultas" subtitle="Evoluciones, ordenes, recetas y estado de atencion." action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={() => openPanel("note")}>{t('nuevaEvolucion')}</PrimaryButton>} />
      <div className="grid gap-4">
        {[
          { name: "María Rodríguez", status: "Atendida", reason: "Dolor abdominal intermitente", plan: "Plan: ecografia abdominal y control", patientId: 1 },
          { name: "Carlos Mendoza", status: "En atencion", reason: "Deshidratacion moderada", plan: "Plan: hidratacion EV y observacion", patientId: 2 },
          { name: "Lucía Fernández", status: "Programada", reason: "Seguimiento dermatologico", plan: "Teleconsulta a las 11:00", patientId: 3 },
        ].map((item) => (
          <Card key={item.name} className="p-5">
            <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-bold text-slate-900">{item.name}</h3>
                  <Badge tone={item.status === "Atendida" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>{item.status}</Badge>
                </div>
                <p className="mt-1 text-sm text-slate-600">{item.reason}</p>
                <p className="text-sm text-slate-500">{item.plan}</p>
              </div>
              <SecondaryButton icon={<FileText className="h-4 w-4" />} onClick={() => { selectPatient(item.patientId); goTo("clinicalRecord" as ViewKey); }}>{t('abrir')}</SecondaryButton>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function ImagingAiView({ patients, providers, studies, currentUser, onReload, notify }: { patients: Patient[]; providers: Provider[]; studies: ImagingStudyRow[]; currentUser: CurrentUser | null; onReload: () => Promise<void>; notify: (notice: AppNotice) => void }) {
  const [selectedPatientId, setSelectedPatientId] = useState(String(patients[0]?.id ?? 1));
  const [selectedProviderId, setSelectedProviderId] = useState(String(currentUser?.id ?? providers[0]?.id ?? ""));
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [modality, setModality] = useState("DX");
  const [description, setDescription] = useState("Estudio de imagen");
  const [selectedStudyId, setSelectedStudyId] = useState<number | null>(studies[0]?.id ?? null);
  const [lastAnalysisId, setLastAnalysisId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const selectedStudy = studies.find((study) => study.id === selectedStudyId) ?? studies[0];
  const responsibleUserId = Number(selectedProviderId || currentUser?.id || providers[0]?.id || 0);

  useEffect(() => {
    if (selectedProviderId && providers.some((provider) => provider.id === selectedProviderId)) return;
    setSelectedProviderId(String(currentUser?.id ?? providers[0]?.id ?? ""));
  }, [currentUser?.id, providers, selectedProviderId]);

  const syncOrthanc = async () => {
    setBusy(true);
    try {
      const response = await apiFetch("/api/imaging/orthanc/sync", { method: "POST" });
      await requireOk(response, "No se pudo sincronizar Orthanc");
      const payload = await response.json();
      notify({ tone: "ok", message: `Orthanc sincronizado: ${Array.isArray(payload) ? payload.length : 0} estudio(s) actualizados.` });
      await onReload();
    } catch (error) {
      notify({ tone: "error", message: error instanceof Error ? error.message : "No se pudo sincronizar Orthanc." });
    } finally {
      setBusy(false);
    }
  };

  const uploadStudy = async () => {
    if (!selectedFile) {
      notify({ tone: "warn", message: "Seleccione un archivo DICOM, imagen o PDF antes de subir el estudio." });
      return;
    }
    if (!responsibleUserId) {
      notify({ tone: "warn", message: "Seleccione el profesional responsable antes de subir el estudio." });
      return;
    }
    setBusy(true);
    try {
      const body = new FormData();
      body.append("file", selectedFile);
      body.append("patient_id", selectedPatientId);
      body.append("uploaded_by_id", String(responsibleUserId));
      body.append("provider_id", String(responsibleUserId));
      body.append("modality", modality);
      body.append("study_description", description);
      const response = await apiFetch("/api/imaging/studies/upload", { method: "POST", body });
      if (!response.ok) throw new Error("No se pudo subir estudio");
      notify({ tone: "ok", message: "Estudio subido y registrado en /api/imaging/studies/upload." });
      setSelectedFile(null);
      await onReload();
    } catch {
      notify({ tone: "error", message: "No se pudo subir el estudio. Revise backend, permisos y tipo de archivo permitido." });
    } finally {
      setBusy(false);
    }
  };

  const analyzeStudy = async () => {
    if (!selectedStudy) {
      notify({ tone: "warn", message: "No hay estudio seleccionado para analizar." });
      return;
    }
    if (!responsibleUserId) {
      notify({ tone: "warn", message: "Seleccione el profesional responsable antes de analizar." });
      return;
    }
    setBusy(true);
    try {
      const response = await apiFetch(`/api/imaging/studies/${selectedStudy.id}/analyze`, {
        method: "POST",
        body: JSON.stringify({
          requested_by_id: responsibleUserId,
          prompt: "Generar preinforme radiologico no validado usando solo metadata desidentificada.",
          model_name: "MedGemma",
          model_version: "configured-endpoint",
        }),
      });
      await requireOk(response, "No se pudo analizar estudio");
      const analysis = await response.json();
      setLastAnalysisId(Number(analysis.id));
      const safeMode = analysis.status === "borrador" && String(analysis.result_text ?? "").toLowerCase().includes("requiere configurar");
      notify({ tone: safeMode ? "warn" : "ok", message: "Preinforme IA no validado creado. Requiere revision y firma medica manual." });
      await onReload();
    } catch (error) {
      notify({ tone: "error", message: error instanceof Error ? error.message : "Analisis IA no disponible. Configure MEDGEMMA_ENDPOINT o AI Gateway en Integraciones." });
    } finally {
      setBusy(false);
    }
  };

  const reviewLastAnalysis = async () => {
    if (!lastAnalysisId) {
      notify({ tone: "warn", message: "Primero ejecute un analisis IA para generar un borrador revisable." });
      return;
    }
    if (!responsibleUserId) {
      notify({ tone: "warn", message: "Seleccione el profesional que revisa el borrador IA." });
      return;
    }
    setBusy(true);
    try {
      const response = await apiFetch(`/api/imaging/ai-analyses/${lastAnalysisId}/review`, {
        method: "POST",
        body: JSON.stringify({
          reviewed_by_id: responsibleUserId,
          status: "aceptado",
          physician_notes: "Borrador IA aceptado como preinforme revisado; no equivale a firma automatica.",
        }),
      });
      await requireOk(response, "No se pudo revisar el borrador IA");
      notify({ tone: "ok", message: "Borrador IA revisado. La firma medica final sigue siendo manual." });
      await onReload();
    } catch (error) {
      notify({ tone: "error", message: error instanceof Error ? error.message : "No se pudo revisar el borrador IA." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-6">
      <PageHeader
        title="Imágenes médicas + IA"
        subtitle="Orthanc/DICOM, visor clínico y preinforme MedGemma siempre sujeto a revisión humana."
        action={<SecondaryButton icon={<ShieldCheck className="h-4 w-4" />} onClick={() => void syncOrthanc()} disabled={busy}>{t('sincronizarOrthanc')}</SecondaryButton>}
      />

      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">{t('resultadoPreliminarGeneradoPor')}</div>

      <Card title="Carga manual garantizada">
        <div className="grid gap-4 p-5 md:grid-cols-[1fr_1fr_120px_1fr_180px] md:items-end">
          <Field label="Paciente">


            <select value={selectedPatientId} onChange={(event) => setSelectedPatientId(event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
              {patients.map((patient) => <option key={patient.id} value={patient.id}>{patient.name}</option>)}
            </select>
          </Field>
          <Field label="Profesional">
            <select value={selectedProviderId} onChange={(event) => setSelectedProviderId(event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
              {providers.map((provider) => <option key={provider.id} value={provider.id}>{provider.name} - {provider.specialty}</option>)}
            </select>
          </Field>
          <Field label="Modalidad"><Input value={modality} onChange={(event) => setModality(event.target.value)} placeholder="DX, CT, MR" /></Field>
          <Field label="Archivo medico"><Input type="file" onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)} /></Field>
          <PrimaryButton icon={<Upload className="h-4 w-4" />} onClick={() => void uploadStudy()} disabled={busy}>{busy ? "Procesando..." : "Subir imagen"}</PrimaryButton>
          <div className="md:col-span-4">
            <Field label="Descripcion"><Input value={description} onChange={(event) => setDescription(event.target.value)} /></Field>
          </div>
        </div>
        <div className="border-t border-slate-100 px-5 py-3 text-sm text-slate-600">{t('aceptaDicomJpgPngPdfYTiffSiOrt')}</div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <Card title="Estudios DICOM vinculados">


          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>{["Orden", "Paciente", "Modalidad", "Descripción", "Orthanc", "IA", "Estado"].map((header) => <th key={header} className="px-5 py-3 font-semibold">{header}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {studies.map((study) => (
                  <tr key={study.id} className={cx("cursor-pointer hover:bg-slate-50", selectedStudy?.id === study.id && "bg-brand-50/60")} onClick={() => setSelectedStudyId(study.id)}>
                    <td className="px-5 py-4 font-semibold text-slate-900">{study.order}</td>
                    <td className="px-5 py-4 text-slate-700">{study.patient}</td>
                    <td className="px-5 py-4"><Badge tone="bg-brand-50 text-brand-700">{study.modality}</Badge></td>
                    <td className="px-5 py-4 text-slate-600">{study.description}</td>
                    <td className="px-5 py-4 text-slate-600">{study.orthancId}</td>
                    <td className="px-5 py-4"><Badge>{study.aiStatus}</Badge></td>
                    <td className="px-5 py-4"><Badge>{study.status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Visor y preinforme">
          <div className="grid gap-4 p-5">
            <div className="grid min-h-64 place-items-center rounded-lg border border-slate-200 bg-slate-950 text-center text-white">
              <div>
                <Activity className="mx-auto h-10 w-10 text-brand-100" />
                <p className="mt-3 font-semibold">{t('visorOrthancDicomweb')}</p>
                <p className="mt-1 text-sm text-slate-300">{selectedStudy?.studyUid || "StudyInstanceUID pendiente"}</p>
              </div>
            </div>
            <div className="grid gap-2 rounded-lg border border-slate-200 p-4 text-sm">
              <p className="font-semibold text-slate-900">{t('preinformeIaNoValidado')}</p>
              <p className="text-slate-600">{t('elAnlisisRequiereMedgemmaendpo')}</p>
              <div className="flex flex-wrap gap-2">
                <PrimaryButton icon={<Activity className="h-4 w-4" />} onClick={() => void analyzeStudy()} disabled={busy || !selectedStudy}>{busy ? "Procesando..." : "Analizar con IA"}</PrimaryButton>
                <SecondaryButton icon={<CheckCircle2 className="h-4 w-4" />} onClick={() => void reviewLastAnalysis()} disabled={busy || !lastAnalysisId}>{t('aceptarBorrador')}</SecondaryButton>
                <SecondaryButton icon={<FileText className="h-4 w-4" />} onClick={() => window.print()}>{t('imprimirInforme')}</SecondaryButton>
              </div>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

function TelemedicineView() {
  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
      <Card className="min-h-[620px] overflow-hidden bg-slate-950">
        <div className="flex h-full min-h-[620px] flex-col">
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-3 text-white">
            <div>
              <p className="text-sm font-semibold">{t('salaVirtualLucaFernndez')}</p>
              <p className="text-xs text-slate-400">{t('consentimientoFirmadoEnlaceUni')}</p>
            </div>
            <Badge tone="bg-rose-500/20 text-rose-100">00:15:32</Badge>
          </div>
          <div className="flex flex-1 items-center justify-center bg-slate-900">
            <div className="flex h-32 w-32 items-center justify-center rounded-full bg-slate-800 text-4xl font-bold text-slate-400">LF</div>
          </div>
          <div className="flex h-20 items-center justify-center gap-3 border-t border-white/10 bg-slate-950">
            <HeaderAction label="Camara" icon={<Video className="h-4 w-4" />} />
            <HeaderAction label="Chat" icon={<MessageCircle className="h-4 w-4" />} />
            <button className="flex h-11 w-20 items-center justify-center rounded-md bg-rose-600 text-white transition hover:bg-rose-700">{t('salir')}</button>
          </div>
        </div>
      </Card>
      <div className="grid gap-6">
        <Card title="Chat medico-paciente">
          <div className="grid gap-3 p-4">
            <div className="rounded-lg bg-slate-100 p-3 text-sm text-slate-700">{t('pacienteAdjunteFotosDeLaLesion')}</div>
            <div className="rounded-lg bg-brand-50 p-3 text-sm text-brand-800">{t('medicoRevisadasContinuamosConE')}</div>
            <Input placeholder="Escribir mensaje" />
          </div>
        </Card>
        <Card title="Nota vinculada">
          <div className="grid gap-4 p-4">
            <TextArea placeholder="Indicaciones postconsulta" />
            <PrimaryButton icon={<Download className="h-4 w-4" />} onClick={() => window.print()}>{t('imprimirPdf')}</PrimaryButton>
          </div>
        </Card>
      </div>
    </div>
  );
}

function BillingView({ invoices, patientLookup, onCreateDraft }: { invoices: RawRecord[]; patientLookup: Map<number, Patient>; onCreateDraft: () => void }) {
  const totalRevenue = invoices.reduce((sum, invoice) => sum + Number(invoice.total ?? 0), 0);
  const pendingRevenue = invoices.reduce((sum, invoice) => sum + Number(invoice.balance ?? 0), 0);
  const averageTicket = invoices.length ? totalRevenue / invoices.length : 0;
  const invoiceRowsForTable = invoices.map((invoice) => {
    const firstItem = Array.isArray(invoice.line_items) && invoice.line_items[0] ? invoice.line_items[0] : {};
    return [
      String(invoice.number ?? `Factura #${invoice.id}`),
      patientLookup.get(Number(invoice.patient_id))?.name ?? `Paciente #${invoice.patient_id}`,
      String(firstItem.name ?? firstItem.description ?? "Sin conceptos"),
      formatCurrency(invoice.total),
      String(invoice.status ?? "pendiente"),
    ];
  });
  return (
    <div className="grid gap-6">
      <PageHeader title="Facturacion" subtitle="Boletas, facturas, deuda pendiente y comprobantes electronicos." action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={onCreateDraft}>{t('nuevaFactura')}</PrimaryButton>} />
      <div className="grid gap-4 md:grid-cols-3">
        <StatCard label="Ingresos facturados" value={formatCurrency(totalRevenue)} trend={`${invoices.length} comprobantes`} accent="bg-emerald-50 text-emerald-700" icon={<DollarSign className="h-5 w-5" />} />
        <StatCard label="Pendiente" value={formatCurrency(pendingRevenue)} trend="Saldo por cobrar" accent="bg-amber-50 text-amber-700" icon={<FileText className="h-5 w-5" />} />
        <StatCard label="Ticket promedio" value={formatCurrency(averageTicket)} trend="Promedio real" accent="bg-brand-50 text-brand-700" icon={<BarChart3 className="h-5 w-5" />} />
      </div>
      <TableCard title="Ultimos comprobantes" headers={["Numero", "Paciente", "Concepto", "Total", "Estado"]} rows={invoiceRowsForTable.length ? invoiceRowsForTable : [["Sin facturas", "Cree una factura", "Pendiente", formatCurrency(0), "pendiente"]]} />
    </div>
  );
}

function ProductsView({ products, openPanel }: { products: Product[]; openPanel: (panel: PanelKey) => void }) {
  return (
    <div className="grid gap-6">
      <PageHeader title="Productos y servicios" subtitle="Precios, SKU, inventario por sede y estado activo." action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={() => openPanel("product")}>{t('nuevoItem')}</PrimaryButton>} />
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>{["SKU", "Nombre", "Categoria", "Sucursal", "Inventario", "Precio", "Estado"].map((head) => <th key={head} className="px-5 py-3 font-semibold">{head}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.map((product) => (
                <tr key={product.sku} className="hover:bg-slate-50">
                  <td className="px-5 py-4 font-semibold text-slate-700">{product.sku}</td>
                  <td className="px-5 py-4 text-slate-900">{product.name}</td>
                  <td className="px-5 py-4 text-slate-600">{product.category}</td>
                  <td className="px-5 py-4 text-slate-600">{product.branch}</td>
                  <td className="px-5 py-4 text-slate-600">{product.stock}</td>
                  <td className="px-5 py-4 font-semibold text-slate-900">{product.price}</td>
                  <td className="px-5 py-4"><Badge>{product.status}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function CashView({
  payments,
  sessions,
  patientLookup,
  onRegisterPayment,
  onCreateSession,
  onPrintTicket,
}: {
  payments: RawRecord[];
  sessions: RawRecord[];
  patientLookup: Map<number, Patient>;
  onRegisterPayment: () => void;
  onCreateSession: () => void;
  onPrintTicket: () => void;
}) {
  const byMethod = (method: string) => payments.filter((payment) => String(payment.method ?? "").toLowerCase() === method).reduce((sum, payment) => sum + Number(payment.amount ?? 0), 0);
  const latestSession = sessions[0];
  const paymentRowsForTable = payments.map((payment) => [
    timeLabel(payment.paid_at),
    patientLookup.get(Number(payment.patient_id))?.name ?? `Paciente #${payment.patient_id}`,
    String(payment.method ?? "sin metodo"),
    formatCurrency(payment.amount),
    String(payment.reference ?? `PAY-${payment.id}`),
  ]);

  return (
    <div className="grid gap-6">
      <PageHeader title="Caja y pagos" subtitle="Cobros, metodos de pago, cierre de caja, deuda pendiente y ticketera ESC/POS." action={<PrimaryButton icon={<CreditCard className="h-4 w-4" />} onClick={onRegisterPayment}>{t('registrarPago')}</PrimaryButton>} />
      <div className="grid gap-4 md:grid-cols-4">
        <StatCard label="Efectivo" value={formatCurrency(byMethod("efectivo"))} trend={`${payments.length} pagos`} accent="bg-emerald-50 text-emerald-700" icon={<DollarSign className="h-5 w-5" />} />
        <StatCard label="Tarjeta" value={formatCurrency(byMethod("tarjeta"))} trend="POS/pasarela" accent="bg-brand-50 text-brand-700" icon={<CreditCard className="h-5 w-5" />} />
        <StatCard label="Transferencia" value={formatCurrency(byMethod("transferencia"))} trend="Banco/Yape" accent="bg-cyan-50 text-cyan-700" icon={<Building2 className="h-5 w-5" />} />
        <StatCard label="Sesiones" value={formatCount(sessions.length)} trend={latestSession?.status ?? "sin turno"} accent="bg-amber-50 text-amber-700" icon={<AlertTriangle className="h-5 w-5" />} />
      </div>
      <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
        <TableCard title="Movimientos de caja" headers={["Hora", "Paciente", "Metodo", "Monto", "Referencia"]} rows={paymentRowsForTable.length ? paymentRowsForTable : [["Sin pagos", "Registre pago desde factura", "pendiente", formatCurrency(0), "-"]]} />
        <Card title="Turno y ticketera ESC/POS">
          <div className="grid gap-3 p-4 text-sm">
            <InfoRow label="Sesion" value={latestSession ? `Caja #${latestSession.id} · ${latestSession.status}` : "Sin sesion"} />
            <InfoRow label="Apertura" value={formatCurrency(latestSession?.opening_amount)} />
            <InfoRow label="Esperado" value={formatCurrency(latestSession?.expected_amount)} />
            <InfoRow label="Ticketera" value="ESC/POS preparada" />
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p className="font-semibold text-slate-900">{t('ticketDesdeBackend')}</p>
              <p className="mt-1 text-slate-600">{t('pacienteServicioMedicoMontoMet')}</p>
            </div>
            <div className="flex gap-2">
              <SecondaryButton icon={<Ticket className="h-4 w-4" />} onClick={onPrintTicket}>{t('imprimirTicket')}</SecondaryButton>
              <PrimaryButton icon={<CheckCircle2 className="h-4 w-4" />} onClick={onCreateSession}>{t('abrirTurno')}</PrimaryButton>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

function CRMView({ leads, onCreateLead }: { leads: RawRecord[]; onCreateLead: () => void }) {
  const columns = ["nuevo", "contactado", "agendado", "recontactar"].map((status) => ({
    title: status,
    rows: leads.filter((lead) => String(lead.status ?? "nuevo").toLowerCase() === status),
  }));
  return (
    <div className="grid gap-6">
      <PageHeader title="CRM y leads" subtitle="Canales, embudo de conversion y seguimiento comercial." action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={onCreateLead}>{t('nuevoLead')}</PrimaryButton>} />
      <div className="grid gap-4 overflow-x-auto xl:grid-cols-4">
        {columns.map((column) => (
          <Card key={column.title} title={`${column.title} (${column.rows.length})`}>
            <div className="grid min-h-80 gap-3 bg-slate-50 p-3">
              {(column.rows.length ? column.rows : [{ id: `${column.title}-empty`, full_name: "Sin leads", acquisition_channel: "pendiente", notes: "Cree un lead para este estado" }]).map((row) => (
                <div key={row.id} className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                  <p className="font-semibold text-slate-900">{row.full_name}</p>
                  <p className="mt-1 text-sm text-slate-500">{t('canal')}{row.acquisition_channel ?? "otro"} · {row.notes ?? "Sin notas"}</p>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function MarketingView({ campaigns, messages, onCreateCampaign }: { campaigns: RawRecord[]; messages: RawRecord[]; onCreateCampaign: () => void }) {
  const messageRowsForTable = messages.map((message) => [
    String(message.subject ?? message.campaign_id ?? "Mensaje"),
    String(message.channel ?? "canal"),
    String(message.recipient ?? "sin destinatario"),
    String(message.status ?? "pendiente"),
    message.sent_at ? dateLabel(message.sent_at) : "sin envio",
  ]);
  return (
    <div className="grid gap-6">
      <PageHeader title="Marketing y mensajes" subtitle="Segmentos, recordatorios, cumpleanos y campanas." action={<PrimaryButton icon={<Mail className="h-4 w-4" />} onClick={onCreateCampaign}>{t('nuevaCampana')}</PrimaryButton>} />
      <div className="grid gap-6 xl:grid-cols-[0.8fr_1.2fr]">
        <Card title="Segmentos activos">
          <SimpleList rows={campaigns.length ? campaigns.map((campaign) => `${campaign.name} · ${campaign.channel} · ${campaign.status}`) : ["Sin campanas: cree una campana borrador y configure canal real antes de enviar"]} />
        </Card>
        <TableCard title="Mensajes" headers={["Campana", "Canal", "Destinatario", "Estado", "Fecha"]} rows={messageRowsForTable.length ? messageRowsForTable : [["Sin mensajes", "configuration_required", "Configure SMTP/WhatsApp", "pendiente", "-"]]} />
      </div>
    </div>
  );
}

function HospitalizationView({ admissions, patientLookup, onCreateAdmission }: { admissions: RawRecord[]; patientLookup: Map<number, Patient>; onCreateAdmission: () => void }) {
  const admissionRowsForTable = admissions.map((admission) => [
    patientLookup.get(Number(admission.patient_id))?.name ?? `Paciente #${admission.patient_id}`,
    String(admission.service ?? "Servicio"),
    admission.bed_id ? `Cama #${admission.bed_id}` : "Sin cama",
    admission.attending_physician_id ? `Medico #${admission.attending_physician_id}` : "Sin medico",
    String(admission.status ?? "admitido"),
  ]);
  return (
    <div className="grid gap-6">
      <PageHeader title="Hospitalizacion" subtitle="Admisiones, evolucion diaria, ordenes, enfermeria y alta." action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={onCreateAdmission}>{t('nuevaAdmision')}</PrimaryButton>} />
      <div className="grid gap-4 md:grid-cols-4">
        <StatCard label="Admitidos" value={formatCount(admissions.length)} trend="Ingresos activos" accent="bg-brand-50 text-brand-700" icon={<ClipboardList className="h-5 w-5" />} />
        <StatCard label="Estancia media" value="Configurable" trend="Se calcula con fechas de admision/alta" accent="bg-emerald-50 text-emerald-700" icon={<BarChart3 className="h-5 w-5" />} />
        <StatCard label="Ordenes activas" value="Ver ordenes" trend="/api/medical-orders" accent="bg-amber-50 text-amber-700" icon={<FileText className="h-5 w-5" />} />
        <StatCard label="Altas previstas" value="Alta medica" trend="/api/discharge-summaries" accent="bg-cyan-50 text-cyan-700" icon={<CheckCircle2 className="h-5 w-5" />} />
      </div>
      <TableCard title="Admisiones activas" headers={["Paciente", "Servicio", "Cama", "Medico", "Estado"]} rows={admissionRowsForTable.length ? admissionRowsForTable : [["Sin admisiones", "Cree una admision", "pendiente", "pendiente", "pendiente"]]} />
    </div>
  );
}

function BedsView({ beds }: { beds: BedRow[] }) {
  return (
    <div className="grid gap-6">
      <PageHeader title="Camas y habitaciones" subtitle="Mapa de ocupacion por piso, servicio y estado de cama." action={<SecondaryButton icon={<Download className="h-4 w-4" />}>{t('reporteOcupacion')}</SecondaryButton>} />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
        {beds.map((bed) => (
          <Card key={bed.code} className="overflow-hidden">
            <div className={cx("border-b px-4 py-3", bed.status === "ocupada" ? "bg-rose-50 border-rose-100" : bed.status === "libre" ? "bg-emerald-50 border-emerald-100" : "bg-slate-50 border-slate-100")}>
              <div className="flex items-center justify-between gap-2">
                <p className="font-bold text-slate-900">{t('cama')}{bed.code}</p>
                <Badge>{bed.status}</Badge>
              </div>
            </div>
            <div className="grid gap-2 p-4 text-sm text-slate-600">
              <p className="font-semibold text-slate-800">{bed.room}</p>
              <p>{bed.floor} · {bed.service}</p>
              <p>{bed.patient ?? "Sin paciente asignado"}</p>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function ReportsView({ onExport }: { onExport: () => void }) {
  return (
    <div className="grid gap-6">
      <PageHeader title="Reportes" subtitle="Descargas por periodo, sede, profesional, especialidad y servicio." action={<PrimaryButton icon={<Download className="h-4 w-4" />} onClick={onExport}>{t('exportarCsv')}</PrimaryButton>} />
      <div className="grid gap-4 md:grid-cols-3">
        {["Ingresos por profesional", "Citas por estado", "Diagnosticos frecuentes", "Productividad por sede", "Inventario valorizado", "Auditoria clinica"].map((report) => (
          <Card key={report} className="p-5">
            <div className="flex items-center justify-between">
              <p className="font-semibold text-slate-900">{report}</p>
              <Download className="h-4 w-4 text-brand-700" />
            </div>
            <p className="mt-2 text-sm text-slate-500">{t('csvExcelYPdf')}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}

function AnalyticsView({ overview }: { overview: DashboardOverview | null }) {
  const diagnosisData = (overview?.frequent_diagnoses ?? []).map((item) => [item.code, item.count] as [string, number]);
  const revenueData = (overview?.revenue_by_branch ?? []).map((item) => [item.branch, Number(item.amount ?? 0)] as [string, number]);
  return (
    <div className="grid gap-6">
      <PageHeader title="Analitica avanzada" subtitle="Filtros clinicos y administrativos preparados para modelos predictivos." action={<SecondaryButton icon={<BarChart3 className="h-4 w-4" />}>{t('filtros')}</SecondaryButton>} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Diagnosticos frecuentes">
          {diagnosisData.length ? <ChartBars data={diagnosisData} /> : <SimpleList rows={["Sin diagnosticos registrados"]} />}
        </Card>
        <Card title="Ingresos por sede">
          {revenueData.length ? <ChartBars data={revenueData} /> : <SimpleList rows={["Sin ingresos registrados"]} />}
        </Card>
      </div>
    </div>
  );
}

function ClinicalTemplatesView({ templates, onCreateTemplate }: { templates: ClinicalTemplateRow[]; onCreateTemplate: () => void }) {
  return (
    <div className="grid gap-6">
      <PageHeader title="Plantillas clínicas" subtitle="Formatos por especialidad compatibles con esquemas JSON tipo OpenMRS Form Engine." action={<PrimaryButton icon={<Plus className="h-4 w-4" />} onClick={onCreateTemplate}>{t('nuevaPlantilla')}</PrimaryButton>} />
      <div className="grid gap-4 xl:grid-cols-2">
        {(templates.length ? templates : clinicalTemplates).map((template) => (
          <Card key={template.code} className="p-5">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">{template.renderer}</p>
                <h3 className="mt-1 text-lg font-bold text-slate-900">{template.specialty}</h3>
                <p className="mt-1 text-sm text-slate-500">{template.code}</p>
              </div>
              <Badge tone={template.active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}>{template.active ? "Activo" : "Inactivo"}</Badge>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {template.sections.map((section) => (
                <Badge key={section} tone="bg-slate-100 text-slate-700">{section}</Badge>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function TerminologyCdssView() {
  const [query, setQuery] = useState("M62.4");
  const [mode, setMode] = useState<"code" | "diagnosis">("code");
  const [rows, setRows] = useState<TerminologyRow[]>(terminologyRows);
  const [status, setStatus] = useState("Catalogo local inicial; busqueda consulta /api/terminology/concepts/search.");
  const [catalogUrl, setCatalogUrl] = useState(DEFAULT_CIE10_IMPORT_URL);
  const [importingUrl, setImportingUrl] = useState(false);
  const [safetyStatus, setSafetyStatus] = useState("Prueba lista: paciente demo con alergia a penicilina + amoxicilina.");

  const searchTerminology = async () => {
    const localMatches = localCie10Matches(query, mode, 20);
    setRows(localMatches.length ? localMatches : terminologyRows);
    setStatus(localMatches.length ? "Coincidencias iniciales cargadas; consultando PostgreSQL..." : "Consultando PostgreSQL...");
    try {
      const response = await apiFetch(`/api/terminology/concepts/search?system=CIE-10&mode=${mode}&q=${encodeURIComponent(query)}&limit=20`);
      await requireOk(response, "No se pudo buscar CIE-10");
      const payload = await response.json();
      const mapped = Array.isArray(payload) ? payload.map(mapTerminologyRow).filter((row): row is TerminologyRow => Boolean(row)) : [];
      const merged = mergeTerminologyRows(mapped, localMatches, 20);
      setRows(merged.length ? merged : terminologyRows);
      setStatus(merged.length ? `Resultados CIE-10 para "${query}" (${mapped.length} desde PostgreSQL).` : "Sin resultados. Actualice el catalogo o importe CSV.");
    } catch (error) {
      setStatus(localMatches.length ? "No se pudo consultar PostgreSQL; se muestran coincidencias iniciales." : error instanceof Error ? error.message : "No se pudo consultar terminologia.");
    }
  };

  const importCsv = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    body.append("system", "CIE-10");
    body.append("organization_id", "1");
    try {
      const response = await apiFetch("/api/terminology/concepts/import-csv", { method: "POST", body });
      await requireOk(response, "No se pudo importar CSV CIE-10");
      const payload = await response.json();
      setStatus(`CSV importado: ${payload.created} creados, ${payload.updated} actualizados, ${payload.skipped} omitidos.`);
      await searchTerminology();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "No se pudo importar CSV.");
    }
  };

  const importFromUrl = async () => {
    setImportingUrl(true);
    try {
      const response = await apiFetch("/api/terminology/concepts/import-url", {
        method: "POST",
        body: JSON.stringify({ system: "CIE-10", organization_id: 1, url: catalogUrl.trim() || undefined }),
      });
      await requireOk(response, "No se pudo importar CIE-10 desde URL");
      const payload = await response.json();
      setStatus(`CIE-10 actualizado: ${payload.created} creados, ${payload.updated} actualizados, ${payload.skipped} omitidos. Fuente: ${payload.url || payload.source || "backend"}`);
      await searchTerminology();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "No se pudo actualizar CIE-10 desde URL.");
    } finally {
      setImportingUrl(false);
    }
  };

  const validateSafety = async () => {
    try {
      const response = await apiFetch("/api/cdss/evaluate-prescription", {
        method: "POST",
        body: JSON.stringify({ patient_id: 1, medication_name: "Amoxicilina 500 mg", ingredient: "amoxicilina" }),
      });
      await requireOk(response, "No se pudo validar receta");
      const payload = await response.json();
      setSafetyStatus(payload.allowed === false ? `Alerta activa: ${payload.alerts?.[0]?.message ?? "requiere revision clinica."}` : "Receta permitida sin alertas criticas.");
    } catch (error) {
      setSafetyStatus(error instanceof Error ? error.message : "No se pudo validar seguridad de receta.");
    }
  };

  return (
    <div className="grid gap-6">
      <PageHeader title="Terminologia + CDSS" subtitle="CIE-10, SNOMED CT, RxNorm/OpenFDA y alertas clinicas antes de firmar recetas." action={<div className="flex flex-wrap gap-2"><SecondaryButton icon={<Search className="h-4 w-4" />} onClick={() => void searchTerminology()}>{t('buscarCie10')}</SecondaryButton><SecondaryButton icon={<Download className="h-4 w-4" />} onClick={() => void importFromUrl()} disabled={importingUrl}>{importingUrl ? "Actualizando..." : "Importar/Actualizar CIE-10"}</SecondaryButton><label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-md border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"><Upload className="h-4 w-4" />Importar CSV<input type="file" accept=".csv,text/csv" className="sr-only" onChange={importCsv} /></label></div>} />
      <Card className="p-4">
        <div className="mb-3 inline-flex w-fit rounded-md border border-slate-200 bg-slate-50 p-1">
          <button type="button" onClick={() => setMode("code")} className={cx("rounded px-3 py-2 text-sm font-semibold", mode === "code" ? "bg-brand-600 text-white shadow-sm" : "text-slate-600 hover:text-brand-700")}>{t('porCodigo')}</button>
          <button type="button" onClick={() => setMode("diagnosis")} className={cx("rounded px-3 py-2 text-sm font-semibold", mode === "diagnosis" ? "bg-brand-600 text-white shadow-sm" : "text-slate-600 hover:text-brand-700")}>{t('porDiagnostico')}</button>
        </div>
        <div className="grid gap-3 md:grid-cols-[1fr_auto]">
          <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={mode === "code" ? "Buscar por codigo: M62.4, M624, J09, J029" : "Buscar por diagnostico: contractura, gripe, faringitis"} />
          <PrimaryButton icon={<Search className="h-4 w-4" />} onClick={() => void searchTerminology()}>{t('buscar')}</PrimaryButton>
        </div>
        <div className="mt-3 grid gap-2">
          <label className="text-xs font-bold uppercase text-slate-500">{t('fuenteCsvCie10ParaActualizarCa')}</label>
          <Input value={catalogUrl} onChange={(event) => setCatalogUrl(event.target.value)} placeholder="https://raw.githubusercontent.com/.../cie10.csv" />
        </div>
        <p className="mt-2 text-sm text-slate-500">{status}</p>
      </Card>
      <div className="grid gap-4 md:grid-cols-3">
        <StatCard label="Resultados CIE-10" value={String(rows.filter((row) => row.system === "CIE-10").length)} trend="autocompletado DX" accent="bg-brand-50 text-brand-700" icon={<FileText className="h-5 w-5" />} />
        <StatCard label="Medicamentos" value="3" trend="Catalogo RxNorm/OpenFDA" accent="bg-cyan-50 text-cyan-700" icon={<Package className="h-5 w-5" />} />
        <StatCard label="Alertas CDSS" value="1 alta" trend="penicilina/amoxicilina" accent="bg-rose-50 text-rose-700" icon={<ShieldCheck className="h-5 w-5" />} />
      </div>
      <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
        <TableCard title="Catalogos sincronizados" headers={["Sistema", "Codigo", "Descripcion", "Fuente", "Estado"]} rows={rows.map((row) => [row.system, row.code, row.display, row.source, <Badge key={row.code}>{row.status}</Badge>])} />
        <Card title="Prueba de seguridad">
          <div className="grid gap-3 p-4 text-sm">
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-rose-800">
              <p className="font-semibold">{t('alergiaMedicamentosa')}</p>
              <p className="mt-1">{t('mariaRodriguezRegistraAlergiaA')}</p>
            </div>
            <InfoRow label="Endpoint" value="/api/cdss/evaluate-prescription" />
            <InfoRow label="Accion" value="warn_require_justification" />
            <div className="rounded-lg border border-slate-200 bg-white p-3 text-slate-700">{safetyStatus}</div>
            <PrimaryButton icon={<ShieldCheck className="h-4 w-4" />} onClick={() => void validateSafety()}>{t('validarReceta')}</PrimaryButton>
          </div>
        </Card>
      </div>
    </div>
  );
}

function AiRuntimeView({ rows }: { rows: AiRuntimeRow[] }) {
  const [checking, setChecking] = useState(false);
  const [status, setStatus] = useState<AppNotice | null>(null);

  const testGateway = async () => {
    setChecking(true);
    try {
      const response = await apiFetch("/api/ai-runtime/health");
      await requireOk(response, "No se pudo verificar IA");
      const payload = await response.json();
      setStatus({
        tone: ["configured", "connected"].includes(payload.status) ? "ok" : "warn",
        message: payload.message || "Estado de IA recibido.",
      });
    } catch (error) {
      setStatus({
        tone: "warn",
        message: error instanceof Error ? `${error.message}. DelMat sigue operativo; configure MEDGEMMA_ENDPOINT o ai_gateway para IA real.` : "IA no verificada. DelMat sigue operativo sin bloquear el registro clinico.",
      });
    } finally {
      setChecking(false);
    }
  };

  return (
    <div className="grid gap-6">
      <PageHeader title="IA, SSO y sincronizacion" subtitle="Programas y servicios recomendados para ejecutar IA medica sin exponer datos identificables." action={<SecondaryButton icon={<Activity className="h-4 w-4" />} onClick={() => void testGateway()} disabled={checking}>{checking ? "Verificando..." : "Probar AI Gateway"}</SecondaryButton>} />
      <NoticeBanner notice={status} />
      <div className="grid gap-4 md:grid-cols-4">
        <StatCard label="AI Gateway" value="8010" trend="FastAPI seguro" accent="bg-emerald-50 text-emerald-700" icon={<Activity className="h-5 w-5" />} />
        <StatCard label="Keycloak" value="8080" trend="OIDC/SSO" accent="bg-brand-50 text-brand-700" icon={<Lock className="h-5 w-5" />} />
        <StatCard label="Orthanc" value="8042" trend="DICOM/PACS" accent="bg-cyan-50 text-cyan-700" icon={<FileText className="h-5 w-5" />} />
        <StatCard label="SonarQube" value="9000" trend="perfil QA" accent="bg-amber-50 text-amber-700" icon={<ShieldCheck className="h-5 w-5" />} />
      </div>
      <TableCard title="Runtimes IA disponibles" headers={["Nombre", "Runtime", "Endpoint", "Hardware", "Estado"]} rows={(rows.length ? rows : aiRuntimeRows).map((row) => [row.name, row.runtime, row.endpoint, row.hardware, <Badge key={row.name}>{row.status}</Badge>])} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Sincronizacion Google Calendar/Meet">
          <div className="grid gap-3 p-4 text-sm">
            <InfoRow label="Fuente de verdad" value="Agenda interna DelMat" />
            <InfoRow label="Evento externo" value="Requiere OAuth conectado" />
            <InfoRow label="Titulo seguro" value="Cita medica / Teleconsulta" />
            <InfoRow label="Meet" value="Se genera solo para teleconsulta" />
          </div>
        </Card>
        <Card title="QA continuo">
          <FormList rows={["PyTest backend y microservicio IA", "Cypress/Playwright para cada boton critico", "SonarQube para vulnerabilidades", "Sentry para errores de produccion"]} />
        </Card>
      </div>
    </div>
  );
}

function mergeAdvancedSettings(remote: Partial<AdvancedSettings>): AdvancedSettings {
  return {
    ...defaultAdvancedSettings,
    ...remote,
    general: { ...defaultAdvancedSettings.general, ...(remote.general ?? {}) },
    branches: remote.branches?.length ? remote.branches : defaultAdvancedSettings.branches,
    staff: {
      ...defaultAdvancedSettings.staff,
      ...(remote.staff ?? {}),
      roles: remote.staff?.roles?.length ? remote.staff.roles : defaultAdvancedSettings.staff.roles,
      shifts: remote.staff?.shifts?.length ? remote.staff.shifts : defaultAdvancedSettings.staff.shifts,
    },
    clinical: {
      ...defaultAdvancedSettings.clinical,
      ...(remote.clinical ?? {}),
      template_editors: { ...defaultAdvancedSettings.clinical.template_editors, ...(remote.clinical?.template_editors ?? {}) },
      catalogs: { ...defaultAdvancedSettings.clinical.catalogs, ...(remote.clinical?.catalogs ?? {}) },
      labels: { ...defaultAdvancedSettings.clinical.labels, ...(remote.clinical?.labels ?? {}) },
    },
    agenda: {
      ...defaultAdvancedSettings.agenda,
      ...(remote.agenda ?? {}),
      appointment_types: remote.agenda?.appointment_types?.length ? remote.agenda.appointment_types : defaultAdvancedSettings.agenda.appointment_types,
      reminders: { ...defaultAdvancedSettings.agenda.reminders, ...(remote.agenda?.reminders ?? {}) },
      google_calendar: { ...defaultAdvancedSettings.agenda.google_calendar, ...(remote.agenda?.google_calendar ?? {}) },
      online_booking: { ...defaultAdvancedSettings.agenda.online_booking, ...(remote.agenda?.online_booking ?? {}), required_patient_data: { ...defaultAdvancedSettings.agenda.online_booking.required_patient_data, ...(remote.agenda?.online_booking?.required_patient_data ?? {}) } },
    },
    billing: {
      ...defaultAdvancedSettings.billing,
      ...(remote.billing ?? {}),
      insurance_plans: remote.billing?.insurance_plans?.length ? remote.billing.insurance_plans : defaultAdvancedSettings.billing.insurance_plans,
      private_rates: remote.billing?.private_rates?.length ? remote.billing.private_rates : defaultAdvancedSettings.billing.private_rates,
      taxes: remote.billing?.taxes?.length ? remote.billing.taxes : defaultAdvancedSettings.billing.taxes,
      invoice_series: remote.billing?.invoice_series?.length ? remote.billing.invoice_series : defaultAdvancedSettings.billing.invoice_series,
    },
    integrations: {
      ...defaultAdvancedSettings.integrations,
      ...(remote.integrations ?? {}),
      items: remote.integrations?.items?.length ? remote.integrations.items : defaultAdvancedSettings.integrations.items,
    },
    modules: { ...defaultAdvancedSettings.modules, ...(remote.modules ?? {}) },
  };
}

function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (checked: boolean) => void; label?: string }) {
  return (
    <label className="inline-flex items-center gap-2 text-sm font-medium text-slate-700">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} className="h-4 w-4 rounded border-slate-300 text-brand-700 focus:ring-brand-500" />
      {label}
    </label>
  );
}

const clinicSettingsMenu: Array<{ key: ClinicSettingsSection; label: string; icon: ReactNode }> = [
  { key: "clinic", label: "Mi clinica", icon: <Building2 className="h-5 w-5" /> },
  { key: "branches", label: "Sedes y consultorios", icon: <Home className="h-5 w-5" /> },
  { key: "roles", label: "Cargos", icon: <ShieldCheck className="h-5 w-5" /> },
  { key: "users", label: "Usuarios", icon: <Users className="h-5 w-5" /> },
  { key: "schedule", label: "Horario de trabajo", icon: <ClockIcon /> },
  { key: "onlineBooking", label: "Reserva de citas en linea", icon: <Calendar className="h-5 w-5" /> },
  { key: "labels", label: "Etiquetas", icon: <Ticket className="h-5 w-5" /> },
  { key: "templates", label: "Plantillas medicas", icon: <ClipboardList className="h-5 w-5" /> },
];

const labelGroupTitles: Record<string, string> = {
  acquisition_channels: "Canales de atraccion",
  patient: "Etiquetas de paciente",
  appointment: "Etiquetas de cita",
  cancellation: "Etiquetas para cancelacion de citas",
  packages: "Etiquetas paquetes medicos",
  tasks: "Etiquetas de tareas",
  contracts: "Etiquetas de contratos",
  cash_accounts: "Etiquetas de caja y cuentas bancarias",
  payment_methods: "Etiquetas metodos de pago",
  articles: "Etiquetas de articulos",
  payments: "Etiquetas de pago",
};

function ClockIcon() {
  return <Activity className="h-5 w-5" />;
}

function SettingsMenuRow({ active, icon, label, onClick }: { active: boolean; icon: ReactNode; label: string; onClick: () => void }) {
  return (
    <button
      className={cx("flex w-full items-center justify-between border-b border-slate-100 px-4 py-4 text-left text-sm font-semibold transition", active ? "bg-slate-100 text-brand-900" : "bg-white text-slate-700 hover:bg-slate-50")}
      onClick={onClick}
    >
      <span className="flex items-center gap-3">{icon}{label}</span>
      <ChevronRight className="h-5 w-5 text-slate-300" />
    </button>
  );
}

function SettingsView() {
  const [settingsTab, setSettingsTab] = useState<SettingsTab>("clinic");
  const [clinicSection, setClinicSection] = useState<ClinicSettingsSection>("home");
  const [settings, setSettings] = useState<AdvancedSettings>(defaultAdvancedSettings);
  const [apiBaseUrl, setApiBaseUrl] = useState(resolveApiBaseUrl());
  const [logoPreview, setLogoPreview] = useState(defaultAdvancedSettings.general.logo_url);
  const [saveStatus, setSaveStatus] = useState("Sin cambios guardados en esta sesion");
  const [apiHealthMessage, setApiHealthMessage] = useState("API no verificada");
  const [sectionStatus, setSectionStatus] = useState<Record<SettingsTab, string>>({ clinic: "sin cambios", staff: "sin cambios", clinical: "sin cambios", agenda: "sin cambios", billing: "sin cambios", integrations: "sin cambios" });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let active = true;
    apiFetch("/api/settings", {}, apiBaseUrl)
      .then((response) => response.ok ? response.json() : Promise.reject(new Error("API no disponible")))
      .then((payload) => {
        if (!active) return;
        const merged = mergeAdvancedSettings(payload);
        setSettings(merged);
        setLogoPreview(merged.general.logo_url || LOGO_HORIZONTAL);
        const remoteApiBase = merged.integrations.api_base_url || merged.general.api_base_url || apiBaseUrl;
        setApiBaseUrl(remoteApiBase);
        setSaveStatus("Configuracion cargada desde backend. Valide la API antes de guardarla como URL activa local.");
      })
      .catch(() => setSaveStatus("Modo local: no se pudo cargar /api/settings"));
    return () => { active = false; };
  }, []);

  const updateGeneral = (key: keyof AdvancedSettings["general"], value: string) => {
    setSettings((current) => {
      const general = { ...current.general };
      Reflect.set(general, key, value);
      return { ...current, general };
    });
  };

  const updateBranch = (index: number, key: keyof BranchSetting, value: string | boolean) => {
    setSettings((current) => {
      const branches = current.branches.map((b, i) => {
        if (i === index) {
          const newBranch = { ...b };
          Reflect.set(newBranch, key, value);
          return newBranch;
        }
        return b;
      });
      return { ...current, branches };
    });
  };

  const updateShift = (index: number, key: keyof AdvancedSettings["staff"]["shifts"][number], value: string | number | boolean) => {
    setSettings((current) => {
      const shifts = current.staff.shifts.map((s, i) => {
        if (i === index) {
          const newShift = { ...s };
          Reflect.set(newShift, key, value);
          return newShift;
        }
        return s;
      });
      return { ...current, staff: { ...current.staff, shifts } };
    });
  };

  const updateTemplateEditor = (key: keyof AdvancedSettings["clinical"]["template_editors"], value: string) => {
    setSettings((current) => {
      const templateEditors = { ...current.clinical.template_editors };
      Reflect.set(templateEditors, key, value);
      return { ...current, clinical: { ...current.clinical, template_editors: templateEditors } };
    });
  };

  const updateAppointmentType = (index: number, key: keyof AdvancedSettings["agenda"]["appointment_types"][number], value: string | number | boolean) => {
    setSettings((current) => {
      const appointmentTypes = current.agenda.appointment_types.map((a, i) => {
        if (i === index) {
          const newAppointmentType = { ...a };
          Reflect.set(newAppointmentType, key, value);
          return newAppointmentType;
        }
        return a;
      });
      return { ...current, agenda: { ...current.agenda, appointment_types: appointmentTypes } };
    });
  };

  const updateInsurance = (index: number, key: keyof AdvancedSettings["billing"]["insurance_plans"][number], value: string | number | boolean) => {
    setSettings((current) => {
      const insurancePlans = current.billing.insurance_plans.map((p, i) => {
        if (i === index) {
          const newPlan = { ...p };
          Reflect.set(newPlan, key, value);
          return newPlan;
        }
        return p;
      });
      return { ...current, billing: { ...current.billing, insurance_plans: insurancePlans } };
    });
  };

  const updateIntegration = (index: number, key: keyof AdvancedSettings["integrations"]["items"][number], value: string | boolean) => {
    setSettings((current) => {
      const items = current.integrations.items.map((it, i) => {
        if (i === index) {
          const newItem = { ...it };
          Reflect.set(newItem, key, value);
          if (key === "enabled") {
            Reflect.set(newItem, "status", value ? "activo" : "pendiente");
          }
          return newItem;
        }
        return it;
      });
      return { ...current, integrations: { ...current.integrations, items } };
    });
  };

  const updateOnlineBooking = (key: keyof AdvancedSettings["agenda"]["online_booking"], value: string | boolean | Record<string, boolean>) => {
    setSettings((current) => {
      const onlineBooking = { ...current.agenda.online_booking };
      Reflect.set(onlineBooking, key, value);
      return { ...current, agenda: { ...current.agenda, online_booking: onlineBooking } };
    });
  };

  const updateRequiredPatientData = (key: string, value: boolean) => {
    setSettings((current) => {
      const requiredPatientData = { ...current.agenda.online_booking.required_patient_data };
      Reflect.set(requiredPatientData, key, value);
      return {
        ...current,
        agenda: {
          ...current.agenda,
          online_booking: {
            ...current.agenda.online_booking,
            required_patient_data: requiredPatientData,
          },
        },
      };
    });
  };

  const updateLabelText = (group: string, value: string) => {
    const labelsArray = value.split(",").map((item) => item.trim()).filter(Boolean);
    setSettings((current) => {
      const labels = { ...current.clinical.labels };
      Reflect.set(labels, group, labelsArray);
      return { ...current, clinical: { ...current.clinical, labels } };
    });
  };

  const persistSettings = async (showMessage = true) => {
    setLoading(true);
    setSectionStatus((current) => ({ ...current, [settingsTab]: "guardando" }));
    const payload: AdvancedSettings = {
      ...settings,
      general: { ...settings.general, api_base_url: apiBaseUrl },
      integrations: { ...settings.integrations, api_base_url: apiBaseUrl },
    };
    try {
      const response = await apiFetch("/api/settings", { method: "PATCH", body: JSON.stringify(payload) }, apiBaseUrl);
      if (!response.ok) throw new Error("No se pudo guardar");
      const saved = await response.json();
      setSettings(mergeAdvancedSettings(saved));
      setSectionStatus((current) => ({ ...current, [settingsTab]: "guardado" }));
      if (showMessage) setSaveStatus("Cambios guardados en backend");
    } catch {
      setSectionStatus((current) => ({ ...current, [settingsTab]: "error" }));
      if (showMessage) setSaveStatus("No se pudo conectar al backend; cambios se mantienen en pantalla");
    } finally {
      setLoading(false);
    }
  };

  const uploadLogo = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setLogoPreview(URL.createObjectURL(file));
    const formData = new FormData();
    formData.append("file", file);
    formData.append("organization_id", "1");
    try {
      const response = await apiFetch("/api/settings/logo", { method: "POST", body: formData }, apiBaseUrl);
      await requireOk(response, "No se pudo subir logo");
      const payload = await response.json();
      if (payload.logo_url) updateGeneral("logo_url", payload.logo_url);
      setSaveStatus("Logo subido al backend");
    } catch {
      setSaveStatus("Preview local del logo activo; subida pendiente");
    }
  };

  const authorizeGoogle = async () => {
    await persistSettings(false);
    try {
      const response = await apiFetch("/api/settings/google-calendar/oauth/start", {
        method: "POST",
        body: JSON.stringify({ organization_id: 1, api_base_url: apiBaseUrl, redirect_uri: settings.agenda.google_calendar.redirect_uri }),
      }, apiBaseUrl);
      const payload = await response.json();
      setSaveStatus(payload.authorization_url ? "OAuth listo: abra la URL generada" : payload.detail);
      if (payload.authorization_url) window.open(payload.authorization_url, "_blank", "noopener,noreferrer");
    } catch {
      setSaveStatus("No se pudo iniciar OAuth; revise Client ID/Secret y API URL");
    }
  };

  const testGoogleSync = async () => {
    await persistSettings(false);
    try {
      const response = await apiFetch("/api/settings/google-calendar/test-sync", {
        method: "POST",
        body: JSON.stringify({ organization_id: 1, google_calendar_id: settings.agenda.google_calendar.calendar_id || "primary", create_meet: true }),
      }, apiBaseUrl);
      const payload = await response.json();
      setSaveStatus(`${payload.status}: ${payload.detail ?? "sincronizacion validada"}`);
    } catch {
      setSaveStatus("No se pudo probar Google Calendar; revise credenciales y backend.");
    }
  };

  const testApiBase = async () => {
    const result = await checkApiHealth(apiBaseUrl);
    setApiHealthMessage(result.ok ? `API validada: ${result.baseUrl || "/api local"}` : `API no responde: ${result.message}`);
    setSaveStatus(result.ok ? "API responde. Puede guardarla como URL activa." : "No se guardo la API porque fallo /health.");
  };

  const useLocalApi = async () => {
    clearStoredApiBaseUrl();
    setApiBaseUrl(LOCAL_API_BASE_URL);
    const result = await checkApiHealth(LOCAL_API_BASE_URL);
    if (result.ok) setStoredApiBaseUrl(LOCAL_API_BASE_URL);
    setApiHealthMessage(result.ok ? "API local 127.0.0.1:8000 activa" : "API local no responde. Inicie FastAPI con scripts/run-backend.ps1.");
    setSaveStatus(result.ok ? "API local validada y guardada localmente." : "API local seleccionada, pendiente de arrancar backend.");
  };

  const saveValidatedApi = async () => {
    const result = await validateAndStoreApiBaseUrl(apiBaseUrl);
    setApiHealthMessage(result.ok ? `API guardada: ${result.baseUrl || "/api local"}` : `No se guardo: ${result.message}`);
    setSaveStatus(result.ok ? "URL API validada y guardada localmente." : "No se guardo una URL que no responde.");
  };

  const renderClinicSettingsPanel = () => {
    const currentMenu = clinicSettingsMenu.find((item) => item.key === clinicSection);
    const booking = settings.agenda.online_booking;

    const branchEditor = (
      <Card title="Todas las sedes y consultorios">
        <div className="grid gap-3 p-5">
          {settings.branches.map((branch, index) => (
            <div key={`${branch.id ?? "new"}-${index}`} className="grid gap-3 rounded-lg border border-slate-200 p-3 md:grid-cols-[1fr_1fr_120px_1fr_120px]">
              <Field label="Sede"><Input value={branch.name} onChange={(e) => updateBranch(index, "name", e.target.value)} /></Field>
              <Field label="Direccion"><Input value={branch.address} onChange={(e) => updateBranch(index, "address", e.target.value)} /></Field>
              <Field label="Codigo"><Input value={branch.code ?? ""} onChange={(e) => updateBranch(index, "code", e.target.value)} /></Field>
              <Field label="Horario"><Input value={branch.hours} onChange={(e) => updateBranch(index, "hours", e.target.value)} /></Field>
              <div className="flex items-end"><Toggle checked={branch.is_active ?? true} onChange={(checked) => updateBranch(index, "is_active", checked)} label="Activa" /></div>
            </div>
          ))}
          <SecondaryButton icon={<Plus className="h-4 w-4" />} onClick={() => setSettings((current) => ({ ...current, branches: [...current.branches, { name: "Nueva sede", code: "", address: "", phone: "", hours: "Lun-Vie 08:00-18:00", timezone: "America/Lima", is_active: true }] }))}>{t('agregarSede')}</SecondaryButton>
        </div>
      </Card>
    );

    let detail: ReactNode = null;
    if (clinicSection === "home") {
      detail = (
        <Card title="Configuracion de la clinica">
          <div className="grid gap-3 p-5 md:grid-cols-2">
            {clinicSettingsMenu.map((item) => (
              <button key={item.key} className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-4 text-left text-sm font-semibold text-slate-700 hover:border-brand-200 hover:bg-brand-50" onClick={() => setClinicSection(item.key)}>
                <span className="flex items-center gap-3">{item.icon}{item.label}</span>
                <ChevronRight className="h-5 w-5 text-slate-300" />
              </button>
            ))}
          </div>
        </Card>
      );
    }
    if (clinicSection === "clinic") {
      detail = (
        <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
          <Card title="Mi clinica">
            <div className="grid gap-4 p-5 md:grid-cols-2">
              <Field label="Nombre comercial"><Input value={settings.general.clinic_name} onChange={(e) => updateGeneral("clinic_name", e.target.value)} /></Field>
              <Field label="RUC / ID fiscal"><Input value={settings.general.tax_id} onChange={(e) => updateGeneral("tax_id", e.target.value)} /></Field>
              <Field label="Razon social"><Input value={settings.general.legal_name} onChange={(e) => updateGeneral("legal_name", e.target.value)} /></Field>
              <Field label="Telefono"><Input value={settings.general.phone} onChange={(e) => updateGeneral("phone", e.target.value)} /></Field>
              <Field label="Email"><Input value={settings.general.email} onChange={(e) => updateGeneral("email", e.target.value)} /></Field>
              <Field label="Sitio web"><Input value={settings.general.website} onChange={(e) => updateGeneral("website", e.target.value)} /></Field>
              <Field label="Direccion"><Input value={settings.general.address} onChange={(e) => updateGeneral("address", e.target.value)} /></Field>
              <Field label="Color principal"><Input type="color" value={settings.general.brand_color} onChange={(e) => updateGeneral("brand_color", e.target.value)} /></Field>
            </div>
          </Card>
          <Card title="Logotipo y membrete">
            <div className="grid gap-4 p-5">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4"><img src={logoPreview || LOGO_HORIZONTAL} alt="Logo DelMat" className="max-h-24 w-auto" /></div>
              <Field label="Subir logo"><Input type="file" accept="image/png,image/jpeg,image/webp" onChange={uploadLogo} /></Field>
              <Field label="URL del logo"><Input value={settings.general.logo_url} onChange={(e) => { updateGeneral("logo_url", e.target.value); setLogoPreview(e.target.value); }} /></Field>
            </div>
          </Card>
        </div>
      );
    }
    if (clinicSection === "branches") detail = branchEditor;
    if (clinicSection === "roles") detail = <RbacRolePermissionsPanel />;
    if (clinicSection === "users") detail = <UsersView />;
    if (clinicSection === "schedule") {
      detail = (
        <Card title="Horarios de los usuarios">
          <div className="grid gap-4 p-5">
            {settings.staff.shifts.map((shift, index) => (
              <div key={`${shift.specialist}-${index}`} className="grid gap-3 rounded-lg border border-slate-200 p-3 md:grid-cols-[1fr_repeat(3,110px)_1fr_130px]">
                <Field label="Cargo / personal"><Input value={shift.specialist} onChange={(e) => updateShift(index, "specialist", e.target.value)} /></Field>
                <div className="flex items-end"><Toggle checked={shift.morning} onChange={(checked) => updateShift(index, "morning", checked)} label="Manana" /></div>
                <div className="flex items-end"><Toggle checked={shift.afternoon} onChange={(checked) => updateShift(index, "afternoon", checked)} label="Tarde" /></div>
                <div className="flex items-end"><Toggle checked={shift.night} onChange={(checked) => updateShift(index, "night", checked)} label="Noche" /></div>
                <Field label="Vacaciones"><Input value={shift.vacation} onChange={(e) => updateShift(index, "vacation", e.target.value)} /></Field>
                <Field label="Min/consulta"><Input type="number" value={shift.consultation_minutes} onChange={(e) => updateShift(index, "consultation_minutes", Number(e.target.value))} /></Field>
              </div>
            ))}
            <SecondaryButton icon={<Plus className="h-4 w-4" />} onClick={() => setSettings((current) => ({ ...current, staff: { ...current.staff, shifts: [...current.staff.shifts, { specialist: "Nuevo profesional", morning: true, afternoon: false, night: false, vacation: "Sin vacaciones", consultation_minutes: 30 }] } }))}>{t('agregarHorario')}</SecondaryButton>
          </div>
        </Card>
      );
    }
    if (clinicSection === "onlineBooking") {
      detail = (
        <div className="grid gap-6">
          <Card title="Reserva de citas en linea">
            <div className="grid gap-4 p-5">
              <Toggle checked={booking.enabled} onChange={(checked) => updateOnlineBooking("enabled", checked)} label="Reserva online habilitada" />
              <div className="grid gap-4 md:grid-cols-2">
                <Field label="Enlace general de reserva"><Input value={booking.general_link} onChange={(e) => updateOnlineBooking("general_link", e.target.value)} /></Field>
                <Field label="Cuenta del paciente"><Input value={booking.patient_account_link} onChange={(e) => updateOnlineBooking("patient_account_link", e.target.value)} /></Field>
              </div>
              <div className="flex flex-wrap gap-2">
                <SecondaryButton icon={<Download className="h-4 w-4" />} onClick={() => { void navigator.clipboard?.writeText(booking.general_link); setSaveStatus("Enlace general copiado"); }}>{t('copiarEnlace')}</SecondaryButton>
                <SecondaryButton icon={<Send className="h-4 w-4" />} onClick={() => setSaveStatus("Enlace listo para compartir por WhatsApp, email o portal")}>{t('compartir')}</SecondaryButton>
              </div>
            </div>
          </Card>
          <Card title="Modulos de reserva">
            <div className="grid gap-3 p-5 md:grid-cols-2">
              <Toggle checked={booking.in_person} onChange={(checked) => updateOnlineBooking("in_person", checked)} label="Visitas en persona" />
              <Toggle checked={booking.online_consultation} onChange={(checked) => updateOnlineBooking("online_consultation", checked)} label="Consultas en linea" />
              <Toggle checked={booking.callback} onChange={(checked) => updateOnlineBooking("callback", checked)} label="Devolucion de llamada" />
              <Toggle checked={booking.ask_question} onChange={(checked) => updateOnlineBooking("ask_question", checked)} label="Hacer una pregunta" />
              <Toggle checked={booking.document_request} onChange={(checked) => updateOnlineBooking("document_request", checked)} label="Solicitud de documentos" />
            </div>
          </Card>
          <Card title="Autorizacion y seguridad">
            <div className="grid gap-4 p-5">
              <Field label="Metodo de confirmacion">
                <select value={booking.confirmation_method} onChange={(e) => updateOnlineBooking("confirmation_method", e.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
                  <option value="sms">{t('sms')}</option>
                  <option value="email">{t('email')}</option>
                  <option value="none">{t('sinConfirmar')}</option>
                </select>
              </Field>
              <div className="flex flex-wrap gap-4">
                {Object.entries(booking.required_patient_data).map(([key, value]) => (
                  <Toggle key={key} checked={value} onChange={(checked) => updateRequiredPatientData(key, checked)} label={key === "name" ? "Nombre" : key === "phone" ? "Telefono" : "Email"} />
                ))}
              </div>
            </div>
          </Card>
        </div>
      );
    }
    if (clinicSection === "labels") {
      detail = (
        <Card title="Mis etiquetas">
          <div className="grid gap-4 p-5 xl:grid-cols-2">
            {Object.entries(settings.clinical.labels).map(([group, labels]) => (
              <Field key={group} label={Object.getOwnPropertyDescriptor(labelGroupTitles, group)?.value ?? group}>
                <TextArea value={labels.join(", ")} onChange={(e) => updateLabelText(group, e.target.value)} />
              </Field>
            ))}
          </div>
        </Card>
      );
    }
    if (clinicSection === "templates") {
      detail = (
        <div className="grid gap-6 xl:grid-cols-2">
          <Card title="Plantillas medicas">
            <div className="grid gap-4 p-5">
              <Field label="Anamnesis"><TextArea value={settings.clinical.template_editors.anamnesis} onChange={(e) => updateTemplateEditor("anamnesis", e.target.value)} /></Field>
              <Field label="Evolucion"><TextArea value={settings.clinical.template_editors.evolucion} onChange={(e) => updateTemplateEditor("evolucion", e.target.value)} /></Field>
              <Field label="Receta medica"><TextArea value={settings.clinical.template_editors.receta} onChange={(e) => updateTemplateEditor("receta", e.target.value)} /></Field>
            </div>
          </Card>
          <Card title="Especialidades y catalogos">
            <div className="grid gap-4 p-5">
              <Toggle checked={settings.clinical.catalogs.cie10} onChange={(checked) => setSettings((c) => ({ ...c, clinical: { ...c.clinical, catalogs: { ...c.clinical.catalogs, cie10: checked } } }))} label="CIE-10 diagnosticos" />
              <Toggle checked={settings.clinical.catalogs.cups} onChange={(checked) => setSettings((c) => ({ ...c, clinical: { ...c.clinical, catalogs: { ...c.clinical.catalogs, cups: checked } } }))} label="CUPS procedimientos" />
              <Toggle checked={settings.clinical.catalogs.vademecum} onChange={(checked) => setSettings((c) => ({ ...c, clinical: { ...c.clinical, catalogs: { ...c.clinical.catalogs, vademecum: checked } } }))} label="Vademecum medicamentos" />
              <div className="flex flex-wrap gap-2">{settings.clinical.active_specialties.map((specialty) => <Badge key={specialty} tone="bg-brand-50 text-brand-700">{specialty}</Badge>)}</div>
              <Field label="Agregar especialidad"><Input placeholder="Traumatologia, urologia..." onKeyDown={(event) => { if (event.key === "Enter" && event.currentTarget.value.trim()) { const value = event.currentTarget.value.trim(); setSettings((c) => ({ ...c, clinical: { ...c.clinical, active_specialties: [...c.clinical.active_specialties, value] } })); event.currentTarget.value = ""; } }} /></Field>
            </div>
          </Card>
        </div>
      );
    }

    return (
      <div className="grid gap-5 xl:grid-cols-[330px_1fr]">
        <aside className="rounded-lg border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-4">
            <div>
              <p className="text-lg font-bold text-brand-900">{t('configuracionDeLaClinica')}</p>
              <p className="text-xs text-slate-500">{t('basicoUsuariosAgendaYHce')}</p>
            </div>
            <button className="grid h-9 w-9 place-items-center rounded-md border border-slate-200 text-brand-800 hover:bg-brand-50" onClick={() => setClinicSection("home")}><ChevronDown className="h-5 w-5" /></button>
          </div>
          <div className="px-4 py-3 text-sm font-bold text-brand-900">{t('basico')}</div>
          {clinicSettingsMenu.map((item) => <SettingsMenuRow key={item.key} active={clinicSection === item.key} icon={item.icon} label={item.label} onClick={() => setClinicSection(item.key)} />)}
        </aside>
        <main className="grid content-start gap-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm text-slate-500">
              <button className="font-semibold text-brand-700" onClick={() => setClinicSection("home")}>{t('configuraciones')}</button>
              <ChevronRight className="h-4 w-4" />
              <span className="font-semibold text-slate-800">{currentMenu?.label ?? "Basico"}</span>
            </div>
            <PrimaryButton icon={<Save className="h-4 w-4" />} onClick={() => persistSettings()}>{loading ? "Guardando..." : "Guardar"}</PrimaryButton>
          </div>
          {detail}
        </main>
      </div>
    );
  };

  const tabs: Array<{ key: SettingsTab; label: string; icon: ReactNode }> = [
    { key: "clinic", label: "Clinica", icon: <Building2 className="h-4 w-4" /> },
    { key: "staff", label: "Personal", icon: <Users className="h-4 w-4" /> },
    { key: "clinical", label: "HCE", icon: <Stethoscope className="h-4 w-4" /> },
    { key: "agenda", label: "Agenda", icon: <Calendar className="h-4 w-4" /> },
    { key: "billing", label: "Facturacion", icon: <CreditCard className="h-4 w-4" /> },
    { key: "integrations", label: "Integraciones", icon: <Settings className="h-4 w-4" /> },
  ];

  return (
    <div className="grid gap-6">
      <PageHeader
        title="Configuracion avanzada"
        subtitle="Parametros editables de clinica, HCE, agenda, facturacion, Google Calendar e integraciones."
        action={<PrimaryButton icon={<Settings className="h-4 w-4" />} onClick={() => persistSettings()}>{loading ? "Guardando..." : "Guardar cambios"}</PrimaryButton>}
      />
      <div className="rounded-lg border border-slate-200 bg-white p-2 shadow-sm">
        <div className="flex gap-2 overflow-x-auto">
          {tabs.map((tab) => (
            <button key={tab.key} onClick={() => setSettingsTab(tab.key)} className={cx("flex h-10 shrink-0 items-center gap-2 rounded-md px-3 text-sm font-semibold transition", settingsTab === tab.key ? "bg-brand-700 text-white" : "text-slate-600 hover:bg-slate-100")}>
              {tab.icon}{tab.label}
            </button>
          ))}
        </div>
      </div>
      <div className="rounded-lg border border-slate-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">{t('apiConfigurada')}<strong>{apiBaseUrl || "/api proxy local"}</strong> · {apiHealthMessage} · Estado de seccion {settingsTab}: <strong>{Object.getOwnPropertyDescriptor(sectionStatus, settingsTab)?.value as string}</strong> · {saveStatus}
      </div>

      {settingsTab === "clinic" && renderClinicSettingsPanel()}

      {settingsTab === "staff" && (
        <div className="grid gap-6">
          <RbacRolePermissionsPanel />
          <Card title="Disponibilidad, vacaciones y duracion">
            <div className="grid gap-3 p-5">
              {settings.staff.shifts.map((shift, index) => (
                <div key={shift.specialist} className="grid gap-3 rounded-lg border border-slate-200 p-3 md:grid-cols-[1.2fr_repeat(3,100px)_1fr_120px]">
                  <Input value={shift.specialist} onChange={(e) => updateShift(index, "specialist", e.target.value)} />
                  <Toggle checked={shift.morning} onChange={(checked) => updateShift(index, "morning", checked)} label="Manana" />
                  <Toggle checked={shift.afternoon} onChange={(checked) => updateShift(index, "afternoon", checked)} label="Tarde" />
                  <Toggle checked={shift.night} onChange={(checked) => updateShift(index, "night", checked)} label="Noche" />
                  <Input value={shift.vacation} onChange={(e) => updateShift(index, "vacation", e.target.value)} />
                  <Input type="number" value={shift.consultation_minutes} onChange={(e) => updateShift(index, "consultation_minutes", Number(e.target.value))} />
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {settingsTab === "clinical" && (
        <div className="grid gap-6 xl:grid-cols-2">
          <Card title="Plantillas personalizadas">
            <div className="grid gap-4 p-5">
              <Field label="Anamnesis"><TextArea value={settings.clinical.template_editors.anamnesis} onChange={(e) => updateTemplateEditor("anamnesis", e.target.value)} /></Field>
              <Field label="Evolucion"><TextArea value={settings.clinical.template_editors.evolucion} onChange={(e) => updateTemplateEditor("evolucion", e.target.value)} /></Field>
              <Field label="Receta medica"><TextArea value={settings.clinical.template_editors.receta} onChange={(e) => updateTemplateEditor("receta", e.target.value)} /></Field>
            </div>
          </Card>
          <Card title="Catalogos y especialidades">
            <div className="grid gap-4 p-5">
              <div className="grid gap-2">
                <Toggle checked={settings.clinical.catalogs.cie10} onChange={(checked) => setSettings((c) => ({ ...c, clinical: { ...c.clinical, catalogs: { ...c.clinical.catalogs, cie10: checked } } }))} label="CIE-10 diagnosticos" />
                <Toggle checked={settings.clinical.catalogs.cups} onChange={(checked) => setSettings((c) => ({ ...c, clinical: { ...c.clinical, catalogs: { ...c.clinical.catalogs, cups: checked } } }))} label="CUPS procedimientos" />
                <Toggle checked={settings.clinical.catalogs.vademecum} onChange={(checked) => setSettings((c) => ({ ...c, clinical: { ...c.clinical, catalogs: { ...c.clinical.catalogs, vademecum: checked } } }))} label="Vademecum medicamentos" />
              </div>
              <div className="flex flex-wrap gap-2">{settings.clinical.active_specialties.map((specialty) => <Badge key={specialty} tone="bg-brand-50 text-brand-700">{specialty}</Badge>)}</div>
              <Field label="Agregar especialidad"><Input placeholder="Odontologia, cardiologia..." onKeyDown={(event) => { if (event.key === "Enter" && event.currentTarget.value.trim()) { const value = event.currentTarget.value.trim(); setSettings((c) => ({ ...c, clinical: { ...c.clinical, active_specialties: [...c.clinical.active_specialties, value] } })); event.currentTarget.value = ""; } }} /></Field>


            </div>
          </Card>
        </div>
      )}

      {settingsTab === "agenda" && (
        <div className="grid gap-6">
          <Card title="Tipos de cita">
            <div className="grid gap-3 p-5">
              {settings.agenda.appointment_types.map((type, index) => (
                <div key={type.name} className="grid gap-3 rounded-lg border border-slate-200 p-3 md:grid-cols-[1fr_140px_140px_120px]">
                  <Input value={type.name} onChange={(e) => updateAppointmentType(index, "name", e.target.value)} />
                  <Input type="number" value={type.duration_minutes} onChange={(e) => updateAppointmentType(index, "duration_minutes", Number(e.target.value))} />
                  <Input type="number" value={type.price} onChange={(e) => updateAppointmentType(index, "price", Number(e.target.value))} />
                  <Toggle checked={type.enabled} onChange={(checked) => updateAppointmentType(index, "enabled", checked)} label="Activa" />
                </div>
              ))}
            </div>
          </Card>
          <div className="grid gap-6 xl:grid-cols-2">
            <Card title="Recordatorios">
              <div className="grid gap-4 p-5">
                <Toggle checked={settings.agenda.reminders.sms} onChange={(checked) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, reminders: { ...c.agenda.reminders, sms: checked } } }))} label="SMS" />
                <Toggle checked={settings.agenda.reminders.email} onChange={(checked) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, reminders: { ...c.agenda.reminders, email: checked } } }))} label="Email" />
                <Toggle checked={settings.agenda.reminders.whatsapp} onChange={(checked) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, reminders: { ...c.agenda.reminders, whatsapp: checked } } }))} label="WhatsApp" />
                <Field label="Minutos de anticipacion"><Input type="number" value={settings.agenda.reminders.minutes_before} onChange={(e) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, reminders: { ...c.agenda.reminders, minutes_before: Number(e.target.value) } } }))} /></Field>
              </div>
            </Card>
            <Card title="Google Calendar OAuth">
              <div className="grid gap-4 p-5">
                <InfoRow label="Estado" value={settings.agenda.google_calendar.status} />
                <Field label="Calendar ID"><Input value={settings.agenda.google_calendar.calendar_id} onChange={(e) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, google_calendar: { ...c.agenda.google_calendar, calendar_id: e.target.value } } }))} /></Field>
                <Field label="Client ID"><Input value={settings.agenda.google_calendar.client_id} onChange={(e) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, google_calendar: { ...c.agenda.google_calendar, client_id: e.target.value } } }))} /></Field>
                <Field label="Client Secret"><Input type="password" placeholder={settings.agenda.google_calendar.has_client_secret ? "********" : "Pegar Client Secret"} onChange={(e) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, google_calendar: { ...c.agenda.google_calendar, client_secret: e.target.value } } }))} /></Field>
                <Field label="Redirect URI"><Input value={settings.agenda.google_calendar.redirect_uri ?? `${apiBaseUrl.replace(/\/$/, "")}/api/settings/google-calendar/oauth/callback`} onChange={(e) => setSettings((c) => ({ ...c, agenda: { ...c.agenda, google_calendar: { ...c.agenda.google_calendar, redirect_uri: e.target.value } } }))} /></Field>
                <div className="flex flex-wrap gap-2">
                  <PrimaryButton icon={<Calendar className="h-4 w-4" />} onClick={authorizeGoogle}>{t('autorizarGoogle')}</PrimaryButton>
                  <SecondaryButton icon={<CheckCircle2 className="h-4 w-4" />} onClick={testGoogleSync}>{t('probarSync')}</SecondaryButton>
                </div>
              </div>
            </Card>
          </div>
        </div>
      )}

      {settingsTab === "billing" && (
        <div className="grid gap-6">
          <Card title="Planes de salud y convenios">
            <div className="grid gap-3 p-5">
              {settings.billing.insurance_plans.map((plan, index) => (
                <div key={plan.name} className="grid gap-3 rounded-lg border border-slate-200 p-3 md:grid-cols-[1fr_120px_120px_120px]">
                  <Input value={plan.name} onChange={(e) => updateInsurance(index, "name", e.target.value)} />
                  <Input type="number" value={plan.deductible} onChange={(e) => updateInsurance(index, "deductible", Number(e.target.value))} />
                  <Input type="number" value={plan.copay} onChange={(e) => updateInsurance(index, "copay", Number(e.target.value))} />
                  <Toggle checked={plan.enabled} onChange={(checked) => updateInsurance(index, "enabled", checked)} label="Activo" />
                </div>
              ))}
            </div>
          </Card>
          <div className="grid gap-6 xl:grid-cols-3">
            <Card title="Tarifas privadas"><FormList rows={settings.billing.private_rates.map((rate) => `${rate.service}: S/ ${rate.price}`)} /></Card>
            <Card title="Impuestos"><FormList rows={settings.billing.taxes.map((tax) => `${tax.name}: ${tax.rate}% ${tax.enabled ? "activo" : "inactivo"}`)} /></Card>
            <Card title="Series electronicas"><FormList rows={settings.billing.invoice_series.map((serie) => `${serie.type}: ${serie.prefix}`)} /></Card>
          </div>
        </div>
      )}

      {settingsTab === "integrations" && (
        <div className="grid gap-6">
          <Card title="API base y modulos">
            <div className="grid gap-4 p-5 md:grid-cols-[1fr_auto] md:items-end">
              <Field label="URL base del API"><Input value={apiBaseUrl} onChange={(e) => setApiBaseUrl(e.target.value)} /></Field>
              <div className="flex flex-wrap gap-2">
                <SecondaryButton icon={<Activity className="h-4 w-4" />} onClick={() => void testApiBase()}>{t('probarApi')}</SecondaryButton>
                <SecondaryButton icon={<Home className="h-4 w-4" />} onClick={() => void useLocalApi()}>{t('usarApiLocal')}</SecondaryButton>
                <PrimaryButton icon={<CheckCircle2 className="h-4 w-4" />} onClick={() => void saveValidatedApi()}>{t('guardarApiValidada')}</PrimaryButton>
              </div>
            </div>
            <div className="flex flex-wrap gap-3 border-t border-slate-100 p-5">{Object.entries(settings.modules).map(([module, enabled]) => <Toggle key={module} checked={enabled} label={module} onChange={(checked) => setSettings((c) => ({ ...c, modules: { ...c.modules, [module]: checked } }))} />)}</div>
          </Card>
          <Card title="Integraciones externas">
            <div className="grid gap-3 p-5">
              {settings.integrations.items.map((item, index) => (
                <div key={`${item.provider}-${index}`} className="grid gap-3 rounded-lg border border-slate-200 p-3 md:grid-cols-[220px_1fr_120px_120px]">
                  <div><p className="font-semibold text-slate-900">{item.provider}</p><p className="text-xs text-slate-500">{item.integration_type}</p></div>
                  <Input value={item.base_url ?? ""} placeholder="Base URL / host" onChange={(e) => updateIntegration(index, "base_url", e.target.value)} />
                  <Badge>{item.status}</Badge>
                  <Toggle checked={item.enabled} onChange={(checked) => updateIntegration(index, "enabled", checked)} label="Activo" />
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

function RbacRolePermissionsPanel() {
  const [roles, setRoles] = useState<AdminRole[]>([]);
  const [permissions, setPermissions] = useState<AdminPermission[]>([]);
  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null);
  const [selectedPermissionIds, setSelectedPermissionIds] = useState<number[]>([]);
  const [roleDescription, setRoleDescription] = useState("");
  const [newRoleName, setNewRoleName] = useState("");
  const [notice, setNotice] = useState<AppNotice | null>(null);
  const [saving, setSaving] = useState(false);

  const loadRbac = async (preferredRoleId?: number) => {
    try {
      const [rolesResponse, permissionsResponse] = await Promise.all([apiFetch("/api/roles"), apiFetch("/api/permissions")]);
      if (!rolesResponse.ok || !permissionsResponse.ok) throw new Error("No se pudo cargar RBAC");
      const loadedRoles = await rolesResponse.json() as AdminRole[];
      const loadedPermissions = await permissionsResponse.json() as AdminPermission[];
      setRoles(loadedRoles);
      setPermissions(loadedPermissions);
      const currentRole = loadedRoles.find((role) => role.id === (preferredRoleId ?? selectedRoleId)) ?? loadedRoles[0];
      if (currentRole) {
        setSelectedRoleId(currentRole.id);
        setSelectedPermissionIds(currentRole.permissions.map((permission) => permission.id));
        setRoleDescription(currentRole.description ?? "");
      }
    } catch {
      setNotice({ tone: "error", message: "No se pudo cargar roles/permisos desde backend." });
    }
  };

  useEffect(() => { void loadRbac(); }, []);

  const selectedRole = roles.find((role) => role.id === selectedRoleId) ?? null;
  const permissionsByModule = permissions.reduce<Record<string, AdminPermission[]>>((acc, permission) => {
    const existing = Object.getOwnPropertyDescriptor(acc, permission.module)?.value ?? [];
    Reflect.set(acc, permission.module, [...existing, permission]);
    return acc;
  }, {});

  const selectRole = (roleId: number) => {
    const role = roles.find((item) => item.id === roleId);
    setSelectedRoleId(roleId);
    setSelectedPermissionIds(role?.permissions.map((permission) => permission.id) ?? []);
    setRoleDescription(role?.description ?? "");
  };

  const togglePermission = (permissionId: number, checked: boolean) => {
    setSelectedPermissionIds((current) => checked ? [...new Set([...current, permissionId])] : current.filter((id) => id !== permissionId));
  };

  const saveSelectedRole = async () => {
    if (!selectedRoleId) return;
    setSaving(true);
    try {
      const role = roles.find((item) => item.id === selectedRoleId);
      if (role && !role.is_system) {
        const response = await apiFetch(`/api/roles/${selectedRoleId}`, { method: "PATCH", body: JSON.stringify({ description: roleDescription }) });
        if (!response.ok) throw new Error("No se pudo actualizar rol");
      }
      const permissionsResponse = await apiFetch(`/api/roles/${selectedRoleId}/permissions`, { method: "PUT", body: JSON.stringify({ permission_ids: selectedPermissionIds }) });
      if (!permissionsResponse.ok) throw new Error("No se pudo actualizar permisos");
      setNotice({ tone: "ok", message: "Permisos del rol guardados con auditoria." });
      await loadRbac(selectedRoleId ?? undefined);
    } catch {
      setNotice({ tone: "error", message: "No se pudo guardar permisos del rol." });
    } finally {
      setSaving(false);
    }
  };

  const createRole = async () => {
    if (!newRoleName.trim()) return;
    setSaving(true);
    try {
      const response = await apiFetch("/api/roles", { method: "POST", body: JSON.stringify({ name: newRoleName.trim(), description: "Rol personalizado", scope: "organization", is_system: false }) });
      if (!response.ok) throw new Error("No se pudo crear rol");
      const created = await response.json() as AdminRole;
      setNewRoleName("");
      setNotice({ tone: "ok", message: "Rol creado. Asigne permisos para activarlo." });
      await loadRbac(created.id);
    } catch {
      setNotice({ tone: "error", message: "No se pudo crear rol. Verifique si ya existe." });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card title="RBAC real: roles y permisos">
      <div className="grid gap-5 p-5">
        <NoticeBanner notice={notice} />
        <div className="grid gap-3 md:grid-cols-[260px_1fr_auto] md:items-end">
          <Field label="Rol">
            <select value={selectedRoleId ?? ""} onChange={(event) => selectRole(Number(event.target.value))} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
              {roles.map((role) => <option key={role.id} value={role.id}>{role.name}{role.is_system ? " · sistema" : ""}</option>)}
            </select>
          </Field>
          <Field label="Descripcion">
            <Input value={roleDescription} onChange={(event) => setRoleDescription(event.target.value)} disabled={selectedRole?.is_system} />
          </Field>
          <PrimaryButton icon={<ShieldCheck className="h-4 w-4" />} onClick={saveSelectedRole} disabled={saving || !selectedRoleId}>{saving ? "Guardando..." : "Guardar permisos"}</PrimaryButton>
        </div>
        <div className="grid gap-3 md:grid-cols-[1fr_auto]">
          <Field label="Crear rol personalizado">
            <Input value={newRoleName} onChange={(event) => setNewRoleName(event.target.value)} placeholder="Ej. Auditor clinico" />
          </Field>
          <SecondaryButton icon={<Plus className="h-4 w-4" />} onClick={createRole} disabled={saving}>{t('crearRol')}</SecondaryButton>
        </div>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Object.entries(permissionsByModule).map(([module, modulePermissions]) => (
            <div key={module} className="rounded-lg border border-slate-200 p-4">
              <p className="mb-3 text-sm font-bold text-slate-900">{module}</p>
              <div className="grid gap-2">
                {modulePermissions.map((permission) => (
                  <Toggle key={permission.id} checked={selectedPermissionIds.includes(permission.id)} onChange={(checked) => togglePermission(permission.id, checked)} label={permission.code} />
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </Card>
  );
}

function UsersView() {
  const emptyForm: UserEditorState = {
    email: "",
    password: "",
    full_name: "",
    role_title: "",
    specialty: "",
    license_number: "",
    phone: "",
    branch_id: "1",
    two_factor_enabled: false,
    is_active: true,
    role_ids: [],
  };
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [roles, setRoles] = useState<AdminRole[]>([]);
  const [branches, setBranches] = useState<BranchSetting[]>([]);
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState("todos");
  const [statusFilter, setStatusFilter] = useState("todos");
  const [form, setForm] = useState<UserEditorState>(emptyForm);
  const [passwordChange, setPasswordChange] = useState("");
  const [effectivePermissions, setEffectivePermissions] = useState<string[]>([]);
  const [notice, setNotice] = useState<AppNotice | null>(null);
  const [loading, setLoading] = useState(false);

  const loadUsersAdmin = async () => {
    try {
      const [usersResponse, rolesResponse, branchesResponse] = await Promise.all([apiFetch("/api/users"), apiFetch("/api/roles"), apiFetch("/api/branches")]);
      if (!usersResponse.ok || !rolesResponse.ok || !branchesResponse.ok) throw new Error("No se pudo cargar administracion");
      setUsers(await usersResponse.json());
      setRoles(await rolesResponse.json());
      setBranches(await branchesResponse.json());
      setNotice({ tone: "ok", message: "Usuarios, roles y sedes cargados desde backend." });
    } catch {
      setNotice({ tone: "error", message: "No se pudo cargar usuarios/RBAC. Verifique la URL del API." });
    }
  };

  useEffect(() => { void loadUsersAdmin(); }, []);

  const branchName = (branchId?: number | null) => branches.find((branch) => branch.id === branchId)?.name ?? (branchId ? `Sede #${branchId}` : "Todas");
  const filteredUsers = users.filter((user) => {
    const haystack = `${user.full_name} ${user.email} ${user.role_title ?? ""}`.toLowerCase();
    const matchesQuery = haystack.includes(query.toLowerCase());
    const matchesRole = roleFilter === "todos" || user.roles.some((role) => String(role.id) === roleFilter);
    const disabled = user.is_active === false || Boolean(user.deleted_at);
    const matchesStatus = statusFilter === "todos" || (statusFilter === "activos" ? !disabled : disabled);
    return matchesQuery && matchesRole && matchesStatus;
  });

  const updateForm = (key: keyof UserEditorState, value: string | boolean | number[]) => setForm((current) => ({ ...current, [key]: value }));
  const resetForm = () => { setForm(emptyForm); setPasswordChange(""); setEffectivePermissions([]); };

  const editUser = (user: AdminUser) => {
    setForm({
      id: user.id,
      email: user.email,
      password: "",
      full_name: user.full_name,
      role_title: user.role_title ?? "",
      specialty: user.specialty ?? "",
      license_number: user.license_number ?? "",
      phone: user.phone ?? "",
      branch_id: String(user.branch_id ?? 1),
      two_factor_enabled: user.two_factor_enabled,
      is_active: user.is_active && !user.deleted_at,
      role_ids: user.roles.map((role) => role.id),
    });
    setPasswordChange("");
    setEffectivePermissions(user.effective_permissions ?? []);
  };

  const toggleRole = (roleId: number, checked: boolean) => {
    updateForm("role_ids", checked ? [...new Set([...form.role_ids, roleId])] : form.role_ids.filter((id) => id !== roleId));
  };

  const saveUser = async () => {
    setLoading(true);
    try {
      const payload = {
        branch_id: form.branch_id ? Number(form.branch_id) : null,
        email: form.email,
        full_name: form.full_name,
        role_title: form.role_title || roles.find((role) => form.role_ids.includes(role.id))?.name || null,
        license_number: form.license_number || null,
        specialty: form.specialty || null,
        phone: form.phone || null,
        two_factor_enabled: form.two_factor_enabled,
        is_active: form.is_active,
      };
      const response = form.id
        ? await apiFetch(`/api/users/${form.id}`, { method: "PATCH", body: JSON.stringify(payload) })
        : await apiFetch("/api/users", { method: "POST", body: JSON.stringify({ ...payload, password: form.password }) });
      if (!response.ok) throw new Error("No se pudo guardar usuario");
      const saved = await response.json() as AdminUser;
      const rolesResponse = await apiFetch(`/api/users/${saved.id}/roles`, { method: "PUT", body: JSON.stringify({ role_ids: form.role_ids, branch_id: payload.branch_id }) });
      if (!rolesResponse.ok) throw new Error("No se pudo asignar roles");
      if (form.id && passwordChange.trim()) {
        const passwordResponse = await apiFetch(`/api/users/${form.id}/password`, { method: "PATCH", body: JSON.stringify({ new_password: passwordChange }) });
        if (!passwordResponse.ok) throw new Error("No se pudo cambiar contrasena");
      }
      setNotice({ tone: "ok", message: "Usuario guardado con roles y auditoria." });
      resetForm();
      await loadUsersAdmin();
    } catch {
      setNotice({ tone: "error", message: "No se pudo guardar el usuario. Revise email duplicado, contraseña y roles." });
    } finally {
      setLoading(false);
    }
  };

  const deactivateUser = async (userId: number) => {
    setLoading(true);
    try {
      const response = await apiFetch(`/api/users/${userId}`, { method: "DELETE" });
      if (!response.ok) throw new Error("No se pudo desactivar");
      setNotice({ tone: "ok", message: "Usuario desactivado con anulación lógica." });
      await loadUsersAdmin();
    } catch {
      setNotice({ tone: "error", message: "No se pudo desactivar usuario." });
    } finally {
      setLoading(false);
    }
  };

  const reactivateUser = async (userId: number) => {
    setLoading(true);
    try {
      const response = await apiFetch(`/api/users/${userId}`, { method: "PATCH", body: JSON.stringify({ is_active: true }) });
      if (!response.ok) throw new Error("No se pudo reactivar");
      setNotice({ tone: "ok", message: "Usuario reactivado." });
      await loadUsersAdmin();
    } catch {
      setNotice({ tone: "error", message: "No se pudo reactivar usuario." });
    } finally {
      setLoading(false);
    }
  };

  const loadEffectivePermissions = async (userId: number) => {
    try {
      const response = await apiFetch(`/api/users/${userId}/effective-permissions`);
      if (!response.ok) throw new Error("No se pudo cargar permisos efectivos");
      const payload = await response.json();
      setEffectivePermissions(payload.permission_codes ?? []);
      setNotice({ tone: "ok", message: "Permisos efectivos actualizados." });
    } catch {
      setNotice({ tone: "error", message: "No se pudieron cargar permisos efectivos." });
    }
  };

  return (
    <div className="grid gap-6">
      <PageHeader title="Usuarios y permisos" subtitle="Administracion real de usuarios, roles, sedes, 2FA y permisos efectivos." action={<PrimaryButton icon={<UserCog className="h-4 w-4" />} onClick={resetForm}>{t('nuevoUsuario')}</PrimaryButton>} />
      <NoticeBanner notice={notice} />
      <div className="grid gap-6 xl:grid-cols-[1fr_420px]">
        <Card title="Equipo">
          <div className="grid gap-3 border-b border-slate-100 p-5 md:grid-cols-[1fr_180px_160px]">
            <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Buscar usuario, correo o rol" />
            <select value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
              <option value="todos">{t('todosLosRoles')}</option>
              {roles.map((role) => <option key={role.id} value={role.id}>{role.name}</option>)}
            </select>
            <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
              <option value="todos">{t('todos')}</option>
              <option value="activos">{t('activos')}</option>
              <option value="inactivos">{t('inactivos')}</option>
            </select>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[860px] text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>{["Usuario", "Roles", "Sede", "2FA", "Estado", "Acciones"].map((header) => <th key={header} className="px-5 py-3 font-semibold">{header}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredUsers.map((user) => {
                  const disabled = user.is_active === false || Boolean(user.deleted_at);
                  return (
                    <tr key={user.id} className="hover:bg-slate-50">
                      <td className="px-5 py-4">
                        <p className="font-semibold text-slate-900">{user.full_name}</p>
                        <p className="text-xs text-slate-500">{user.email}</p>
                      </td>
                      <td className="px-5 py-4"><div className="flex flex-wrap gap-1">{user.roles.length ? user.roles.map((role) => <Badge key={`${user.id}-${role.id}`} tone="bg-brand-50 text-brand-700">{role.name}</Badge>) : <Badge>{t('sinRol')}</Badge>}</div></td>
                      <td className="px-5 py-4 text-slate-600">{branchName(user.branch_id)}</td>
                      <td className="px-5 py-4"><Badge tone={user.two_factor_enabled ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>{user.two_factor_enabled ? "activo" : "opcional"}</Badge></td>
                      <td className="px-5 py-4"><Badge tone={disabled ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}>{disabled ? "inactivo" : "activo"}</Badge></td>
                      <td className="px-5 py-4">
                        <div className="flex flex-wrap gap-2">
                          <SecondaryButton onClick={() => editUser(user)}>{t('editar')}</SecondaryButton>
                          <SecondaryButton onClick={() => void loadEffectivePermissions(user.id)}>{t('permisos')}</SecondaryButton>
                          {disabled ? <PrimaryButton onClick={() => void reactivateUser(user.id)}>{t('reactivar')}</PrimaryButton> : <SecondaryButton onClick={() => void deactivateUser(user.id)}>{t('desactivar')}</SecondaryButton>}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
        <Card title={form.id ? "Editar usuario" : "Nuevo usuario"}>
          <div className="grid gap-4 p-5">
            <Field label="Nombre completo"><Input value={form.full_name} onChange={(event) => updateForm("full_name", event.target.value)} /></Field>
            <Field label="Correo"><Input type="email" value={form.email} onChange={(event) => updateForm("email", event.target.value)} /></Field>
            {!form.id && <Field label="Contraseña inicial"><Input type="password" value={form.password} onChange={(event) => updateForm("password", event.target.value)} /></Field>}
            {form.id && <Field label="Cambiar contraseña"><Input type="password" value={passwordChange} onChange={(event) => setPasswordChange(event.target.value)} placeholder="Dejar vacio para no cambiar" /></Field>}
            <div className="grid gap-3 md:grid-cols-2">
              <Field label="Sede">
                <select value={form.branch_id} onChange={(event) => updateForm("branch_id", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
                  {branches.map((branch) => <option key={branch.id} value={branch.id}>{branch.name}</option>)}
                </select>
              </Field>
              <Field label="Rol visible"><Input value={form.role_title} onChange={(event) => updateForm("role_title", event.target.value)} placeholder="Etiqueta visual" /></Field>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              <Field label="Especialidad"><Input value={form.specialty} onChange={(event) => updateForm("specialty", event.target.value)} /></Field>
              <Field label="Colegiatura/licencia"><Input value={form.license_number} onChange={(event) => updateForm("license_number", event.target.value)} /></Field>
            </div>
            <Field label="Telefono"><Input value={form.phone} onChange={(event) => updateForm("phone", event.target.value)} /></Field>
            <div className="grid gap-2 rounded-lg border border-slate-200 p-3">
              <p className="text-sm font-semibold text-slate-800">{t('rolesReales')}</p>
              {roles.map((role) => <Toggle key={role.id} checked={form.role_ids.includes(role.id)} onChange={(checked) => toggleRole(role.id, checked)} label={role.name} />)}
            </div>
            <div className="flex flex-wrap gap-4">
              <Toggle checked={form.two_factor_enabled} onChange={(checked) => updateForm("two_factor_enabled", checked)} label="2FA activo" />
              <Toggle checked={form.is_active} onChange={(checked) => updateForm("is_active", checked)} label="Usuario activo" />
            </div>
            {effectivePermissions.length > 0 && (
              <div className="rounded-lg border border-slate-200 p-3">
                <p className="mb-2 text-sm font-semibold text-slate-800">{t('permisosEfectivos')}</p>
                <div className="flex flex-wrap gap-2">{effectivePermissions.map((permission) => <Badge key={permission}>{permission}</Badge>)}</div>
              </div>
            )}
            <div className="flex flex-wrap justify-end gap-2">
              <SecondaryButton onClick={resetForm}>{t('limpiar')}</SecondaryButton>
              <PrimaryButton onClick={() => void saveUser()} disabled={loading}>{loading ? "Guardando..." : "Guardar usuario"}</PrimaryButton>
            </div>
          </div>
        </Card>
      </div>
      <RbacRolePermissionsPanel />
    </div>
  );
}

function SupportView({ tickets, onCreateTicket }: { tickets: RawRecord[]; onCreateTicket: () => void }) {
  const ticketRows = tickets.map((ticket) => [
    String(ticket.subject ?? `Ticket #${ticket.id}`),
    String(ticket.module ?? "general"),
    String(ticket.priority ?? "media"),
    String(ticket.status ?? "abierto"),
    ticket.assigned_to_id ? `Usuario #${ticket.assigned_to_id}` : "Sin asignar",
  ]);
  return (
    <div className="grid gap-6">
      <PageHeader title="Soporte y tickets" subtitle="Mesa de ayuda interna, base de conocimiento y comentarios." action={<PrimaryButton icon={<Ticket className="h-4 w-4" />} onClick={onCreateTicket}>{t('nuevoTicket')}</PrimaryButton>} />
      <div className="grid gap-6 xl:grid-cols-[1fr_340px]">
        <TableCard title="Tickets" headers={["Asunto", "Modulo", "Prioridad", "Estado", "Asignado"]} rows={ticketRows.length ? ticketRows : [["Sin tickets", "soporte", "media", "abierto", "Sin asignar"]]} />
        <Card title="Base de conocimiento">
          <SimpleList rows={["Manual de agenda", "Guia de historia clinica", "Facturacion y cierre de caja", "Teleconsulta y consentimiento"]} />
        </Card>
      </div>
    </div>
  );
}

function HelpAgent({ goTo, notify }: { goTo: (view: ViewKey) => void; notify: (notice: AppNotice) => void }) {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [diagnostics, setDiagnostics] = useState<SystemDiagnostics | null>(null);

  const runDiagnostics = async () => {
    setLoading(true);
    try {
      const response = await apiFetch("/api/system/diagnostics");
      await requireOk(response, "No se pudo diagnosticar el sistema");
      const payload = await response.json();
      setDiagnostics(payload);
      notify({ tone: "ok", message: "Diagnostico del sistema actualizado." });
    } catch (error) {
      setDiagnostics({
        issues: [{
          severity: "error",
          code: "api_unreachable",
          message: error instanceof Error ? error.message : "API no responde. Pruebe API local o revise FastAPI.",
          action: "settings:integrations",
        }],
      });
      notify({ tone: "warn", message: "El agente detecto que el API no responde. Revise Configuracion > Integraciones." });
    } finally {
      setLoading(false);
    }
  };

  const executeAction = (action?: string) => {
    if (!action) return;
    if (action.startsWith("settings")) goTo("settings");
    else if (action === "terminology") goTo("terminology");
    else if (action === "aiRuntime") goTo("aiRuntime");
    else if (action === "imagingAi") goTo("imagingAi");
    else goTo("support");
    setOpen(false);
  };

  const issues = diagnostics?.issues ?? [];

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {open && (
        <div className="mb-3 w-[min(420px,calc(100vw-2rem))] overflow-hidden rounded-lg border border-slate-200 bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <div>
              <p className="font-bold text-slate-900">{t('agenteDeAyudaDelmat')}</p>
              <p className="text-xs text-slate-500">{t('diagnosticoRealDeApiCie10Googl')}</p>
            </div>
            <button className="rounded-md border border-slate-200 p-2 text-slate-500 hover:bg-slate-50" onClick={() => setOpen(false)}><X className="h-4 w-4" /></button>
          </div>
          <div className="grid max-h-[520px] gap-3 overflow-auto p-4">
            <SecondaryButton icon={<Activity className="h-4 w-4" />} onClick={() => void runDiagnostics()} disabled={loading}>{loading ? "Revisando..." : "Ejecutar diagnostico"}</SecondaryButton>
            {diagnostics && (
              <div className="grid gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                <InfoRow label="API" value={diagnostics.api?.status ?? "sin respuesta"} />
                <InfoRow label="CIE-10" value={`${diagnostics.terminology?.cie10_count ?? 0} codigos`} />
                <InfoRow label="AI Gateway" value={String(diagnostics.ai_gateway?.status ?? "sin verificar")} />
                <InfoRow label="Orthanc" value={String(diagnostics.orthanc?.status ?? "pendiente")} />
              </div>
            )}
            <div className="grid gap-2">
              {(issues.length ? issues : [{ severity: "info", code: "no_issues", message: "Sin alertas criticas. Ejecute diagnostico para refrescar.", action: "support" }]).map((issue) => (
                <div key={issue.code} className={cx("rounded-lg border p-3 text-sm", issue.severity === "error" ? "border-rose-200 bg-rose-50 text-rose-800" : issue.severity === "warn" ? "border-amber-200 bg-amber-50 text-amber-900" : "border-slate-200 bg-slate-50 text-slate-700")}>
                  <p className="font-semibold">{issue.code}</p>
                  <p className="mt-1">{issue.message}</p>
                  {issue.action && <button className="mt-2 text-sm font-semibold text-brand-700 hover:underline" onClick={() => executeAction(issue.action)}>{t('irACorregir')}</button>}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
      <button className="flex h-12 items-center gap-2 rounded-full bg-brand-700 px-4 font-semibold text-white shadow-lg transition hover:bg-brand-800" onClick={() => { setOpen((value) => !value); if (!open && !diagnostics) void runDiagnostics(); }}>
        <MessageCircle className="h-5 w-5" /> Ayuda
      </button>
    </div>
  );
}

function PageHeader({ title, subtitle, action }: { title: string; subtitle: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
        <p className="mt-1 text-sm text-slate-500">{subtitle}</p>
      </div>
      {action}
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-slate-100 pb-2 last:border-b-0">
      <span className="text-slate-500">{label}</span>
      <span className="text-right font-semibold text-slate-800">{value}</span>
    </div>
  );
}

function SimpleList({ rows }: { rows: string[] }) {
  return (
    <div className="grid gap-2 p-4">
      {rows.map((row) => (
        <div key={row} className="rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-700">{row}</div>
      ))}
    </div>
  );
}

function FormList({ rows }: { rows: string[] }) {
  return (
    <div className="grid gap-3 p-4">
      {rows.map((row) => (
        <label key={row} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm font-medium text-slate-700">
          {row}
          <input type="checkbox" defaultChecked className="h-4 w-4 rounded border-slate-300 text-brand-600" />
        </label>
      ))}
    </div>
  );
}

function TableCard({ title, headers, rows }: { title: string; headers: string[]; rows: ReactNode[][] }) {
  return (
    <Card title={title}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>{headers.map((header) => <th key={header} className="px-5 py-3 font-semibold">{header}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row, rowIndex) => (
              <tr key={`${title}-${rowIndex}`} className="hover:bg-slate-50">
                {row.map((cell, index) => (
                  <td key={`${title}-${rowIndex}-${index}`} className={cx("px-5 py-4", index === 0 ? "font-semibold text-slate-900" : "text-slate-600")}>
                    {typeof cell === "string" && Object.getOwnPropertyDescriptor(statusStyles, cell)?.value ? <Badge>{cell}</Badge> : cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function ChartBars({ data }: { data: Array<[string, number]> }) {
  const max = Math.max(1, ...data.map(([, value]) => value));
  return (
    <div className="grid gap-4 p-5">
      {data.map(([label, value]) => (
        <div key={label} className="grid gap-2">
          <div className="flex items-center justify-between text-sm">
            <span className="font-medium text-slate-700">{label}</span>
            <span className="font-bold text-slate-900">{value}</span>
          </div>
          <div className="h-3 rounded-full bg-slate-100">
            <div className="h-3 rounded-full bg-brand-500" style={{ width: `${(value / max) * 100}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function SidePanel({
  panel,
  close,
  patients,
  providers,
  saving,
  onCreatePatient,
  onUpdatePatient,
  onCreateAppointment,
  onCreateProduct,
  onCreateNote,
  editingPatient,
}: {
  panel: PanelKey;
  close: () => void;
  patients: Patient[];
  providers: Provider[];
  saving: boolean;
  onCreatePatient: (payload: PanelSubmitPayload) => Promise<void>;
  onUpdatePatient: (payload: PanelSubmitPayload) => Promise<void>;
  onCreateAppointment: (payload: PanelSubmitPayload) => Promise<void>;
  onCreateProduct: (payload: PanelSubmitPayload) => Promise<void>;
  onCreateNote: (payload: PanelSubmitPayload) => Promise<void>;
  editingPatient?: Patient;
}) {
  if (!panel) return null;

  const titleByPanel = {
    patient: "Nuevo paciente",
    patientEdit: "Editar paciente",
    appointment: "Nueva cita",
    product: "Nuevo producto o servicio",
    note: "Nota rapida",
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button className="flex-1 bg-slate-900/30" aria-label="Cerrar panel" onClick={close} />
      <aside className="flex h-full w-full max-w-lg flex-col bg-white shadow-xl">
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5">
          <h2 className="text-lg font-bold text-slate-900">{Object.getOwnPropertyDescriptor(titleByPanel, panel)?.value as string}</h2>
          <HeaderAction label="Cerrar" icon={<X className="h-4 w-4" />} onClick={close} />
        </div>
        <div className="flex-1 overflow-y-auto p-5">
          {panel === "patient" && <PatientForm saving={saving} onSubmit={onCreatePatient} onCancel={close} />}
          {panel === "patientEdit" && editingPatient && <PatientForm saving={saving} onSubmit={onUpdatePatient} initialPatient={editingPatient} onCancel={close} />}
          {panel === "appointment" && <AppointmentForm patients={patients} providers={providers} saving={saving} onSubmit={onCreateAppointment} />}
          {panel === "product" && <ProductForm saving={saving} onSubmit={onCreateProduct} />}
          {panel === "note" && <NoteForm patients={patients} providers={providers} saving={saving} onSubmit={onCreateNote} />}
        </div>
      </aside>
    </div>
  );
}

function PatientForm({ saving, onSubmit, onCancel, initialPatient }: { saving: boolean; onSubmit: (payload: PanelSubmitPayload) => Promise<void>; onCancel: () => void; initialPatient?: Patient }) {
  const [photoPreview, setPhotoPreview] = useState<string | null>(apiAssetUrl(initialPatient?.photoUrl) || null);
  const [photoName, setPhotoName] = useState("");
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const photoInputId = `patient-photo-${initialPatient?.id ?? "new"}`;
  const [form, setForm] = useState({
    firstName: initialPatient?.firstName ?? initialPatient?.name.split(" ")[0] ?? "",
    lastName: initialPatient?.lastName ?? initialPatient?.name.split(" ").slice(1).join(" ") ?? "",
    patientGroup: initialPatient?.group ?? "",
    documentType: initialPatient?.documentType ?? "DNI",
    documentId: initialPatient?.documentId ?? initialPatient?.document.replace(/^\D+\s?/, "") ?? "",
    birthDate: initialPatient?.birthDateIso ?? "",
    sex: initialPatient?.sex ?? "",
    phone: initialPatient?.phone ?? "",
    noPhone: "false",
    email: initialPatient?.email ?? "",
    address: initialPatient?.address ?? "",
    country: "Peru",
    state: "",
    city: "",
    postalCode: "",
    exteriorNumber: "",
    interiorNumber: "",
    emergencyContact: initialPatient?.emergencyContact ?? "",
    emergencyPhone: initialPatient?.emergencyPhone ?? "",
    acquisitionSource: initialPatient?.source ?? "WhatsApp",
    internalNotes: "",
    acceptWhatsApp: "true",
    sendWelcomeEmail: "true",
  });
  const update = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onSubmit({ ...form, photoFile });
  };
  const handlePhoto = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setPhotoFile(file);
    setPhotoName(file.name);
    const reader = new FileReader();
    reader.onload = () => setPhotoPreview(String(reader.result));
    reader.readAsDataURL(file);
  };

  return (
    <form className="grid gap-6" onSubmit={submit}>
      <div className="grid gap-5 lg:grid-cols-[220px_1fr]">
        <aside className="grid content-start gap-4">
          <div className="grid justify-items-center gap-3 rounded-lg bg-slate-50 p-5">
            <div className="flex h-28 w-28 items-center justify-center overflow-hidden rounded-full bg-slate-200 text-3xl font-bold text-white">
              {photoPreview ? <img src={photoPreview} alt="Foto del paciente" className="h-full w-full object-cover" /> : <>{(form.firstName[0] || "P")}{(form.lastName[0] || "")}</>}
            </div>
            <input id={photoInputId} type="file" accept="image/*" className="sr-only" onChange={handlePhoto} />
            <label htmlFor={photoInputId} className="inline-flex h-10 cursor-pointer items-center justify-center gap-2 rounded-md border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50">
              <Upload className="h-4 w-4" />Adjuntar foto
            </label>
            {photoName && <p className="text-center text-xs text-slate-500">{photoName}</p>}
          </div>
          <div className="rounded-lg border border-amber-100 bg-amber-50">
            <div className="border-b border-amber-100 px-4 py-3 text-xs font-bold uppercase text-slate-700">{t('notasInternas')}</div>
            <TextArea className="min-h-36 rounded-none border-0 bg-transparent focus:ring-0" value={form.internalNotes} onChange={(e) => update("internalNotes", e.target.value)} />
          </div>
          <div className="rounded-lg bg-brand-50 p-3 text-sm text-brand-700">{t('notasParaUsoInternoDeLaOrganiz')}</div>
        </aside>
        <section className="grid gap-5">
          <div>
            <h3 className="text-lg font-bold text-slate-900">{t('informacionGeneral')}</h3>
            <div className="mt-2 border-t border-slate-200 pt-4" />
          </div>
          <Field label="Grupo de pacientes"><Input value={form.patientGroup} onChange={(e) => update("patientGroup", e.target.value)} /></Field>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Nombre(s) *"><Input value={form.firstName} onChange={(e) => update("firstName", e.target.value)} required /></Field>
            <Field label="Apellido(s) *"><Input value={form.lastName} onChange={(e) => update("lastName", e.target.value)} required /></Field>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Fecha de nacimiento *"><Input type="date" value={form.birthDate} onChange={(e) => update("birthDate", e.target.value)} required /></Field>
            <Field label="Sexo *">
              <select value={form.sex} onChange={(e) => update("sex", e.target.value)} required className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
                <option value="">{t('seleccione')}</option>
                <option>{t('femenino')}</option>
                <option>{t('masculino')}</option>
                <option>{t('otro')}</option>
              </select>
            </Field>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Email *"><Input type="email" value={form.email} onChange={(e) => update("email", e.target.value)} /></Field>
            <Field label="Telefono movil *"><Input value={form.phone} onChange={(e) => update("phone", e.target.value)} disabled={form.noPhone === "true"} placeholder="+51" /></Field>
          </div>
          <Toggle checked={form.noPhone === "true"} onChange={(checked) => update("noPhone", String(checked))} label="Sin celular" />
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Tipo de identificacion">
              <select value={form.documentType} onChange={(e) => update("documentType", e.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
                <option>{t('dni')}</option>
                <option>CE</option>
                <option>{t('pasaporte')}</option>
                <option>{t('curp')}</option>
                <option>{t('otro')}</option>
              </select>
            </Field>
            <Field label="Numero de Identidad Personal"><Input value={form.documentId} onChange={(e) => update("documentId", e.target.value)} required /></Field>
          </div>
          <Field label="Telefono"><Input value={form.emergencyPhone} onChange={(e) => update("emergencyPhone", e.target.value)} /></Field>
          <div className="grid gap-2">
            <Toggle checked={form.acceptWhatsApp === "true"} onChange={(checked) => update("acceptWhatsApp", String(checked))} label="El paciente acepta recibir recordatorios y mensajes por WhatsApp" />
            <Toggle checked={form.sendWelcomeEmail === "true"} onChange={(checked) => update("sendWelcomeEmail", String(checked))} label="Mandar correo de bienvenida en su primer cita" />
          </div>
        </section>
      </div>
      <Card title="Informacion Demografica">
        <div className="grid gap-4 p-5">
          <Field label="Direccion"><Input value={form.address} onChange={(e) => update("address", e.target.value)} /></Field>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Pais"><Input value={form.country} onChange={(e) => update("country", e.target.value)} /></Field>
            <Field label="Estado"><Input value={form.state} onChange={(e) => update("state", e.target.value)} /></Field>
            <Field label="Ciudad"><Input value={form.city} onChange={(e) => update("city", e.target.value)} /></Field>
            <Field label="Codigo Postal"><Input value={form.postalCode} onChange={(e) => update("postalCode", e.target.value)} /></Field>
            <Field label="Numero exterior"><Input value={form.exteriorNumber} onChange={(e) => update("exteriorNumber", e.target.value)} /></Field>
            <Field label="Numero interior"><Input value={form.interiorNumber} onChange={(e) => update("interiorNumber", e.target.value)} /></Field>
          </div>
          <Field label="Contacto de emergencia"><Input value={form.emergencyContact} onChange={(e) => update("emergencyContact", e.target.value)} /></Field>
          <Field label="Canal de adquisicion"><Input value={form.acquisitionSource} onChange={(e) => update("acquisitionSource", e.target.value)} placeholder="WhatsApp, referido, Google" /></Field>
        </div>
      </Card>
      <div className="flex justify-end gap-3">
        <SecondaryButton type="button" onClick={onCancel}>{t('cancelar')}</SecondaryButton>
        <PrimaryButton type="submit" disabled={saving} icon={<Users className="h-4 w-4" />}>{saving ? "Guardando..." : initialPatient ? "Guardar cambios" : "Guardar paciente"}</PrimaryButton>
      </div>
    </form>
  );
}

function AppointmentForm({ patients, providers, saving, onSubmit, compact = false }: { patients: Patient[]; providers: Provider[]; saving: boolean; onSubmit: (payload: PanelSubmitPayload) => Promise<void>; compact?: boolean }) {
  const [form, setForm] = useState({
    patientId: String(patients[0]?.id ?? 1),
    providerId: String(providers[0]?.id ?? 1),
    date: toInputDate(),
    time: "09:00",
    duration: "30",
    status: "programada",
    type: "presencial",
    reason: "",
  });
  const update = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onSubmit(form);
  };

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <Field label="Paciente">
        <select value={form.patientId} onChange={(event) => update("patientId", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
          {patients.map((patient) => <option key={patient.id} value={patient.id}>{patient.name}</option>)}
        </select>
      </Field>
      <Field label="Profesional">
        <select value={form.providerId} onChange={(event) => update("providerId", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
          {providers.map((provider) => <option key={provider.id} value={provider.id}>{provider.name} - {provider.specialty}</option>)}
        </select>
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Fecha"><Input type="date" value={form.date} onChange={(e) => update("date", e.target.value)} required /></Field>
        <Field label="Hora"><Input type="time" value={form.time} onChange={(e) => update("time", e.target.value)} required /></Field>
      </div>
      <div className={cx("grid gap-3", compact ? "" : "md:grid-cols-2")}>
        <Field label="Duracion"><Input type="number" value={form.duration} onChange={(e) => update("duration", e.target.value)} placeholder="30" /></Field>
        <Field label="Estado">
          <select value={form.status} onChange={(event) => update("status", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
            {["programada", "confirmada", "llego", "en_atencion", "atendida", "no_asistio", "cancelada"].map((status) => <option key={status} value={status}>{status}</option>)}
          </select>
        </Field>
      </div>
      <Field label="Tipo">
        <select value={form.type} onChange={(event) => update("type", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
          <option value="presencial">{t('presencial')}</option>
          <option value="teleconsulta">{t('teleconsulta')}</option>
          <option value="domicilio">{t('domicilio')}</option>
        </select>
      </Field>
      <Field label="Motivo"><TextArea value={form.reason} onChange={(e) => update("reason", e.target.value)} placeholder="Motivo de consulta" /></Field>
      <PrimaryButton type="submit" disabled={saving} icon={<Calendar className="h-4 w-4" />}>{saving ? "Guardando..." : "Guardar cita"}</PrimaryButton>
    </form>
  );
}

function ProductForm({ saving, onSubmit }: { saving: boolean; onSubmit: (payload: PanelSubmitPayload) => Promise<void> }) {
  const [form, setForm] = useState({ sku: "", name: "", category: "servicio", price: "0", branch: "Sede Central", stock: "" });
  const update = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onSubmit(form);
  };

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <Field label="SKU"><Input value={form.sku} onChange={(e) => update("sku", e.target.value)} required /></Field>
      <Field label="Nombre"><Input value={form.name} onChange={(e) => update("name", e.target.value)} required /></Field>
      <Field label="Categoria"><Input value={form.category} onChange={(e) => update("category", e.target.value)} placeholder="servicio, procedimiento, medicamento" /></Field>
      <Field label="Precio"><Input type="number" step="0.01" value={form.price} onChange={(e) => update("price", e.target.value)} /></Field>
      <Field label="Sucursal"><Input value={form.branch} onChange={(e) => update("branch", e.target.value)} placeholder="Sede Central" /></Field>
      <Field label="Inventario"><Input value={form.stock} onChange={(e) => update("stock", e.target.value)} placeholder="Opcional" /></Field>
      <PrimaryButton type="submit" disabled={saving} icon={<Package className="h-4 w-4" />}>{saving ? "Guardando..." : "Guardar item"}</PrimaryButton>
    </form>
  );
}

function NoteForm({ patients, providers, saving, onSubmit }: { patients: Patient[]; providers: Provider[]; saving: boolean; onSubmit: (payload: PanelSubmitPayload) => Promise<void> }) {
  const [form, setForm] = useState({
    patientId: String(patients[0]?.id ?? 1),
    providerId: String(providers[0]?.id ?? 1),
    noteType: "soap_evolucion",
    subjective: "",
    objective: "",
    assessment: "",
    plan: "",
    content: "",
  });
  const update = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const soapContent = [
      `S - Subjetivo: ${form.subjective || "Sin registro"}`,
      `O - Objetivo: ${form.objective || "Sin registro"}`,
      `A - Analisis/Diagnostico: ${form.assessment || "Sin registro"}`,
      `P - Plan: ${form.plan || "Sin registro"}`,
      form.content ? `Nota adicional: ${form.content}` : "",
    ].filter(Boolean).join("\n\n");
    void onSubmit({ ...form, content: soapContent });
  };

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <Field label="Paciente">
        <select value={form.patientId} onChange={(event) => update("patientId", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
          {patients.map((patient) => <option key={patient.id} value={patient.id}>{patient.name}</option>)}
        </select>
      </Field>
      <Field label="Profesional">
        <select value={form.providerId} onChange={(event) => update("providerId", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
          {providers.map((provider) => <option key={provider.id} value={provider.id}>{provider.name} - {provider.specialty}</option>)}
        </select>
      </Field>
      <Field label="Tipo de nota">
        <select value={form.noteType} onChange={(event) => update("noteType", event.target.value)} className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900">
          <option value="soap_evolucion">{t('evolucionSoap')}</option>
          <option value="indicacion">{t('indicacionMedica')}</option>
          <option value="soporte">{t('soporte')}</option>
        </select>
      </Field>
      <div className="rounded-lg border border-slate-200">
        <div className="border-b border-slate-100 px-4 py-3 text-sm font-bold text-slate-900">{t('miniHclEvolucionSoap')}</div>
        <div className="grid gap-4 p-4">
          <Field label="S - Subjetivo"><TextArea value={form.subjective} onChange={(e) => update("subjective", e.target.value)} placeholder="Motivo, sintomas, evolucion referida por el paciente..." /></Field>
          <Field label="O - Objetivo"><TextArea value={form.objective} onChange={(e) => update("objective", e.target.value)} placeholder="Signos vitales, examen fisico, hallazgos y resultados..." /></Field>
          <Field label="A - Analisis / diagnostico"><TextArea value={form.assessment} onChange={(e) => update("assessment", e.target.value)} placeholder="Impresion diagnostica, CIE-10, diferenciales, riesgos..." /></Field>
          <Field label="P - Plan"><TextArea value={form.plan} onChange={(e) => update("plan", e.target.value)} placeholder="Tratamiento, receta, ordenes, control, signos de alarma..." /></Field>
        </div>
      </div>
      <Field label="Nota adicional"><TextArea value={form.content} onChange={(e) => update("content", e.target.value)} placeholder="Texto libre opcional" /></Field>
      <PrimaryButton type="submit" disabled={saving} icon={<FileText className="h-4 w-4" />}>{saving ? "Guardando..." : "Guardar nota"}</PrimaryButton>
    </form>
  );
}

function App() {
  const [authenticated, setAuthenticated] = useState(Boolean(localStorage.getItem("delmatAccessToken")));
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(getStoredCurrentUser());
  const [loginLoading, setLoginLoading] = useState(false);
  const [panelSaving, setPanelSaving] = useState(false);
  const [notice, setNotice] = useState<AppNotice | null>(null);
  const [activeView, setActiveView] = useState<ViewKey>("dashboard");
  const [selectedPatientId, setSelectedPatientId] = useState(1);
  const [editingPatientId, setEditingPatientId] = useState<number | null>(null);
  const [panel, setPanel] = useState<PanelKey>(null);
  const [patientRows, setPatientRows] = useState<Patient[]>(patients);
  const [providerRows, setProviderRows] = useState<Provider[]>(providers);
  const [appointmentRows, setAppointmentRows] = useState<Appointment[]>(appointments);
  const [productRows, setProductRows] = useState<Product[]>(products);
  const [clinicalNoteRows, setClinicalNoteRows] = useState<ClinicalNote[]>([]);
  const [selectedPatientSummary, setSelectedPatientSummary] = useState<PatientSummaryData | null>(null);
  const [dashboardOverview, setDashboardOverview] = useState<DashboardOverview | null>(null);
  const [invoiceRows, setInvoiceRows] = useState<RawRecord[]>([]);
  const [paymentRows, setPaymentRows] = useState<RawRecord[]>([]);
  const [cashSessionRows, setCashSessionRows] = useState<RawRecord[]>([]);
  const [leadRows, setLeadRows] = useState<RawRecord[]>([]);
  const [campaignRows, setCampaignRows] = useState<RawRecord[]>([]);
  const [messageRows, setMessageRows] = useState<RawRecord[]>([]);
  const [admissionRows, setAdmissionRows] = useState<RawRecord[]>([]);
  const [bedRows, setBedRows] = useState<BedRow[]>(beds);
  const [imagingStudyRows, setImagingStudyRows] = useState<ImagingStudyRow[]>(imagingStudies);
  const [clinicalTemplateRows, setClinicalTemplateRows] = useState<ClinicalTemplateRow[]>(clinicalTemplates);
  const [supportTicketRows, setSupportTicketRows] = useState<RawRecord[]>([]);
  const [aiRuntimeSettingRows, setAiRuntimeSettingRows] = useState<AiRuntimeRow[]>(aiRuntimeRows);

  const patientLookup = useMemo(() => new Map(patientRows.map((patient) => [patient.id, patient])), [patientRows]);
  const providerLookup = useMemo(() => new Map(providerRows.map((provider) => [provider.id, provider])), [providerRows]);
  const selectedPatient = useMemo(() => patientRows.find((patient) => patient.id === selectedPatientId) ?? patientRows[0] ?? patients[0], [patientRows, selectedPatientId]);
  const editingPatient = useMemo(() => patientRows.find((patient) => patient.id === editingPatientId), [patientRows, editingPatientId]);
  const selectedPatientNotes = useMemo(() => clinicalNoteRows.filter((note) => note.patientId === selectedPatient.id), [clinicalNoteRows, selectedPatient.id]);
  const responsibleUserId = currentUser?.id || Number(providerRows[0]?.id) || 1;

  const loadCoreData = async () => {
    try {
      const patientsResponse = await apiFetch("/api/patients");
      if (!patientsResponse.ok) throw new Error("No se pudo cargar pacientes");
      const rawPatients = await patientsResponse.json();
      const loadedPatients = Array.isArray(rawPatients) && rawPatients.length ? rawPatients.map(mapApiPatient) : patients;
      const loadedLookup = new Map(loadedPatients.map((patient) => [patient.id, patient]));
      setPatientRows(loadedPatients);
      if (!loadedLookup.has(selectedPatientId)) setSelectedPatientId(loadedPatients[0]?.id ?? 1);

      const [
        appointmentsResponse,
        productsResponse,
        notesResponse,
        overviewResponse,
        invoicesResponse,
        paymentsResponse,
        cashSessionsResponse,
        leadsResponse,
        campaignsResponse,
        messagesResponse,
        admissionsResponse,
        bedsResponse,
        imagingStudiesResponse,
        templatesResponse,
        supportTicketsResponse,
        aiRuntimeResponse,
        usersResponse,
      ] = await Promise.all([
        apiFetch("/api/appointments"),
        apiFetch("/api/products-services"),
        apiFetch("/api/clinical-notes"),
        apiFetch("/api/reports/overview"),
        apiFetch("/api/invoices"),
        apiFetch("/api/payments"),
        apiFetch("/api/cash-sessions"),
        apiFetch("/api/leads"),
        apiFetch("/api/marketing-campaigns"),
        apiFetch("/api/messages"),
        apiFetch("/api/hospital-admissions"),
        apiFetch("/api/beds"),
        apiFetch("/api/imaging/studies"),
        apiFetch("/api/clinical-templates"),
        apiFetch("/api/support-tickets"),
        apiFetch("/api/ai-runtime-settings"),
        apiFetch("/api/users"),
      ]);

      let loadedProviders = providerRows;
      if (usersResponse.ok) {
        const rawUsers = await usersResponse.json();
        loadedProviders = Array.isArray(rawUsers) ? mapApiProviders(rawUsers) : providers;
        setProviderRows(loadedProviders);
      }
      const loadedProviderLookup = new Map(loadedProviders.map((provider) => [provider.id, provider]));

      if (appointmentsResponse.ok) {
        const rawAppointments = await appointmentsResponse.json();
        setAppointmentRows(Array.isArray(rawAppointments) ? rawAppointments.map((appointment) => mapApiAppointment(appointment, loadedLookup, loadedProviderLookup)) : appointments);
      }
      if (productsResponse.ok) {
        const rawProducts = await productsResponse.json();
        setProductRows(Array.isArray(rawProducts) ? rawProducts.map(mapApiProduct) : products);
      }
      if (notesResponse.ok) {
        const rawNotes = await notesResponse.json();
        setClinicalNoteRows(Array.isArray(rawNotes) ? rawNotes.map(mapApiClinicalNote) : []);
      }
      if (overviewResponse.ok) setDashboardOverview(await overviewResponse.json());
      if (invoicesResponse.ok) {
        const rawInvoices = await invoicesResponse.json();
        setInvoiceRows(Array.isArray(rawInvoices) ? rawInvoices : []);
      }
      if (paymentsResponse.ok) {
        const rawPayments = await paymentsResponse.json();
        setPaymentRows(Array.isArray(rawPayments) ? rawPayments : []);
      }
      if (cashSessionsResponse.ok) {
        const rawSessions = await cashSessionsResponse.json();
        setCashSessionRows(Array.isArray(rawSessions) ? rawSessions : []);
      }
      if (leadsResponse.ok) {
        const rawLeads = await leadsResponse.json();
        setLeadRows(Array.isArray(rawLeads) ? rawLeads : []);
      }
      if (campaignsResponse.ok) {
        const rawCampaigns = await campaignsResponse.json();
        setCampaignRows(Array.isArray(rawCampaigns) ? rawCampaigns : []);
      }
      if (messagesResponse.ok) {
        const rawMessages = await messagesResponse.json();
        setMessageRows(Array.isArray(rawMessages) ? rawMessages : []);
      }
      if (admissionsResponse.ok) {
        const rawAdmissions = await admissionsResponse.json();
        setAdmissionRows(Array.isArray(rawAdmissions) ? rawAdmissions : []);
      }
      if (bedsResponse.ok) {
        const rawBeds = await bedsResponse.json();
        setBedRows(Array.isArray(rawBeds) ? rawBeds.map((bed) => mapApiBed(bed, loadedLookup)) : beds);
      }
      if (imagingStudiesResponse.ok) {
        const rawStudies = await imagingStudiesResponse.json();
        setImagingStudyRows(Array.isArray(rawStudies) ? rawStudies.map((study) => mapApiImagingStudy(study, loadedLookup)) : imagingStudies);
      }
      if (templatesResponse.ok) {
        const rawTemplates = await templatesResponse.json();
        setClinicalTemplateRows(Array.isArray(rawTemplates) ? rawTemplates.map(mapApiClinicalTemplate) : clinicalTemplates);
      }
      if (supportTicketsResponse.ok) {
        const rawTickets = await supportTicketsResponse.json();
        setSupportTicketRows(Array.isArray(rawTickets) ? rawTickets : []);
      }
      if (aiRuntimeResponse.ok) {
        const rawRuntime = await aiRuntimeResponse.json();
        setAiRuntimeSettingRows(Array.isArray(rawRuntime) ? rawRuntime.map(mapApiAiRuntime) : aiRuntimeRows);
      }
      setNotice({ tone: "ok", message: "Datos cargados desde el backend." });
    } catch {
      setNotice({ tone: "warn", message: "No se pudo conectar con el backend. La pantalla muestra datos locales de respaldo, pero guardar requiere API activa." });
    }
  };

  useEffect(() => {
    if (authenticated) void loadCoreData();
  }, [authenticated]);

  useEffect(() => {
    if (!authenticated || !selectedPatientId) return;
    const loadSummary = async () => {
      try {
        const response = await apiFetch(`/api/patients/${selectedPatientId}/summary`);
        if (!response.ok) throw new Error("No se pudo cargar resumen");
        setSelectedPatientSummary(await response.json());
      } catch {
        setSelectedPatientSummary(null);
      }
    };
    void loadSummary();
  }, [authenticated, selectedPatientId]);

  const handleLogin = async (email: string, password: string) => {
    setLoginLoading(true);
    setNotice(null);
    try {
      const response = await apiFetch("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      if (!response.ok) throw new Error("Credenciales invalidas");
      const payload = await response.json();
      localStorage.setItem("delmatAccessToken", payload.access_token);
      const mappedUser = mapCurrentUser(payload.user);
      if (mappedUser) {
        localStorage.setItem("delmatCurrentUser", JSON.stringify(mappedUser));
        setCurrentUser(mappedUser);
      }
      setAuthenticated(true);
      setNotice({ tone: "ok", message: `Sesion iniciada como ${payload.user?.full_name ?? email}` });
    } catch {
      setNotice({ tone: "error", message: "No se pudo iniciar sesion contra el backend. Verifique API URL, usuario y contrasena." });
    } finally {
      setLoginLoading(false);
    }
  };

  const submitPanel = async (task: () => Promise<void>, successMessage: string) => {
    setPanelSaving(true);
    try {
      await task();
      setPanel(null);
      setNotice({ tone: "ok", message: successMessage });
    } catch (error) {
      setNotice({ tone: "error", message: error instanceof Error ? error.message : "No se pudo guardar. Revise que el backend FastAPI este activo y que los datos sean validos." });
    } finally {
      setPanelSaving(false);
    }
  };

  const patientPayload = (payload: PanelSubmitPayload) => ({
    first_name: payload.firstName,
    last_name: payload.lastName,
    document_type: payload.documentType || "DNI",
    document_id: payload.documentId,
    birth_date: payload.birthDate || null,
    sex: payload.sex || null,
    phone: payload.noPhone === "true" ? null : payload.phone || null,
    email: payload.email || null,
    address: [payload.address, payload.exteriorNumber, payload.interiorNumber, payload.city, payload.state, payload.country, payload.postalCode].filter(Boolean).join(", ") || null,
    emergency_contact_name: payload.emergencyContact || null,
    emergency_contact_phone: payload.emergencyPhone || null,
    acquisition_source: payload.acquisitionSource || null,
  });

  const uploadPatientPhoto = async (patientId: number, photoFile?: File | null) => {
    if (!(photoFile instanceof File)) return null;
    const body = new FormData();
    body.append("file", photoFile);
    if (responsibleUserId) body.append("uploaded_by_id", String(responsibleUserId));
    const response = await apiFetch(`/api/patients/${patientId}/photo`, { method: "POST", body });
    await requireOk(response, "No se pudo subir la foto del paciente");
    const payload = await response.json();
    return mapApiPatient(payload.patient);
  };

  const createPatient = (payload: PanelSubmitPayload) => submitPanel(async () => {
    const response = await apiFetch("/api/patients", {
      method: "POST",
      body: JSON.stringify(patientPayload(payload)),
    });
    await requireOk(response, "No se pudo crear paciente");
    const created = mapApiPatient(await response.json());
    const withPhoto = await uploadPatientPhoto(created.id, payload.photoFile) ?? created;
    setPatientRows((current) => [withPhoto, ...current.filter((patient) => patient.id !== withPhoto.id)]);
    setSelectedPatientId(withPhoto.id);
    setActiveView("patientProfile");
  }, "Paciente guardado en la base de datos.");

  const updatePatient = (payload: PanelSubmitPayload) => submitPanel(async () => {
    if (!editingPatientId) throw new Error("No hay paciente seleccionado");
    const response = await apiFetch(`/api/patients/${editingPatientId}`, {
      method: "PATCH",
      body: JSON.stringify(patientPayload(payload)),
    });
    await requireOk(response, "No se pudo actualizar paciente");
    const updated = mapApiPatient(await response.json());
    const withPhoto = await uploadPatientPhoto(updated.id, payload.photoFile) ?? updated;
    setPatientRows((current) => current.map((patient) => patient.id === withPhoto.id ? withPhoto : patient));
    setSelectedPatientId(withPhoto.id);
    setEditingPatientId(null);
    setActiveView("patientProfile");
  }, "Paciente actualizado en la base de datos.");

  const createAppointment = (payload: PanelSubmitPayload) => submitPanel(async () => {
    const duration = Number(payload.duration || 30);
    const startTime = `${payload.date}T${payload.time || "08:00"}:00`;
    const endTime = addMinutesToLocalDateTime(payload.date, payload.time || "08:00", duration);
    const response = await apiFetch("/api/appointments", {
      method: "POST",
      body: JSON.stringify({
        patient_id: Number(payload.patientId),
        provider_id: payload.providerId ? Number(payload.providerId) : null,
        start_time: startTime,
        end_time: endTime,
        duration_minutes: duration,
        status: payload.status || "programada",
        appointment_type: payload.type || "presencial",
        reason: payload.reason || null,
      }),
    });
    await requireOk(response, "No se pudo crear cita");
    const created = mapApiAppointment(await response.json(), patientLookup, providerLookup);
    setAppointmentRows((current) => [created, ...current.filter((appointment) => appointment.id !== created.id)]);
    setActiveView("schedule");
  }, "Cita guardada y visible en agenda.");

  const createProduct = (payload: PanelSubmitPayload) => submitPanel(async () => {
    const response = await apiFetch("/api/products-services", {
      method: "POST",
      body: JSON.stringify({
        sku: payload.sku,
        name: payload.name,
        category: payload.category || "servicio",
        price: payload.price || "0",
        requires_inventory: Boolean(payload.stock),
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear producto");
    const created = mapApiProduct(await response.json());
    setProductRows((current) => [created, ...current.filter((product) => product.id !== created.id)]);
    setActiveView("products");
  }, "Producto o servicio guardado.");

  const createNote = (payload: PanelSubmitPayload) => submitPanel(async () => {
    const response = await apiFetch("/api/clinical-notes", {
      method: "POST",
      body: JSON.stringify({
        patient_id: Number(payload.patientId),
        provider_id: Number(payload.providerId || responsibleUserId),
        note_type: payload.noteType || "evolucion",
        content: payload.content,
        rich_text: {
          source: "delmat-web",
          sections: ["soap", "diagnosticos", "ordenes", "receta"],
          soap: {
            subjective: payload.subjective || "",
            objective: payload.objective || "",
            assessment: payload.assessment || "",
            plan: payload.plan || "",
          },
        },
      }),
    });
    await requireOk(response, "No se pudo guardar nota");
    const created = mapApiClinicalNote(await response.json());
    setClinicalNoteRows((current) => [created, ...current.filter((note) => note.id !== created.id)]);
    setSelectedPatientId(created.patientId);
    setActiveView("clinicalRecord");
  }, "Evolucion clinica guardada con auditoria.");

  if (!authenticated) {
    return <LoginScreen onLogin={handleLogin} loading={loginLoading} notice={notice} />;
  }

  const selectPatient = (id: number) => {
    setSelectedPatientId(id);
    setActiveView("patientProfile");
  };

  const editPatient = (id: number) => {
    setEditingPatientId(id);
    setPanel("patientEdit");
  };

  const deletePatient = async (id: number) => {
    if (!window.confirm("Desea anular este paciente? No se elimina definitivamente; queda auditoria.")) return;
    try {
      const response = await apiFetch(`/api/patients/${id}`, { method: "DELETE" });
      if (!response.ok) throw new Error("No se pudo anular");
      setPatientRows((current) => current.filter((patient) => patient.id !== id));
      if (selectedPatientId === id) setSelectedPatientId(patientRows.find((patient) => patient.id !== id)?.id ?? 1);
      setNotice({ tone: "ok", message: "Paciente anulado logicamente con auditoria." });
    } catch {
      setNotice({ tone: "error", message: "No se pudo anular paciente. Verifique backend y permisos." });
    }
  };

  const startConsultation = async (id: number) => {
    setSelectedPatientId(id);
    try {
      const response = await apiFetch("/api/consultations", {
        method: "POST",
        body: JSON.stringify({ patient_id: id, provider_id: responsibleUserId, status: "en_atencion", chief_complaint: "Consulta iniciada desde pacientes" }),
      });
      if (!response.ok) throw new Error("No se pudo iniciar consulta");
      setNotice({ tone: "ok", message: "Consulta iniciada y vinculada al paciente." });
    } catch {
      setNotice({ tone: "warn", message: "Se abre la historia clinica; la consulta no pudo crearse porque el backend no respondio." });
    } finally {
      setActiveView("clinicalRecord");
    }
  };

  const runBackendAction = async (task: () => Promise<void>, successMessage: string) => {
    try {
      await task();
      await loadCoreData();
      setNotice({ tone: "ok", message: successMessage });
    } catch (error) {
      setNotice({ tone: "error", message: error instanceof Error ? error.message : "La accion no se completo. Verifique backend, permisos y configuracion requerida." });
    }
  };

  const createDraftInvoice = () => runBackendAction(async () => {
    const suffix = String(Date.now()).slice(-6);
    const response = await apiFetch("/api/invoices", {
      method: "POST",
      body: JSON.stringify({
        patient_id: selectedPatient.id,
        number: `B001-${suffix}`,
        status: "pendiente",
        subtotal: 0,
        tax: 0,
        total: 0,
        balance: 0,
        line_items: [],
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear factura");
  }, "Factura borrador creada en /api/invoices. Complete conceptos y totales antes de emitir comprobante electronico.");

  const registerInvoicePayment = () => {
    const invoice = invoiceRows.find((row) => Number(row.balance ?? row.total ?? 0) > 0) ?? invoiceRows[0];
    if (!invoice) {
      setNotice({ tone: "warn", message: "No hay facturas disponibles para registrar pago. Cree una factura primero." });
      return;
    }
    const amount = Number(invoice.balance ?? invoice.total ?? 0);
    if (!Number.isFinite(amount) || amount <= 0) {
      setNotice({ tone: "warn", message: "La factura seleccionada no tiene saldo pendiente. Ajuste sus conceptos antes de registrar pago." });
      return;
    }
    void runBackendAction(async () => {
      const response = await apiFetch("/api/payments", {
        method: "POST",
        body: JSON.stringify({
          invoice_id: invoice.id,
          patient_id: Number(invoice.patient_id ?? selectedPatient.id),
          amount,
          method: "efectivo",
          reference: `WEB-${Date.now()}`,
          status: "confirmado",
        }),
      });
      if (!response.ok) throw new Error("No se pudo registrar pago");
    }, "Pago registrado en /api/payments y listo para ticketera.");
  };

  const createCashSession = () => runBackendAction(async () => {
    const response = await apiFetch("/api/cash-sessions", {
      method: "POST",
      body: JSON.stringify({
        branch_id: 1,
        opened_by_id: responsibleUserId,
        status: "abierta",
        opening_amount: 0,
        expected_amount: paymentRows.reduce((total, payment) => total + Number(payment.amount ?? 0), 0),
        notes: "Sesion creada desde DelMat Web",
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear sesion de caja");
  }, "Sesion de caja abierta en /api/cash-sessions.");

  const createTicketPrintJob = () => runBackendAction(async () => {
    const payment = paymentRows[0];
    const response = await apiFetch("/api/print-jobs/tickets", {
      method: "POST",
      body: JSON.stringify({
        patient_id: Number(payment?.patient_id ?? selectedPatient.id),
        payment_id: payment?.id ? Number(payment.id) : null,
        cash_session_id: cashSessionRows[0]?.id ? Number(cashSessionRows[0].id) : null,
        requested_by_id: responsibleUserId,
        patient_name: patientLookup.get(Number(payment?.patient_id))?.name ?? selectedPatient.name,
        service_name: "Consulta medica",
        provider_name: "Profesional de salud",
        amount: Number(payment?.amount ?? 0),
        payment_method: payment?.method ?? "efectivo",
        ticket_number: `TCK-${String(Date.now()).slice(-6)}`,
        qr_payload: "DEL MAT QR PLACEHOLDER",
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear print job");
  }, "Print job ESC/POS creado en /api/print-jobs/tickets. La impresion fisica requiere servicio local.");

  const syncGoogleCalendar = (appointmentId?: number) => runBackendAction(async () => {
    const appointment = appointmentId ? appointmentRows.find((row) => row.id === appointmentId) : appointmentRows[0];
    const response = appointment?.id
      ? await apiFetch(`/api/appointments/${appointment.id}/sync-google`, {
        method: "POST",
        body: JSON.stringify({ google_calendar_id: "primary", create_meet: appointment.type === "teleconsulta", requested_by_id: responsibleUserId }),
      })
      : await apiFetch("/api/settings/google-calendar/test-sync", {
        method: "POST",
        body: JSON.stringify({ organization_id: 1, google_calendar_id: "primary", create_meet: true }),
      });
    if (!response.ok) throw new Error("No se pudo sincronizar Google Calendar");
    const payload = await response.json();
    const status = payload.sync_status ?? payload.status;
    if (["pending_credentials", "configuration_required", "error"].includes(status)) {
        throw new Error(`Google Calendar requiere configuracion real: ${status}`);
      }
    }, "Agenda sincronizada con Google Calendar/Meet.");

  const createLead = () => runBackendAction(async () => {
    const response = await apiFetch("/api/leads", {
      method: "POST",
      body: JSON.stringify({
        full_name: "Nuevo lead por completar",
        phone: "",
        acquisition_channel: "web",
        status: "nuevo",
        notes: "Creado desde CRM DelMat; editar datos de contacto.",
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear lead");
  }, "Lead creado en /api/leads.");

  const createMarketingCampaign = () => runBackendAction(async () => {
    const response = await apiFetch("/api/marketing-campaigns", {
      method: "POST",
      body: JSON.stringify({
        name: `Campana ${toInputDate()}`,
        channel: "email",
        segment: { source: "delmat-web", editable: true },
        status: "borrador",
        metrics: {},
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear campana");
  }, "Campana borrador creada. Configure SMTP/WhatsApp antes de enviar.");

  const createHospitalAdmission = () => runBackendAction(async () => {
    const response = await apiFetch("/api/hospital-admissions", {
      method: "POST",
      body: JSON.stringify({
        patient_id: selectedPatient.id,
        bed_id: 1,
        attending_physician_id: responsibleUserId,
        service: "Medicina interna",
        status: "admitido",
        reason: "Admision creada desde DelMat Web",
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear admision");
  }, "Admision hospitalaria creada y vinculada al paciente seleccionado.");

  const createClinicalTemplate = () => runBackendAction(async () => {
    const code = `plantilla-${String(Date.now()).slice(-6)}`;
    const response = await apiFetch("/api/clinical-templates", {
      method: "POST",
      body: JSON.stringify({
        code,
        name: "Plantilla editable",
        specialty: "Medicina general",
        description: "Plantilla creada desde DelMat Web",
        renderer: "openmrs-form-engine-compatible",
        schema_json: {
          sections: [
            { key: "motivo", label: "Motivo de consulta", type: "textarea" },
            { key: "antecedentes", label: "Antecedentes", type: "textarea" },
            { key: "examen", label: "Examen fisico", type: "textarea" },
            { key: "plan", label: "Plan", type: "rich-text" },
          ],
        },
        is_active: true,
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear plantilla");
  }, "Plantilla clinica creada en /api/clinical-templates.");

  const createSupportTicket = () => runBackendAction(async () => {
    const response = await apiFetch("/api/support-tickets", {
      method: "POST",
      body: JSON.stringify({
        module: activeView,
        category: "consulta administrativa",
        priority: "media",
        status: "abierto",
        subject: "Nuevo ticket desde DelMat Web",
        description: "Ticket creado por el modulo de soporte para seguimiento interno.",
        user_id: responsibleUserId,
      }),
    });
    if (!response.ok) throw new Error("No se pudo crear ticket");
  }, "Ticket creado en /api/support-tickets.");

  const exportReports = async () => {
    try {
      const response = await apiFetch("/api/reports/export", {
        method: "POST",
        body: JSON.stringify({ report_type: "overview" }),
      });
      await requireOk(response, "No se pudo exportar reporte");
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `delmat_reporte_${toInputDate()}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setNotice({ tone: "ok", message: "Reporte CSV generado desde /api/reports/export." });
    } catch (error) {
      setNotice({ tone: "error", message: error instanceof Error ? error.message : "No se pudo exportar el reporte." });
    }
  };

  const renderView = () => {
    switch (activeView) {
      case "dashboard":
        return <DashboardView overview={dashboardOverview} openPanel={setPanel} goTo={setActiveView} />;
      case "patients":
        return <PatientsView patients={patientRows} openPanel={setPanel} selectPatient={selectPatient} editPatient={editPatient} deletePatient={(id) => void deletePatient(id)} startConsultation={(id) => void startConsultation(id)} />;
      case "patientProfile":
        return <PatientProfileView patient={selectedPatient} summary={selectedPatientSummary} goToClinical={() => setActiveView("clinicalRecord")} editPatient={editPatient} startConsultation={(id) => void startConsultation(id)} />;
      case "clinicalRecord":
        return <ClinicalRecordView patient={selectedPatient} summary={selectedPatientSummary} notes={selectedPatientNotes} openPanel={setPanel} onSaved={loadCoreData} currentUser={currentUser} providers={providerRows} />;
      case "schedule":
        return <ScheduleView appointments={appointmentRows} patients={patientRows} providers={providerRows} saving={panelSaving} openPanel={setPanel} onCreateAppointment={createAppointment} onSyncGoogle={(appointmentId) => void syncGoogleCalendar(appointmentId)} />;
      case "consultations":
        return <ConsultationsView openPanel={setPanel} goTo={setActiveView} selectPatient={selectPatient} />;
      case "imagingAi":
        return <ImagingAiView patients={patientRows} providers={providerRows} studies={imagingStudyRows} currentUser={currentUser} onReload={loadCoreData} notify={setNotice} />;
      case "telemedicine":
        return <TelemedicineView />;
      case "billing":
        return <BillingView invoices={invoiceRows} patientLookup={patientLookup} onCreateDraft={() => void createDraftInvoice()} />;
      case "products":
        return <ProductsView products={productRows} openPanel={setPanel} />;
      case "cash":
        return <CashView payments={paymentRows} sessions={cashSessionRows} patientLookup={patientLookup} onRegisterPayment={registerInvoicePayment} onCreateSession={() => void createCashSession()} onPrintTicket={() => void createTicketPrintJob()} />;
      case "crm":
        return <CRMView leads={leadRows} onCreateLead={() => void createLead()} />;
      case "marketing":
        return <MarketingView campaigns={campaignRows} messages={messageRows} onCreateCampaign={() => void createMarketingCampaign()} />;
      case "hospitalization":
        return <HospitalizationView admissions={admissionRows} patientLookup={patientLookup} onCreateAdmission={() => void createHospitalAdmission()} />;
      case "beds":
        return <BedsView beds={bedRows} />;
      case "reports":
        return <ReportsView onExport={() => void exportReports()} />;
      case "analytics":
        return <AnalyticsView overview={dashboardOverview} />;
      case "clinicalTemplates":
        return <ClinicalTemplatesView templates={clinicalTemplateRows} onCreateTemplate={() => void createClinicalTemplate()} />;
      case "terminology":
        return <TerminologyCdssView />;
      case "aiRuntime":
        return <AiRuntimeView rows={aiRuntimeSettingRows} />;
      case "settings":
        return <SettingsView />;
      case "users":
        return <UsersView />;
      case "support":
        return <SupportView tickets={supportTicketRows} onCreateTicket={() => void createSupportTicket()} />;
      default:
        return <DashboardView overview={dashboardOverview} openPanel={setPanel} goTo={setActiveView} />;
    }
  };

  return (
    <>
      <AppShell activeView={activeView} setActiveView={setActiveView} onOpenPanel={setPanel} onLogout={() => { localStorage.removeItem("delmatAccessToken"); localStorage.removeItem("delmatCurrentUser"); setCurrentUser(null); setAuthenticated(false); }}>
        <div className="grid gap-4">
          <NoticeBanner notice={notice} />
          {renderView()}
        </div>
      </AppShell>
      <SidePanel
        panel={panel}
        close={() => setPanel(null)}
        patients={patientRows}
        providers={providerRows}
        saving={panelSaving}
        onCreatePatient={createPatient}
        onUpdatePatient={updatePatient}
        onCreateAppointment={createAppointment}
        onCreateProduct={createProduct}
        onCreateNote={createNote}
        editingPatient={editingPatient}
      />
      <HelpAgent goTo={setActiveView} notify={setNotice} />
    </>
  );
}

export default App;