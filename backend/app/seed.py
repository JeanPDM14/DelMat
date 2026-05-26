from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from . import models
from .security import hash_password


TEMPLATE_SPECS = [
    ("medicina-general", "Medicina general", ["Motivo de consulta", "Enfermedad actual", "Antecedentes", "Examen fisico", "Diagnosticos CIE-10", "Plan", "Receta"]),
    ("urgencias", "Emergencia/urgencias", ["Triaje", "ABCDE", "Dolor", "Glasgow", "Procedimiento", "Destino"]),
    ("pediatria", "Pediatria", ["Peso/talla/IMC", "Perimetro cefalico", "Vacunas", "Desarrollo", "Alimentacion", "Examen pediatrico"]),
    ("ginecologia", "Ginecologia", ["FUR", "Ciclo menstrual", "MAC", "Examen ginecologico", "Ecografia", "Plan"]),
    ("obstetricia", "Obstetricia", ["EG", "FPP", "G/P/A/C", "PA", "Proteinuria", "AU", "LCF", "Signos de alarma"]),
    ("traumatologia", "Traumatologia", ["Mecanismo de lesion", "Dolor", "Movilidad", "Neurovascular distal", "Rx solicitada", "Inmovilizacion"]),
    ("cardiologia", "Cardiologia", ["Dolor toracico", "Disnea", "Factores de riesgo", "ECG", "PA", "FC", "Plan"]),
    ("dermatologia", "Dermatologia", ["Lesion", "Localizacion", "Evolucion", "Foto clinica", "Dermatoscopia", "Tratamiento"]),
    ("urologia", "Urologia", ["Sintomas urinarios", "IPSS", "Hematuria", "Infeccion", "Prostata", "Plan"]),
    ("fisioterapia", "Fisioterapia", ["Evaluacion funcional", "Dolor 1-10", "Rangos articulares", "Fuerza", "Plan terapeutico"]),
    ("psicologia-psiquiatria", "Psicologia/psiquiatria", ["Motivo", "Antecedentes", "Examen mental", "Riesgo", "Diagnostico", "Seguimiento"]),
    ("nutricion", "Nutricion", ["Peso", "Talla", "IMC", "Habitos", "Recordatorio 24 h", "Objetivos", "Plan alimentario"]),
    ("hospitalizacion", "Hospitalizacion", ["Ingreso", "Evolucion diaria", "Indicaciones", "Medicacion", "Balance", "Interconsultas", "Alta", "Epicrisis"]),
]


def template_schema(sections: list[str]) -> dict:
    return {
        "version": "1.0",
        "sections": [
            {
                "title": section,
                "fields": [
                    {"id": section.lower().replace(" ", "_").replace("/", "_"), "type": "textarea", "label": section, "required": False}
                ],
            }
            for section in sections
        ],
    }


def ensure_demo_extensions(db: Session, organization: models.Organization) -> None:
    flags = dict(organization.feature_flags or {})
    flags.update(
        {
            "cash_register": True,
            "clinical_templates": True,
            "imaging_ai": True,
            "terminology_cdss": True,
            "google_calendar": True,
            "sso_keycloak": True,
            "research_exports": True,
            "qa_monitoring": True,
        }
    )
    organization.feature_flags = flags
    organization.brand_color = organization.brand_color or "#1C6F8A"

    permissions = [
        ("cash.manage", "caja"),
        ("clinical_templates.manage", "plantillas"),
        ("imaging_ai.manage", "imagenes_ia"),
        ("terminology.manage", "terminologia"),
        ("cdss.manage", "reglas_clinicas"),
        ("integrations.manage", "integraciones"),
        ("research_exports.manage", "investigacion"),
        # Auditoria 2026-05-26: agregados para nuevas dependencias de autorizacion
        ("users.manage", "seguridad"),
        ("organizations.manage", "multi_clinica"),
        ("branches.manage", "multi_clinica"),
    ]
    for code, module in permissions:
        if not db.query(models.Permission).filter(models.Permission.code == code).first():
            db.add(models.Permission(code=code, module=module, description=f"Permiso {code}"))
    db.flush()

    for code, specialty, sections in TEMPLATE_SPECS:
        exists = (
            db.query(models.ClinicalTemplate)
            .filter(models.ClinicalTemplate.organization_id == organization.id, models.ClinicalTemplate.code == code)
            .first()
        )
        if not exists:
            db.add(
                models.ClinicalTemplate(
                    organization_id=organization.id,
                    code=code,
                    name=f"Formato {specialty}",
                    specialty=specialty,
                    description=f"Plantilla configurable para {specialty}.",
                    schema_json=template_schema(sections),
                )
            )

    branch = db.query(models.ClinicBranch).filter(models.ClinicBranch.organization_id == organization.id).first()
    patient = db.query(models.Patient).filter(models.Patient.organization_id == organization.id).first()
    provider = db.query(models.User).filter(models.User.organization_id == organization.id).first()
    all_permissions = {permission.code: permission for permission in db.query(models.Permission).all()}
    all_roles = {role.name: role for role in db.query(models.Role).filter(models.Role.organization_id == organization.id).all()}
    role_permission_map = {
        "Superadministrador": list(all_permissions.keys()),
        "Administrador de clinica": list(all_permissions.keys()),
        # Auditoria 2026-05-26: Medico amplia permisos para uso clinico completo
        "Medico": [
            "patients.read",
            "patients.write",
            "clinical.write",
            "appointments.manage",
            "clinical_templates.manage",
            "imaging_ai.manage",
            "telemedicine.manage",
            "terminology.manage",
            "cdss.manage",
            "cash.manage",
            "billing.manage",
            "hospital.manage",
            "research_exports.manage",
        ],
        "Enfermeria": ["patients.read", "clinical.write", "appointments.manage", "hospital.manage"],
        "Recepcion": ["patients.read", "patients.write", "appointments.manage"],
        "Caja/facturacion": ["patients.read", "billing.manage", "cash.manage"],
        "Laboratorio": ["patients.read"],
        "Soporte": ["settings.manage", "integrations.manage"],
        "Paciente": ["patients.read"],
    }
    for role_name, permission_codes in role_permission_map.items():
        role = all_roles.get(role_name)
        if not role:
            continue
        existing_permission_ids = {
            row.permission_id
            for row in db.query(models.RolePermission).filter(models.RolePermission.role_id == role.id).all()
        }
        for code in permission_codes:
            permission = all_permissions.get(code)
            if permission and permission.id not in existing_permission_ids:
                db.add(models.RolePermission(role_id=role.id, permission_id=permission.id))

    if branch:
        for user in db.query(models.User).filter(models.User.organization_id == organization.id).all():
            if db.query(models.UserRole).filter(models.UserRole.user_id == user.id).first():
                continue
            role = all_roles.get(user.role_title or "")
            if role:
                db.add(models.UserRole(user_id=user.id, role_id=role.id, branch_id=user.branch_id or branch.id))
    db.flush()

    if branch and patient and provider and not db.query(models.ImagingStudy).filter(models.ImagingStudy.organization_id == organization.id).first():
        now = datetime.now(timezone.utc)
        study = models.ImagingStudy(
            organization_id=organization.id,
            branch_id=branch.id,
            patient_id=patient.id,
            provider_id=provider.id,
            orthanc_study_id="orthanc-demo-study-001",
            study_instance_uid="1.2.826.0.1.3680043.10.543.202605210001",
            series_instance_uid="1.2.826.0.1.3680043.10.543.202605210001.1",
            sop_instance_uid="1.2.826.0.1.3680043.10.543.202605210001.1.1",
            accession_number="IMG-0001",
            modality="US",
            body_site="Abdomen",
            study_description="Ecografia abdominal completa",
            study_date=now,
            status="disponible",
            viewer_url="http://localhost:8042/app/explorer.html#study?uuid=orthanc-demo-study-001",
            dicom_metadata={"Modality": "US", "StudyDescription": "Ecografia abdominal completa", "PatientID": patient.medical_record_number},
            deidentified_metadata={"Modality": "US", "StudyDescription": "Ecografia abdominal completa"},
        )
        db.add(study)
        db.flush()
        analysis = models.AiImagingAnalysis(
            organization_id=organization.id,
            branch_id=branch.id,
            imaging_study_id=study.id,
            patient_id=patient.id,
            requested_by_id=provider.id,
            prompt="Analiza preliminarmente el estudio desidentificado. No emitas diagnostico definitivo.",
            model_name="MedGemma",
            model_version="demo-adapter",
            result_type="preinforme_ia_no_validado",
            result_text="Resultado preliminar generado por IA; requiere revision profesional. Modo demo: correlacionar con clinica y revisar por radiologia.",
            status="borrador",
            metadata_json={"mode": "demo_mock", "safety_notice": "Resultado preliminar generado por IA; requiere revision profesional."},
        )
        db.add(analysis)
        db.flush()
        db.add(
            models.DiagnosticReport(
                organization_id=organization.id,
                branch_id=branch.id,
                patient_id=patient.id,
                imaging_study_id=study.id,
                provider_id=provider.id,
                ai_analysis_id=analysis.id,
                status="borrador",
                findings="Borrador pendiente de validacion medica.",
                conclusion="No firmado. Requiere revision del profesional responsable.",
                recommendations="Correlacionar con clinica y estudios previos.",
                fhir_payload={"resourceType": "DiagnosticReport", "status": "preliminary"},
            )
        )

    if branch and provider and not db.query(models.CashSession).filter(models.CashSession.organization_id == organization.id).first():
        cash_session = models.CashSession(
            organization_id=organization.id,
            branch_id=branch.id,
            opened_by_id=provider.id,
            status="abierta",
            opening_amount=Decimal("300.00"),
            expected_amount=Decimal("477.00"),
            notes="Turno demo con ticketera preparada.",
        )
        db.add(cash_session)
        db.flush()
        db.add(
            models.PrintJob(
                organization_id=organization.id,
                branch_id=branch.id,
                patient_id=patient.id if patient else None,
                cash_session_id=cash_session.id,
                requested_by_id=provider.id,
                job_type="ticket",
                printer_name="ESC/POS demo",
                status="pendiente",
                payload={"ticket_number": "TCK-000001", "patient_name": f"{patient.first_name} {patient.last_name}" if patient else "Paciente demo", "amount": "177.00"},
                escpos_commands=[
                    {"cmd": "align", "value": "center"},
                    {"cmd": "text", "value": "CLINICA DELMAT"},
                    {"cmd": "text", "value": "TCK-000001"},
                    {"cmd": "qr", "value": "DELMAT|TCK-000001|177.00"},
                    {"cmd": "cut"},
                ],
                qr_payload="DELMAT|TCK-000001|177.00",
            )
        )

    terminology_specs = [
        ("CIE-10", "R10.4", "Otros dolores abdominales y los no especificados", "diagnostico", ["dolor abdominal", "dolor de abdomen"], "clinia/icd10"),
        ("CIE-10", "J00", "Rinofaringitis aguda [resfriado comun]", "diagnostico", ["resfriado", "catarro", "rinofaringitis"], "clinia/icd10-starter"),
        ("CIE-10", "J01", "Sinusitis aguda", "diagnostico", ["sinusitis"], "clinia/icd10-starter"),
        ("CIE-10", "J02", "Faringitis aguda", "diagnostico", ["faringitis", "dolor de garganta"], "clinia/icd10-starter"),
        ("CIE-10", "J02.9", "Faringitis aguda, no especificada", "diagnostico", ["faringitis", "dolor de garganta"], "clinia/icd10"),
        ("CIE-10", "J03", "Amigdalitis aguda", "diagnostico", ["amigdalitis", "tonsilitis"], "clinia/icd10-starter"),
        ("CIE-10", "J04", "Laringitis y traqueitis agudas", "diagnostico", ["laringitis", "traqueitis"], "clinia/icd10-starter"),
        ("CIE-10", "J05", "Laringitis obstructiva aguda [crup] y epiglotitis", "diagnostico", ["crup", "epiglotitis"], "clinia/icd10-starter"),
        ("CIE-10", "J06", "Infecciones agudas de las vias respiratorias superiores, de sitios multiples o no especificados", "diagnostico", ["infeccion respiratoria alta", "ira"], "clinia/icd10-starter"),
        ("CIE-10", "J09", "Influenza debida a ciertos virus de la influenza identificados", "diagnostico", ["gripe", "influenza", "virus influenza identificado"], "clinia/icd10-starter"),
        ("CIE-10", "J10", "Influenza debida a otro virus de la influenza identificado", "diagnostico", ["gripe", "influenza"], "clinia/icd10-starter"),
        ("CIE-10", "J11", "Influenza debida a virus no identificado", "diagnostico", ["gripe", "influenza no identificada"], "clinia/icd10-starter"),
        ("CIE-10", "M60", "Miositis", "diagnostico", ["inflamacion muscular", "dolor muscular inflamatorio"], "clinia/icd10-starter"),
        ("CIE-10", "M62", "Otros trastornos de los musculos", "diagnostico", ["trastorno muscular", "miopatia"], "clinia/icd10-starter"),
        ("CIE-10", "M62.0", "Diastasis muscular", "diagnostico", ["separacion muscular", "diastasis"], "clinia/icd10-starter"),
        ("CIE-10", "M62.1", "Otra ruptura muscular no traumatica", "diagnostico", ["ruptura muscular", "desgarro no traumatico"], "clinia/icd10-starter"),
        ("CIE-10", "M62.2", "Infarto isquemico del musculo", "diagnostico", ["infarto muscular", "isquemia muscular"], "clinia/icd10-starter"),
        ("CIE-10", "M62.3", "Sindrome de inmovilidad", "diagnostico", ["inmovilidad", "sindrome de inmovilidad"], "clinia/icd10-starter"),
        ("CIE-10", "M62.4", "Contractura muscular", "diagnostico", ["contractura de musculo", "contracture of muscle", "contractura", "musculo contraido"], "clinia/icd10-starter"),
        ("CIE-10", "M62.5", "Atrofia y desgaste muscular no clasificados en otra parte", "diagnostico", ["atrofia muscular", "desgaste muscular"], "clinia/icd10-starter"),
        ("CIE-10", "M62.6", "Distension muscular", "diagnostico", ["distension de musculo", "strain of muscle"], "clinia/icd10-starter"),
        ("CIE-10", "M62.8", "Otros trastornos especificados de los musculos", "diagnostico", ["trastorno muscular especificado"], "clinia/icd10-starter"),
        ("CIE-10", "M62.9", "Trastorno muscular, no especificado", "diagnostico", ["trastorno muscular no especificado"], "clinia/icd10-starter"),
        ("CIE-10", "E11", "Diabetes mellitus tipo 2", "diagnostico", ["diabetes", "dm2"], "clinia/icd10"),
        ("CIE-10", "I10", "Hipertension esencial primaria", "diagnostico", ["hipertension", "hta"], "clinia/icd10"),
        ("SNOMED-CT", "91936005", "Alergia a penicilina", "hallazgo", ["penicillin allergy", "alergia penicilina"], "IHTSDO Snowstorm"),
    ]
    for system, code, display, category, synonyms, source in terminology_specs:
        exists = (
            db.query(models.TerminologyConcept)
            .filter(models.TerminologyConcept.system == system, models.TerminologyConcept.code == code)
            .first()
        )
        if not exists:
            db.add(
                models.TerminologyConcept(
                    organization_id=organization.id,
                    system=system,
                    code=code,
                    display=display,
                    category=category,
                    synonyms=synonyms,
                    source=source,
                    source_version="demo",
                )
            )

    medication_specs = [
        ("308182", "Amoxicilina 500 mg", "amoxicilina", "capsula", "oral", ["Evitar en alergia a penicilina."], ["alergia penicilina"]),
        ("5640", "Ibuprofeno 400 mg", "ibuprofeno", "tableta", "oral", ["Precaucion en enfermedad renal o sangrado digestivo."], ["insuficiencia renal", "ulcera peptica"]),
        ("161", "Paracetamol 500 mg", "paracetamol", "tableta", "oral", ["Controlar dosis diaria maxima."], ["hepatopatia severa"]),
    ]
    for rxnorm_cui, name, ingredient, dose_form, route, warnings, contraindications in medication_specs:
        exists = db.query(models.MedicationCatalogItem).filter(models.MedicationCatalogItem.rxnorm_cui == rxnorm_cui).first()
        if not exists:
            db.add(
                models.MedicationCatalogItem(
                    organization_id=organization.id,
                    rxnorm_cui=rxnorm_cui,
                    name=name,
                    ingredient=ingredient,
                    dose_form=dose_form,
                    route=route,
                    source="RxNorm/OpenFDA demo",
                    warnings=warnings,
                    contraindications=contraindications,
                )
            )

    rule_exists = db.query(models.ClinicalDecisionRule).filter(models.ClinicalDecisionRule.code == "RX-PEN-ALLERGY").first()
    if not rule_exists:
        db.add(
            models.ClinicalDecisionRule(
                organization_id=organization.id,
                code="RX-PEN-ALLERGY",
                name="Alergia a penicilina y betalactamicos",
                rule_type="medication_safety",
                severity="alta",
                trigger={"medication_contains": ["amoxicilina", "penicilina", "ampicilina"]},
                action="warn_require_justification",
                message="El paciente puede tener alergia a penicilina. Requiere revision y justificacion antes de firmar la receta.",
                evidence_url="https://open.fda.gov/apis/drug/label/",
            )
        )

    runtime_specs = [
        ("MedGemma local experimental", "local_python_fastapi", None, "GPU NVIDIA recomendada; CPU solo pruebas pequenas", "Usar entorno Python/FastAPI con PyTorch o Transformers para pruebas locales."),
        ("MedGemma Vertex AI", "vertex_ai_model_garden", "MEDGEMMA_ENDPOINT", "Cloud administrado", "Recomendado para produccion cuando se requiera baja latencia y escalado."),
        ("MedGemma Colab/Notebook", "colab_enterprise", None, "GPU administrada por notebook", "Util para validacion tecnica, fine-tuning y pruebas de prompts."),
        ("AI Gateway Docker", "docker_microservice", "http://ai_gateway:8010/analyze", "CPU demo; GPU opcional", "Microservicio incluido en el compose para conectar el backend sin exponer datos identificables."),
    ]
    for name, runtime_type, endpoint_url, hardware_profile, notes in runtime_specs:
        exists = (
            db.query(models.AiRuntimeSetting)
            .filter(models.AiRuntimeSetting.organization_id == organization.id, models.AiRuntimeSetting.name == name)
            .first()
        )
        if not exists:
            db.add(
                models.AiRuntimeSetting(
                    organization_id=organization.id,
                    name=name,
                    runtime_type=runtime_type,
                    endpoint_url=endpoint_url,
                    hardware_profile=hardware_profile,
                    notes=notes,
                    status="preparado",
                    config={"requires_validation": True, "result_type": "preinforme_ia_no_validado"},
                )
            )

    if not db.query(models.DataExportJob).filter(models.DataExportJob.organization_id == organization.id).first():
        db.add(
            models.DataExportJob(
                organization_id=organization.id,
                branch_id=branch.id if branch else None,
                requested_by_id=provider.id if provider else None,
                export_type="clinical_research",
                anonymized=True,
                status="preparado",
                filters={"period": "demo", "include_ai_review": True},
                output_format="csv",
                record_count=db.query(models.Patient).filter(models.Patient.organization_id == organization.id).count(),
                notes="Exportacion demo anonimizada para QA/investigacion y auditoria de IA.",
            )
        )

    integration_specs = [
        ("Orthanc PACS/RIS", "pacs_ris", {"base_url": "http://orthanc:8042", "dicom_endpoint": "orthanc:4242", "viewer_path": "/app/explorer.html#study?uuid="}),
        ("MedGemma", "medical_ai", {"mode": "demo_mock", "endpoint_env": "MEDGEMMA_ENDPOINT"}),
        ("FHIR", "hl7_fhir", {"version": "R4", "base_url": ""}),
        ("Keycloak", "sso", {"issuer": "http://keycloak:8080/realms/delmat", "client_id": "delmat-web"}),
        ("Terminology DX/RX", "terminology", {"icd10_source": "clinia/icd10", "rx_source": "RxNorm/OpenFDA"}),
        ("QA Monitoring", "qa_monitoring", {"tests": ["pytest", "cypress", "playwright"], "quality": "sonarqube", "errors": "sentry"}),
    ]
    for provider, integration_type, config in integration_specs:
        exists = (
            db.query(models.IntegrationSetting)
            .filter(models.IntegrationSetting.organization_id == organization.id, models.IntegrationSetting.provider == provider)
            .first()
        )
        if not exists:
            db.add(
                models.IntegrationSetting(
                    organization_id=organization.id,
                    branch_id=branch.id if branch else None,
                    provider=provider,
                    integration_type=integration_type,
                    config=config,
                    status="pendiente",
                )
            )
    db.commit()


def ensure_demo_data(db: Session) -> None:
    existing_organization = db.query(models.Organization).first()
    if existing_organization:
        ensure_demo_extensions(db, existing_organization)
        return

    organization = models.Organization(
        name="Clinica DelMat Demo",
        legal_name="Clinica DelMat SAC",
        tax_id="RUC-00000000001",
        email="admin@delmat.local",
        phone="+51 999 000 000",
        feature_flags={
            "emr": True,
            "appointments": True,
            "billing": True,
            "cash_register": True,
            "clinical_templates": True,
            "imaging_ai": True,
            "telemedicine": True,
            "crm": True,
            "hospitalization": True,
            "analytics": True,
        },
        brand_color="#1C6F8A",
    )
    db.add(organization)
    db.flush()

    branch = models.ClinicBranch(
        organization_id=organization.id,
        name="Sede Central",
        code="CENTRAL",
        address="Av. Salud 123, Lima",
        phone="+51 1 555 0000",
    )
    db.add(branch)
    db.flush()

    roles = [
        "Superadministrador",
        "Administrador de clinica",
        "Medico",
        "Enfermeria",
        "Recepcion",
        "Caja/facturacion",
        "Laboratorio",
        "Soporte",
        "Paciente",
    ]
    for role_name in roles:
        db.add(models.Role(organization_id=organization.id, name=role_name, scope="organization", is_system=True))

    permissions = [
        ("patients.read", "pacientes"),
        ("patients.write", "pacientes"),
        ("clinical.write", "historia_clinica"),
        ("appointments.manage", "agenda"),
        ("billing.manage", "facturacion"),
        ("cash.manage", "caja"),
        ("clinical_templates.manage", "plantillas"),
        ("imaging_ai.manage", "imagenes_ia"),
        ("telemedicine.manage", "telemedicina"),
        ("crm.manage", "crm"),
        ("hospital.manage", "hospitalizacion"),
        ("settings.manage", "configuracion"),
        # Permisos agregados en auditoria 2026-05-26 (faltantes en el seed original)
        ("users.manage", "seguridad"),
        ("organizations.manage", "multi_clinica"),
        ("branches.manage", "multi_clinica"),
    ]
    for code, module in permissions:
        db.add(models.Permission(code=code, module=module, description=f"Permiso {code}"))

    doctor = models.User(
        organization_id=organization.id,
        branch_id=branch.id,
        email="doctor@delmat.local",
        hashed_password=hash_password("Demo2026!"),
        full_name="Dra. Valeria Rios",
        role_title="Medico",
        specialty="Medicina interna",
        license_number="CMP-123456",
        phone="+51 999 111 222",
    )
    nurse = models.User(
        organization_id=organization.id,
        branch_id=branch.id,
        email="enfermeria@delmat.local",
        hashed_password=hash_password("Demo2026!"),
        full_name="Lic. Mateo Vargas",
        role_title="Enfermeria",
    )
    admin = models.User(
        organization_id=organization.id,
        branch_id=branch.id,
        email="admin@delmat.local",
        hashed_password=hash_password("Demo2026!"),
        full_name="Andrea Salazar",
        role_title="Administrador de clinica",
    )
    db.add_all([doctor, nurse, admin])
    db.flush()

    patients = [
        models.Patient(
            organization_id=organization.id,
            branch_id=branch.id,
            medical_record_number="HC-000001",
            first_name="Maria",
            last_name="Rodriguez",
            document_id="45881234",
            birth_date=date(1988, 5, 12),
            sex="Femenino",
            phone="+51 988 111 222",
            email="maria.rodriguez@example.com",
            address="Jr. Las Flores 245",
            emergency_contact_name="Luis Rodriguez",
            emergency_contact_phone="+51 977 222 333",
            acquisition_source="WhatsApp",
        ),
        models.Patient(
            organization_id=organization.id,
            branch_id=branch.id,
            medical_record_number="HC-000002",
            first_name="Carlos",
            last_name="Mendoza",
            document_id="40112233",
            birth_date=date(1979, 11, 3),
            sex="Masculino",
            phone="+51 966 333 444",
            email="carlos.mendoza@example.com",
            address="Calle Los Olivos 120",
            emergency_contact_name="Ana Mendoza",
            emergency_contact_phone="+51 955 444 555",
            acquisition_source="Referido",
        ),
        models.Patient(
            organization_id=organization.id,
            branch_id=branch.id,
            medical_record_number="HC-000003",
            first_name="Lucia",
            last_name="Fernandez",
            document_id="71234567",
            birth_date=date(1996, 2, 20),
            sex="Femenino",
            phone="+51 944 555 666",
            acquisition_source="Google",
        ),
    ]
    db.add_all(patients)
    db.flush()

    room_consult = models.Room(organization_id=organization.id, branch_id=branch.id, floor="1", service="Consulta externa", name="Consultorio 101")
    room_hospital = models.Room(organization_id=organization.id, branch_id=branch.id, floor="2", service="Hospitalizacion", name="Habitacion 201", room_type="hospitalizacion")
    db.add_all([room_consult, room_hospital])
    db.flush()

    bed_a = models.Bed(organization_id=organization.id, branch_id=branch.id, room_id=room_hospital.id, code="201-A", status="ocupada", current_patient_id=patients[1].id)
    bed_b = models.Bed(organization_id=organization.id, branch_id=branch.id, room_id=room_hospital.id, code="201-B", status="libre")
    bed_c = models.Bed(organization_id=organization.id, branch_id=branch.id, room_id=room_hospital.id, code="202-A", status="limpieza")
    db.add_all([bed_a, bed_b, bed_c])
    db.flush()

    now = datetime.now(timezone.utc)
    appointments = [
        models.Appointment(
            organization_id=organization.id,
            branch_id=branch.id,
            patient_id=patients[0].id,
            provider_id=doctor.id,
            room_id=room_consult.id,
            start_time=now.replace(hour=9, minute=0, second=0, microsecond=0),
            end_time=now.replace(hour=9, minute=30, second=0, microsecond=0),
            status="confirmada",
            appointment_type="presencial",
            reason="Control metabolico",
            billing_status="pendiente",
        ),
        models.Appointment(
            organization_id=organization.id,
            branch_id=branch.id,
            patient_id=patients[2].id,
            provider_id=doctor.id,
            start_time=now.replace(hour=11, minute=0, second=0, microsecond=0),
            end_time=now.replace(hour=11, minute=30, second=0, microsecond=0),
            status="programada",
            appointment_type="teleconsulta",
            reason="Seguimiento dermatologico",
            telemedicine_url="https://telemed.local/session/demo-lucia",
        ),
    ]
    db.add_all(appointments)
    db.flush()

    consultation = models.Consultation(
        organization_id=organization.id,
        branch_id=branch.id,
        patient_id=patients[0].id,
        appointment_id=appointments[0].id,
        provider_id=doctor.id,
        status="atendida",
        chief_complaint="Dolor abdominal intermitente y control de laboratorio.",
        assessment="Paciente estable, sin signos de alarma al examen.",
        plan="Solicitar ecografia abdominal y control en 14 dias.",
    )
    db.add(consultation)
    db.flush()

    db.add_all(
        [
            models.PatientContact(patient_id=patients[0].id, name="Luis Rodriguez", relationship="Hermano", phone="+51 977 222 333", is_emergency=True),
            models.VitalSigns(patient_id=patients[0].id, consultation_id=consultation.id, recorded_by_id=nurse.id, height_cm=164, weight_kg=68.5, bmi=25.5, temperature_c=36.7, respiratory_rate=16, blood_pressure_systolic=118, blood_pressure_diastolic=76, heart_rate=72, oxygen_saturation=98),
            models.MedicalHistory(patient_id=patients[0].id, category="patologico", description="Hipotiroidismo controlado con levotiroxina.", status="activo"),
            models.MedicalHistory(patient_id=patients[0].id, category="quirurgico", description="Apendicectomia en 2010.", status="resuelto"),
            models.Allergy(patient_id=patients[0].id, allergen="Penicilina", reaction="Urticaria", severity="moderada"),
            models.Diagnosis(patient_id=patients[0].id, consultation_id=consultation.id, code="R10.4", description="Otros dolores abdominales y los no especificados", diagnosis_type="presuntivo"),
            models.Medication(patient_id=patients[0].id, name="Levotiroxina", dosage="50 mcg", frequency="Cada manana", route="oral", start_date=date(2022, 1, 1), active=True),
            models.ClinicalNote(patient_id=patients[0].id, consultation_id=consultation.id, appointment_id=appointments[0].id, provider_id=doctor.id, note_type="evolucion", content="Evolucion sin complicaciones. Se explican signos de alarma y plan terapeutico."),
            models.Prescription(patient_id=patients[0].id, consultation_id=consultation.id, provider_id=doctor.id, medications=[{"name": "Paracetamol", "dose": "500 mg", "frequency": "cada 8 horas por dolor"}], instructions="Hidratacion y dieta blanda por 48 horas.", pdf_url="/files/prescriptions/demo-001.pdf"),
            models.LabOrder(organization_id=organization.id, branch_id=branch.id, patient_id=patients[0].id, consultation_id=consultation.id, provider_id=doctor.id, order_code="LAB-0001", tests=["Hemograma", "PCR"], status="solicitada"),
            models.ImagingOrder(organization_id=organization.id, branch_id=branch.id, patient_id=patients[0].id, consultation_id=consultation.id, provider_id=doctor.id, order_code="IMG-0001", modality="US", study_description="Ecografia abdominal completa", status="solicitada"),
            models.FileAttachment(patient_id=patients[0].id, consultation_id=consultation.id, uploaded_by_id=doctor.id, filename="resultado_laboratorio_demo.pdf", content_type="application/pdf", storage_path="/storage/demo/resultado_laboratorio_demo.pdf", category="laboratorio"),
        ]
    )
    db.flush()

    imaging_order = db.query(models.ImagingOrder).filter(models.ImagingOrder.order_code == "IMG-0001").first()
    imaging_study = models.ImagingStudy(
        organization_id=organization.id,
        branch_id=branch.id,
        patient_id=patients[0].id,
        imaging_order_id=imaging_order.id if imaging_order else None,
        consultation_id=consultation.id,
        provider_id=doctor.id,
        orthanc_study_id="orthanc-demo-study-001",
        study_instance_uid="1.2.826.0.1.3680043.10.543.202605210001",
        series_instance_uid="1.2.826.0.1.3680043.10.543.202605210001.1",
        sop_instance_uid="1.2.826.0.1.3680043.10.543.202605210001.1.1",
        accession_number="IMG-0001",
        modality="US",
        body_site="Abdomen",
        study_description="Ecografia abdominal completa",
        study_date=now,
        status="disponible",
        viewer_url="http://localhost:8042/app/explorer.html#study?uuid=orthanc-demo-study-001",
        dicom_metadata={"Modality": "US", "StudyDescription": "Ecografia abdominal completa", "PatientID": patients[0].medical_record_number},
        deidentified_metadata={"Modality": "US", "StudyDescription": "Ecografia abdominal completa"},
    )
    db.add(imaging_study)
    db.flush()
    ai_analysis = models.AiImagingAnalysis(
        organization_id=organization.id,
        branch_id=branch.id,
        imaging_study_id=imaging_study.id,
        patient_id=patients[0].id,
        requested_by_id=doctor.id,
        prompt="Analiza preliminarmente el estudio desidentificado. No emitas diagnostico definitivo.",
        model_name="MedGemma",
        model_version="demo-adapter",
        result_type="preinforme_ia_no_validado",
        result_text="Resultado preliminar generado por IA; requiere revision profesional. Modo demo: correlacionar con clinica y revisar por radiologia.",
        status="borrador",
        metadata_json={"mode": "demo_mock", "safety_notice": "Resultado preliminar generado por IA; requiere revision profesional."},
    )
    db.add(ai_analysis)
    db.flush()
    diagnostic_report = models.DiagnosticReport(
        organization_id=organization.id,
        branch_id=branch.id,
        patient_id=patients[0].id,
        imaging_study_id=imaging_study.id,
        consultation_id=consultation.id,
        provider_id=doctor.id,
        ai_analysis_id=ai_analysis.id,
        status="borrador",
        findings="Borrador pendiente de validacion medica.",
        conclusion="No firmado. Requiere revision del profesional responsable.",
        recommendations="Correlacionar con clinica y estudios previos.",
        fhir_payload={"resourceType": "DiagnosticReport", "status": "preliminary"},
    )
    db.add(diagnostic_report)

    for code, specialty, sections in TEMPLATE_SPECS:
        db.add(
            models.ClinicalTemplate(
                organization_id=organization.id,
                code=code,
                name=f"Formato {specialty}",
                specialty=specialty,
                description=f"Plantilla configurable para {specialty}.",
                schema_json=template_schema(sections),
            )
        )

    consultation_service = models.ProductService(organization_id=organization.id, branch_id=branch.id, sku="CONS-MI-001", name="Consulta medicina interna", category="servicio", price=Decimal("150.00"), is_active=True)
    ultrasound_service = models.ProductService(organization_id=organization.id, branch_id=branch.id, sku="IMG-US-ABD", name="Ecografia abdominal", category="procedimiento", price=Decimal("220.00"), is_active=True)
    medication_stock = models.ProductService(organization_id=organization.id, branch_id=branch.id, sku="MED-PAR-500", name="Paracetamol 500 mg", category="medicamento", price=Decimal("1.20"), requires_inventory=True, is_active=True)
    db.add_all([consultation_service, ultrasound_service, medication_stock])
    db.flush()
    db.add(models.InventoryItem(product_service_id=medication_stock.id, branch_id=branch.id, stock_quantity=250, min_stock=50, batch_number="L-2026-A", expiration_date=date(2027, 7, 1), location="Farmacia"))

    invoice = models.Invoice(
        organization_id=organization.id,
        branch_id=branch.id,
        patient_id=patients[0].id,
        appointment_id=appointments[0].id,
        number="B001-000001",
        status="pagada",
        subtotal=Decimal("150.00"),
        tax=Decimal("27.00"),
        total=Decimal("177.00"),
        balance=Decimal("0.00"),
        line_items=[{"sku": "CONS-MI-001", "name": "Consulta medicina interna", "qty": 1, "price": 150}],
    )
    db.add(invoice)
    db.flush()
    payment = models.Payment(invoice_id=invoice.id, patient_id=patients[0].id, appointment_id=appointments[0].id, amount=Decimal("177.00"), method="tarjeta", reference="POS-DEMO-001")
    db.add(payment)
    db.flush()
    cash_session = models.CashSession(
        organization_id=organization.id,
        branch_id=branch.id,
        opened_by_id=admin.id,
        status="abierta",
        opening_amount=Decimal("300.00"),
        expected_amount=Decimal("477.00"),
        notes="Turno mañana demo con ticketera preparada.",
    )
    db.add(cash_session)
    db.flush()
    db.add(
        models.PrintJob(
            organization_id=organization.id,
            branch_id=branch.id,
            patient_id=patients[0].id,
            invoice_id=invoice.id,
            payment_id=payment.id,
            cash_session_id=cash_session.id,
            requested_by_id=admin.id,
            job_type="ticket",
            printer_name="ESC/POS demo",
            status="pendiente",
            payload={"ticket_number": "TCK-000001", "patient_name": "Maria Rodriguez", "service_name": "Consulta medicina interna", "amount": "177.00", "payment_method": "tarjeta"},
            escpos_commands=[
                {"cmd": "align", "value": "center"},
                {"cmd": "text", "value": "CLINICA DELMAT"},
                {"cmd": "text", "value": "TCK-000001"},
                {"cmd": "qr", "value": "DELMAT|TCK-000001|177.00"},
                {"cmd": "cut"},
            ],
            qr_payload="DELMAT|TCK-000001|177.00",
        )
    )

    lead = models.CRMLead(organization_id=organization.id, branch_id=branch.id, full_name="Sofia Herrera", phone="+51 933 777 888", acquisition_channel="Facebook", status="contactado", owner_id=admin.id, next_follow_up=now + timedelta(days=1), notes="Interesada en chequeo preventivo.")
    campaign = models.MarketingCampaign(organization_id=organization.id, name="Control anual preventivo", channel="whatsapp", segment={"age_range": "30-60", "inactive_months": 12}, status="programada", scheduled_at=now + timedelta(days=3), metrics={"audience": 124, "sent": 0, "responses": 0})
    db.add_all([lead, campaign])
    db.flush()
    db.add(models.MessageLog(organization_id=organization.id, lead_id=lead.id, campaign_id=campaign.id, channel="whatsapp", recipient="+51 933 777 888", body="Recordatorio de control preventivo anual.", status="pendiente"))

    tele_session = models.TelemedicineSession(
        appointment_id=appointments[1].id,
        patient_id=patients[2].id,
        provider_id=doctor.id,
        unique_link="https://telemed.local/session/demo-lucia",
        external_provider="preparado",
        consent_signed=True,
        status="programada",
        chat_transcript=[{"sender": "paciente", "message": "Adjunte fotos de la lesion.", "at": now.isoformat()}],
    )
    db.add(tele_session)

    admission = models.HospitalAdmission(
        organization_id=organization.id,
        branch_id=branch.id,
        patient_id=patients[1].id,
        bed_id=bed_a.id,
        attending_physician_id=doctor.id,
        service="Medicina interna",
        reason="Observacion por deshidratacion moderada.",
    )
    db.add(admission)
    db.flush()
    db.add_all(
        [
            models.NursingNote(admission_id=admission.id, patient_id=patients[1].id, nurse_id=nurse.id, note="Paciente hidratado, tolera via oral.", vital_signs={"ta": "116/74", "fc": 78, "spo2": 98}, fluid_balance={"ingresos_ml": 850, "egresos_ml": 520}),
            models.MedicalOrder(admission_id=admission.id, patient_id=patients[1].id, provider_id=doctor.id, order_type="medicamento", instructions="Solucion salina 0.9% 500 ml EV en 4 horas.", status="activa"),
            models.SupportTicket(organization_id=organization.id, branch_id=branch.id, user_id=admin.id, module="agenda", category="consulta administrativa", priority="media", status="abierto", subject="Validar integracion con Google Calendar", description="Revisar credenciales de calendario para la sede central."),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="OpenMRS/Bahmni", integration_type="openmrs", config={"base_url": "", "mode": "adapter"}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="Laboratory LIS", integration_type="lis", config={"base_url": "", "order_feed": ""}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="Orthanc PACS/RIS", integration_type="pacs_ris", config={"base_url": "http://orthanc:8042", "dicom_endpoint": "orthanc:4242", "viewer_path": "/app/explorer.html#study?uuid="}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="MedGemma", integration_type="medical_ai", config={"mode": "demo_mock", "endpoint_env": "MEDGEMMA_ENDPOINT"}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="Facturacion electronica", integration_type="electronic_billing", config={"provider": "", "environment": "sandbox"}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="WhatsApp Business API", integration_type="whatsapp", config={"phone_number_id": "", "webhook": ""}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="SMTP", integration_type="email", config={"host": "", "port": 587}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="SMS Gateway", integration_type="sms", config={"provider": "", "sender": ""}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="Google Calendar/iCal", integration_type="calendar", config={"calendar_id": "", "ical_url": ""}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="Payment Gateway", integration_type="payments", config={"provider": "", "public_key": ""}, status="pendiente"),
            models.IntegrationSetting(organization_id=organization.id, branch_id=branch.id, provider="FHIR", integration_type="hl7_fhir", config={"version": "R4", "base_url": ""}, status="pendiente"),
        ]
    )

    db.flush()
    ensure_demo_extensions(db, organization)
