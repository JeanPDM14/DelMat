# Clinica DelMat Medical Platform - Arquitectura tecnica

## Analisis de referencias

### Bahmni/bahmni-core

Referencia: https://github.com/Bahmni/bahmni-core

Bahmni Core es un conjunto de modulos OpenMRS para operar Bahmni, con componentes como `bahmnicore-api`, `bahmnicore-omod`, `bahmnicore-ui`, `bahmni-emr-api`, `bahmni-mapping`, `obs-relation`, `openmrs-elis-atomfeed-client-omod`, `reference-data`, `admin` y scripts de despliegue. Su README lo presenta como "Core OpenMRS modules for Bahmni", incluyendo clientes Atom Feed para ERP y ELIS.

Partes utiles como referencia:

- Separacion entre API clinica, paquete desplegable, UI, datos de referencia y conectores externos.
- Uso de OpenMRS como nucleo EMR para pacientes, conceptos clinicos, observaciones, encuentros, ordenes y formularios.
- Integracion por eventos/Atom Feed entre EMR, laboratorio, ERP y radiologia. La documentacion de arquitectura de Bahmni describe publicaciones de cambios por feeds Atom y consumidores asincronos entre OpenMRS, OpenELIS, OpenERP/Odoo y PACS.
- Mapeo entre conceptos clinicos y sistemas externos: pacientes, clientes, pruebas de laboratorio, medicamentos, ordenes, resultados y encuentros.
- Modelo de datos orientado a auditoria, configuracion clinica y extensibilidad por metadatos.

Decisiones tomadas:

- No se copia codigo ni marca de Bahmni. Se toman patrones: modularidad por dominios, API clinica, adaptadores de integracion, datos de referencia, auditoria y conectores asincronos.
- Se elige FastAPI para este repositorio porque el prototipo local ya usa Python/FastAPI, genera OpenAPI de forma nativa, reduce complejidad inicial y permite agregar adaptadores OpenMRS/FHIR sin obligar a ejecutar una pila Java completa.
- Para una fase futura, el modulo `integrations` puede publicar eventos internos y consumir eventos OpenMRS/Bahmni mediante adaptadores equivalentes a Atom Feed, webhooks o FHIR Subscriptions.

### DriCloud

Referencias:

- https://dricloud.com/agenda-clinica/
- https://dricloud.com/
- https://dricloud.com/portal-paciente/

Funciones usadas como guia funcional: agenda multi-vista, citas rapidas, arrastrar/reprogramar, duracion configurable, citas repetidas, confirmacion/cancelacion, recordatorios email/SMS/push, check-in/check-out, monitor de llamada, multiclinca, portal del paciente, telemedicina, facturacion, inventario, caja y estadisticas.

### Medesk

Referencia: https://www.medesk.net/es/

Funciones usadas como guia funcional: cita online, agenda, CRM, historial medico, telemedicina, comunicacion con pacientes, tareas, inventario, pagos online, factura electronica, reportes, analitica, soporte, seguridad y control de accesos.

### Nimbo

Referencias:

- https://www.nimbo-x.com/
- https://www.nimbo-x.com/modulos/reportes
- https://help.nimbo-x.com/facturacion/reportes-en-nimbo

Se usa solo como referencia de experiencia visual: interfaz limpia, blanca y azul, barra lateral, tablas, tarjetas, expediente clinico, agenda, productos/servicios y metricas. No se copian logos, textos propietarios ni assets.

## Arquitectura propuesta

Tipo: modular monolith API-first preparado para evolucionar a servicios independientes por dominio.

Stack:

- Backend: FastAPI + SQLAlchemy + Pydantic.
- Base de datos: PostgreSQL.
- Cache/colas: Redis preparado en Docker Compose.
- Frontend: React + TypeScript + Vite + Tailwind CSS.
- Archivos: almacenamiento local configurable; adaptador futuro S3/MinIO.
- Interoperabilidad: adaptadores para OpenMRS/Bahmni, HL7/FHIR R4, LIS, PACS/RIS, facturacion electronica, WhatsApp Business API, SMTP, SMS, Google Calendar/iCal y pasarelas de pago.
- Seguridad: hash de contrasenas, RBAC real con `RolePermission`/`UserRole`, auditoria saneada, soft delete clinico, separacion logica por organizacion/sede.
- Identidad centralizada preparada con Keycloak/OIDC para frontend, API, Orthanc y servicios IA.
- QA/observabilidad: PyTest, Cypress/Playwright, SonarQube y Sentry como ruta de produccion.

Capas:

1. `api`: rutas REST y documentacion OpenAPI.
2. `domain`: entidades clinicas, reglas de negocio, estados y validaciones.
3. `application`: casos de uso, auditoria y orquestacion.
4. `infrastructure`: base de datos, archivos, integraciones, colas y notificaciones.
5. `ui`: SPA React con modulos activables.

## Mapa de modulos

- Identidad y seguridad: CRUD de usuarios, roles, permisos efectivos, asignacion por sede, sesiones, 2FA opcional, auditoria.
- Multi-clinica: organizaciones, sedes, servicios, profesionales, horarios, configuracion por sede.
- Pacientes: ficha, contactos, fuente de adquisicion, portal futuro.
- Historia clinica: antecedentes, signos vitales, problemas CIE-10, alergias, medicamentos, evoluciones, plantillas, adjuntos, PDF.
- Agenda: vistas diaria/semanal/mensual, estados, recurrencia, check-in/check-out, recordatorios.
- Imagenes medicas + IA: Orthanc PACS/RIS, estudios DICOM, preinformes MedGemma seguros, revision humana, informes diagnosticos y mapeo FHIR.
- Terminologia y CDSS: CIE-10, SNOMED CT, RxNorm/OpenFDA, catalogo de medicamentos y alertas antes de firmar recetas.
- Facturacion y caja: productos/servicios, inventario, comprobantes, pagos, sesiones de caja, ticketera ESC/POS y deuda.
- Telemedicina: sala virtual, enlace unico, consentimiento, chat, adjuntos, notas y PDF.
- CRM y marketing: leads, campanas, segmentos, mensajes, embudos, retencion.
- Hospitalizacion: admision, camas, habitaciones, evolucion, enfermeria, ordenes, balance, alta, epicrisis.
- Analitica: dashboard, productividad, ingresos, no-show, diagnosticos, medicamentos, conversion y exportacion.
- Integraciones: OpenMRS/Bahmni, LIS, PACS/RIS, FHIR, facturacion electronica, WhatsApp, email, SMS, calendario, pagos.
- Soporte: tickets, comentarios, base de conocimiento y manual integrado.

## Modelo de base de datos inicial

Entidades implementadas:

- `Organization`, `ClinicBranch`
- `User`, `Role`, `Permission`, `UserRole`, `RolePermission`
- `Patient`, `PatientContact`
- `Appointment`, `Consultation`, `ClinicalNote`, `VitalSigns`
- `MedicalHistory`, `Allergy`, `Diagnosis`, `Medication`, `Prescription`
- `LabOrder`, `ImagingOrder`, `FileAttachment`
- `ImagingStudy`, `AiImagingAnalysis`, `DiagnosticReport`, `ClinicalTemplate`
- `TerminologyConcept`, `MedicationCatalogItem`, `ClinicalDecisionRule`, `ClinicalAlert`
- `ProductService`, `InventoryItem`, `Invoice`, `Payment`, `CashSession`, `PrintJob`
- `AiRuntimeSetting`, `DataExportJob`
- `CRMLead`, `MarketingCampaign`, `MessageLog`
- `TelemedicineSession`
- `SupportTicket`
- `Room`, `Bed`, `HospitalAdmission`, `NursingNote`, `MedicalOrder`, `DischargeSummary`
- `AuditLog`, `IntegrationSetting`

Reglas clinicas modeladas:

- Toda consulta, nota, diagnostico, orden, receta y hospitalizacion queda vinculada a paciente.
- Los diagnosticos soportan CIE-10 mediante `code` y `coding_system`.
- Recetas y epicrisis incluyen `pdf_url` para exportacion.
- Citas y pagos tienen estado explicito.
- Pagos pueden vincularse a factura, cita y paciente.
- Estudios de imagen conservan `StudyInstanceUID`, `SeriesInstanceUID`, `SOPInstanceUID`, modalidad, descripcion, fecha y referencia Orthanc.
- Las cargas manuales de DICOM/JPG/PNG/PDF/TIFF crean `FileAttachment` y `ImagingStudy` aun si el PACS esta pendiente; luego se sincronizan con Orthanc.
- La metadata que alimenta IA se guarda en `deidentified_metadata`; los campos identificables DICOM no deben entrar al prompt.
- Todo resultado IA se guarda como `preinforme_ia_no_validado` y requiere revision humana antes de convertirse en informe.
- Informes diagnosticos pueden exportarse a JSON FHIR R4 inicial como `DiagnosticReport`.
- Diagnosticos y medicamentos se modelan con codigos y catalogos; el CDSS puede bloquear o advertir ante alergias, contraindicaciones o reglas clinicas.
- Google Calendar/Meet no es fuente clinica de verdad: solo replica citas con titulos neutros y guarda el estado de sincronizacion.
- Las exportaciones de investigacion deben ser anonimizadas por defecto y auditadas.
- Las sesiones de caja y trabajos de impresion quedan auditables por sede, usuario y turno.
- Hospitalizacion exige cama, servicio y medico responsable.
- Los datos clinicos usan `deleted_at` para anulacion logica y `AuditLog` para trazabilidad.

## Estrategia hibrida MedGemma/Open Source

- Se mantiene FastAPI/React como nucleo actual para avanzar rapido sin migrar el producto a OpenEMR.
- OpenMRS/Bahmni queda como adaptador conceptual y futuro con `IntegrationSetting`.
- Orthanc se incluye como PACS local real en Docker Compose y expone DICOM/HTTP para estudios.
- MedGemma queda como adaptador seguro: si no hay `MEDGEMMA_ENDPOINT`, responde en modo demo; si existe endpoint, el backend conserva controles de auditoria, desidentificacion y revision humana.
- `ai_gateway` es el programa/microservicio recomendado para ejecutar IA dentro del stack DelMat. En desarrollo responde mock seguro; en produccion puede conectarse a PyTorch/Transformers, Vertex AI o un endpoint GPU privado.
- FHIR se implementa inicialmente como exportacion JSON de `ImagingStudy` y `DiagnosticReport`, no como servidor HAPI FHIR completo.
- Ticketera ESC/POS se implementa como `PrintJob`; el conector fisico a impresora queda para una fase de instalacion local.
- Keycloak se levanta como servicio de identidad OIDC para evitar multiples inicios de sesion entre OpenEMR/OpenMRS, Orthanc, frontend y microservicios.
- SonarQube queda en perfil Docker `qa`; Cypress/Playwright y Sentry se documentan como siguiente paso de CI/CD.

## Backlog por fases

### Fase 1: MVP clinico

- Login, usuarios, roles y permisos base.
- Registro de pacientes y contactos.
- Perfil clinico, antecedentes, alergias, signos vitales y medicamentos activos.
- Consultas, notas clinicas, diagnosticos CIE-10, recetas y adjuntos.
- Auditoria de cambios clinicos.
- Exportacion PDF de receta y nota.

### Fase 2: Agenda + facturacion

- Agenda diaria/semanal/mensual.
- Citas recurrentes y drag-and-drop.
- Check-in/check-out, estados y recordatorios.
- Productos/servicios, inventario, caja, pagos, facturas/boletas.
- Sesiones de caja, cierre de turno y ticketera ESC/POS preparada.
- Reportes de ingresos por profesional, sede y servicio.

### Fase 3: Telemedicina + CRM

- Sala virtual integrada o adaptador externo.
- Enlace unico, consentimiento, chat y adjuntos.
- Leads, canales de adquisicion, embudo, segmentos y campanas.
- Mensajeria individual/masiva por email, SMS y WhatsApp.
- Orthanc, estudios DICOM, preinformes IA no validados, revision medica y exportacion FHIR inicial.
- Terminologia CIE-10/RxNorm/OpenFDA y reglas CDSS iniciales.
- Sincronizacion Google Calendar/Meet con eventos neutros.
- SSO Keycloak, QA continuo y AI Gateway desacoplado.

### Fase 4: Hospitalizacion

- Admision hospitalaria, camas, habitaciones, pisos y servicios.
- Evolucion diaria, enfermeria, administracion de medicamentos, balance hidrico.
- Interconsultas, ordenes, alta, epicrisis y facturacion hospitalaria.

### Fase 5: Analitica avanzada e integraciones

- Dashboards interactivos, filtros y reportes descargables.
- Adaptadores OpenMRS/Bahmni, LIS, PACS/RIS, FHIR R4, calendario y pagos.
- Bus de eventos/colas con Redis y workers.
- Base para modelos predictivos de no-show, ocupacion y retencion.
