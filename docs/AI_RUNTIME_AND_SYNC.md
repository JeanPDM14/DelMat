# Ejecucion de IA, sincronizacion e imagenes

## Decisiones implementadas

- DelMat mantiene FastAPI/React como capa propia.
- Orthanc queda como PACS/DICOM local.
- `ai_gateway` queda como microservicio separado para ejecutar IA medica sin meter logica pesada dentro del backend clinico.
- MedGemma nunca firma ni diagnostica automaticamente; siempre genera `preinforme_ia_no_validado`.
- Las cargas manuales de imagen crean `FileAttachment` e `ImagingStudy` aunque Orthanc aun no haya recibido el estudio.
- Google Calendar/Meet se sincroniza desde la agenda interna; el titulo externo debe ser neutro.
- Keycloak queda preparado para SSO/OIDC.
- SonarQube, PyTest, Cypress/Playwright y Sentry quedan como ruta de QA/observabilidad.

## Programas recomendados para ejecutar IA

1. `ai_gateway` local del proyecto
   - Mejor para desarrollo y pruebas seguras.
   - Endpoint: `POST /analyze`.
   - Modo actual: `mock_safe`.
   - Futuro: conectar PyTorch, Transformers, MedGemma o un runtime GPU.

2. Python + PyTorch/Transformers en GPU local
   - Mejor para laboratorio, validacion interna y pruebas con imagenes anonimizadas.
   - Requiere GPU NVIDIA si se trabaja con modelos grandes.

3. Google Colab o Colab Enterprise
   - Mejor para notebooks, fine-tuning, experimentos y validacion antes de produccion.

4. Vertex AI Model Garden
   - Mejor para produccion online con endpoint HTTPS, escalado y monitoreo cloud.
   - Se conecta al backend con `MEDGEMMA_ENDPOINT`.

5. Batch externo para investigacion
   - Mejor para analizar cohortes anonimizadas y medir sensibilidad/especificidad de la IA.
   - Usa `/api/data-export-jobs` como salida controlada.

Referencias oficiales utiles:

- MedGemma: https://developers.google.com/health-ai-developer-foundations/medgemma
- MedGemma get started: https://developers.google.com/health-ai-developer-foundations/medgemma/get-started
- Orthanc: https://www.orthanc-server.com/static.php?page=documentation
- Keycloak Docker: https://www.keycloak.org/getting-started/getting-started-docker
- RxNorm/RxNav API: https://lhncbc.nlm.nih.gov/RxNav/APIs/index.html

## Flujo sincronizado de imagenes

1. Usuario carga DICOM/JPG/PNG/PDF/TIFF en `POST /api/imaging/studies/upload`.
2. Backend guarda archivo en almacenamiento local configurable.
3. Backend crea `FileAttachment` e `ImagingStudy`.
4. Si hay `orthanc_study_id`, se genera URL del visor Orthanc.
5. Si no hay Orthanc aun, el estudio queda como `subido_manual_pendiente_orthanc`.
6. Usuario autorizado pulsa `Analizar con IA`.
7. Backend envia solo metadata desidentificada a `MEDGEMMA_ENDPOINT` o usa modo demo seguro.
8. Medico/radiologo acepta, corrige, descarta o firma.
9. El informe final se exporta como `DiagnosticReport` FHIR inicial.

## Flujo sincronizado de agenda

1. La cita se crea primero en DelMat.
2. `/api/appointments/{id}/sync-google` genera o actualiza `google_calendar_event_id`.
3. Para teleconsulta se genera `google_meet_link`.
4. El titulo externo debe ser neutro: "Cita medica" o "Teleconsulta".
5. El motivo clinico y diagnostico no se envian a Google Calendar.

## Flujo de seguridad clinica

1. Diagnostico se selecciona desde CIE-10/SNOMED.
2. Medicamento se selecciona desde catalogo RxNorm/OpenFDA.
3. `/api/cdss/evaluate-prescription` cruza alergias, diagnosticos y reglas.
4. Si hay riesgo alto, se crea `ClinicalAlert`.
5. La firma de receta debe exigir revision o justificacion segun regla.
