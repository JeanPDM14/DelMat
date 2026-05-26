# DelMat
# Clinica DelMat Medical Platform

Sistema medico modular para consultorios, centros medicos, clinicas privadas y hospitales pequenos/medianos. La base toma patrones conceptuales de Bahmni/OpenMRS, DriCloud, Nimbo y Medesk, sin copiar marcas, logos, assets ni codigo propietario.

## Stack

- Backend: FastAPI, SQLAlchemy, Pydantic, OpenAPI/Swagger.
- Frontend: React + TypeScript + Vite + Tailwind CSS.
- Base de datos: PostgreSQL.
- Cache/colas preparadas: Redis.
- Contenedores: Docker Compose.

## Modulos iniciales

- Historia clinica electronica.
- Pacientes y contactos.
- Agenda, citas y teleconsultas.
- Facturacion, caja, productos e inventario.
- Imagenes medicas, Orthanc PACS/RIS, preinformes IA seguros y exportacion FHIR.
- Plantillas clinicas configurables por especialidad.
- Terminologia clinica CIE-10/SNOMED/RxNorm, vademecum inicial y reglas CDSS.
- Agenda preparada para sincronizacion Google Calendar/Meet.
- Configuracion avanzada editable: identidad de clinica, sedes, roles, HCE, agenda, facturacion, modulos e integraciones.
- SSO preparado con Keycloak y monitoreo/QA con Sentry/SonarQube/Cypress/Playwright.
- Ticketera ESC/POS preparada mediante print jobs.
- CRM, marketing y mensajes.
- Hospitalizacion, camas, ordenes y enfermeria.
- Analitica, reportes, configuracion, integraciones y soporte.
- Multi-clinica, multi-sede, roles, permisos, auditoria y soft delete clinico.

## Inicio rapido con Docker

```bash
docker compose up --build
```

Servicios:

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- Swagger/OpenAPI: http://localhost:8000/docs
- PostgreSQL: localhost:5432
- Redis: localhost:6379
- Orthanc: http://localhost:8042 (`orthanc` / `orthanc`)
- AI Gateway: http://localhost:8010/health
- Keycloak: http://localhost:8080 (`admin` / `admin`)
- SonarQube QA opcional: `docker compose --profile qa up sonarqube`

Credenciales iniciales:

- Usuario: `doctor@delmat.local`
- Contrasena: `Demo2026!`

## Desarrollo local

Backend:

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Migraciones

El proyecto incluye Alembic. Para aplicar la migracion inicial:

```bash
cd backend
alembic upgrade head
```

Durante desarrollo, el backend tambien crea las tablas al iniciar para facilitar pruebas locales.
Si ya existia una base local creada antes del modulo de imagenes/IA, ejecutar `alembic upgrade head` creara las tablas nuevas.

## API principal

- `GET /health`
- `POST /api/auth/login`
- `GET/POST /api/patients`
- `PATCH/DELETE /api/patients/{id}`
- `POST /api/patients/{id}/photo`
- `GET /api/patients/{id}/summary`
- `GET/POST /api/appointments`
- `GET/POST /api/consultations`
- `POST /api/clinical-encounters`
- `GET/POST /api/clinical-notes`
- `GET/POST /api/products-services`
- `GET/POST /api/invoices`
- `GET/POST /api/payments`
- `GET/POST /api/cash-sessions`
- `GET /api/print-jobs`
- `POST /api/print-jobs/tickets`
- `GET/POST /api/imaging/studies`
- `POST /api/imaging/studies/upload`
- `POST /api/imaging/orthanc/sync`
- `POST /api/files/upload`
- `POST /api/imaging/studies/{id}/analyze`
- `GET /api/imaging/ai-analyses`
- `POST /api/imaging/ai-analyses/{id}/review`
- `GET/POST /api/diagnostic-reports`
- `GET /api/fhir/imaging-studies/{id}`
- `GET /api/fhir/diagnostic-reports/{id}`
- `GET/POST /api/clinical-templates`
- `GET/POST /api/users`
- `GET/PATCH/DELETE /api/users/{id}`
- `PUT /api/users/{id}/roles`
- `PATCH /api/users/{id}/password`
- `GET /api/users/{id}/effective-permissions`
- `GET/POST /api/roles`
- `GET /api/roles/{id}`
- `PATCH /api/roles/{id}`
- `PUT /api/roles/{id}/permissions`
- `GET /api/permissions`
- `GET /api/terminology/concepts/search`
- `POST /api/terminology/concepts/import-csv`
- `GET/POST /api/medication-catalog`
- `POST /api/cdss/evaluate-prescription`
- `POST /api/appointments/{id}/sync-google`
- `GET/PATCH /api/settings`
- `POST /api/settings/logo`
- `POST /api/settings/google-calendar/oauth/start`
- `GET /api/settings/google-calendar/oauth/callback`
- `POST /api/settings/google-calendar/test-sync`
- `GET /api/integrations/readiness`
- `GET/POST /api/ai-runtime-settings`
- `GET/POST /api/data-export-jobs`
- `GET/POST /api/leads`
- `GET/POST /api/telemedicine-sessions`
- `GET/POST /api/hospital-admissions`
- `GET/POST /api/support-tickets`
- `GET /api/reports/overview`

## Imagenes medicas + IA

- Orthanc queda incluido en Docker Compose con volumen persistente `orthanc_data`.
- Las credenciales de Orthanc se toman desde `.env` (`ORTHANC_USERNAME`, `ORTHANC_PASSWORD`) y no deben publicarse en repositorios ni artefactos de despliegue.
- El backend puede sincronizar metadata real desde Orthanc con `POST /api/imaging/orthanc/sync`.
- Si una imagen todavia no esta en Orthanc, `POST /api/imaging/studies/upload` acepta DICOM/JPG/PNG/PDF/TIFF, guarda el archivo y crea un estudio interno pendiente de sincronizacion PACS.
- El backend lee configuracion PACS/RIS desde variables de entorno (`ORTHANC_URL`, `ORTHANC_USERNAME`, `ORTHANC_PASSWORD`) o desde `IntegrationSetting`.
- El adaptador de imagenes separa metadata DICOM identificable de `deidentified_metadata` antes de enviarla al flujo IA.
- MedGemma no genera hallazgos ficticios si falta `MEDGEMMA_ENDPOINT`; el estudio queda pendiente de configuracion IA real. En Docker, `MEDGEMMA_ENDPOINT` apunta al `ai_gateway` local.
- Todo resultado IA se guarda como `preinforme_ia_no_validado`, con estado `borrador`; nunca reemplaza el informe medico ni firma automaticamente.
- La firma o correccion requiere revision humana mediante `/api/imaging/ai-analyses/{id}/review`.

## Donde ejecutar la IA

- Desarrollo local: `ai_gateway` FastAPI incluido en este repositorio, modo mock seguro y listo para conectar PyTorch/Transformers.
- Experimentos/fine-tuning: notebooks de Colab/Colab Enterprise o entorno local con GPU NVIDIA.
- Produccion online: Vertex AI Model Garden o un endpoint HTTPS propio; configurar la URL en `MEDGEMMA_ENDPOINT`.
- Batch/investigacion: jobs externos que consuman exportaciones anonimizadas de `/api/data-export-jobs`.

## Caja y ticketera

- Las sesiones de caja se modelan por organizacion, sede y usuario.
- La ticketera termica queda preparada con `PrintJob` y comandos ESC/POS serializados.
- La conexion fisica a impresora se activa despues con configuracion local de dispositivo o servicio de impresion.

## Configuracion avanzada y Google Calendar

- La URL inicial del API para el frontend es `https://attempt-vii-perception-forward.trycloudflare.com`; tambien se puede editar desde Configuracion > Integraciones porque los tuneles Cloudflare pueden cambiar.
- El frontend usa `apiFetch()`: primero la URL guardada en la UI, luego `VITE_API_URL`, luego el valor Cloudflare por defecto.
- Google Calendar OAuth queda preparado para credenciales reales. Ingrese `Client ID` y `Client Secret` en Configuracion > Agenda; el secreto se envia al backend y siempre se devuelve enmascarado.
- Redirect URI sugerido: `https://attempt-vii-perception-forward.trycloudflare.com/api/settings/google-calendar/oauth/callback`.
- Para Google Meet, el adaptador queda listo para crear eventos con `conferenceData.createRequest` cuando se conecte OAuth real.

## Pacientes e HCE funcional

- La foto del paciente se sube con `POST /api/patients/{id}/photo` y se sirve desde `/storage`.
- La consulta integral se guarda de forma transaccional con `POST /api/clinical-encounters`: crea consulta, evolucion SOAP, signos vitales, diagnostico CIE-10, receta y ordenes.
- Los adjuntos clinicos se suben con `POST /api/files/upload` y quedan vinculados a paciente/consulta.
- El catalogo CIE-10 puede buscarse por codigo o descripcion; para cargar un catalogo amplio use `POST /api/terminology/concepts/import-csv` con columnas `code` y `display`.

## Usuarios y RBAC

- La pantalla Usuarios usa CRUD real contra FastAPI: crear, editar, desactivar/reactivar, cambiar contrasena y asignar roles.
- La autorizacion granular se modela con `Role`, `Permission`, `RolePermission` y `UserRole`; `role_title` queda solo como etiqueta visual.
- Los permisos efectivos se calculan en `/api/users/{id}/effective-permissions` y se auditan los cambios de usuarios, roles y permisos.
- Las respuestas y auditorias administrativas no devuelven `hashed_password`, contrasenas ni secretos OAuth en claro.

## Documentacion

- Arquitectura, analisis de referencias, mapa de modulos, modelo inicial y backlog: [docs/TECHNICAL_ARCHITECTURE.md](docs/TECHNICAL_ARCHITECTURE.md)
- Ejecucion de IA, sincronizacion, carga de imagenes, Google Calendar y CDSS: [docs/AI_RUNTIME_AND_SYNC.md](docs/AI_RUNTIME_AND_SYNC.md)

## Notas de seguridad

- No se elimina informacion clinica de forma irreversible; se usa anulacion logica con auditoria.
- Las contrasenas se almacenan con hash bcrypt.
- El modelo incluye separacion por organizacion y sede.
- La autenticacion emite JWT firmado. Para produccion se deben completar refresh tokens, 2FA obligatorio por rol, cifrado de campos sensibles y politicas de backup.
