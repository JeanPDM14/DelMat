# Informe de Correccion Funcional DelMat

Fecha: 2026-05-25

## Diagnostico

Se detectaron fallas funcionales causadas por cuatro puntos principales:

1. El frontend dependia de una URL Cloudflare temporal guardada en `localStorage`. Si el tunel caia, la app seguia intentando usar esa URL y parecia que ningun boton funcionaba.
2. Varias acciones clinicas usaban IDs fijos (`provider_id`, `requested_by_id`, `uploaded_by_id`). Eso rompia flujos cuando el usuario real o el medico seleccionado no coincidian con el ID 1.
3. Algunos botones eran solo avisos o `window.print()` sin accion operativa: aceptar borrador IA, exportar reportes y diagnostico de ayuda.
4. El agente de ayuda no diagnosticaba el sistema real. No distinguia entre API caida, CIE-10 incompleto, Google sin credenciales, AI Gateway desconectado u Orthanc pendiente.

## Correcciones Implementadas

### Cliente API estable

Se creo `frontend/src/apiClient.ts` como punto unico de comunicacion con FastAPI.

Prioridad de conexion:

1. URL validada por configuracion local.
2. `VITE_API_URL`.
3. Proxy local `/api` cuando la app corre en localhost.
4. `http://127.0.0.1:8000`.
5. Cloudflare como ultimo fallback, no como dependencia obligatoria.

La configuracion ya no guarda automaticamente Cloudflare si `/health` falla. Ahora existen acciones reales para:

- Probar API.
- Usar API local.
- Guardar API validada.

### Configuracion editable y sincronizada

La vista de configuracion mantiene el valor recibido desde backend, pero exige validacion antes de usarlo como API local activa. Tambien muestra estado por seccion: `sin cambios`, `guardando`, `guardado` o `error`.

El `Redirect URI` de Google Calendar sigue editable y se envia al backend mediante `/api/settings/google-calendar/oauth/start`.

### HCE y CIE-10

La HCE conserva el flujo SOAP y ahora exige seleccionar un diagnostico CIE-10 valido antes de guardar. La busqueda mantiene respuesta local inmediata para codigos frecuentes (`M62.4`, `M624`, `J09`, `J029`) y se fusiona con PostgreSQL cuando el backend responde.

La consulta integral envia campos separados:

- `diagnosisCode`
- `diagnosisDescription`
- `diagnosisSystem`

### Eliminacion de IDs fijos

Se agrego `currentUser` en frontend. Los flujos de consulta, adjuntos, imagenes, IA, caja, ticketera, hospitalizacion, soporte y Google usan el usuario actual o el profesional seleccionado.

La HCE e Imagenes + IA incluyen selector de profesional responsable cuando se requiere trazabilidad clinica.

### Botones funcionales

- `Aceptar borrador IA` ahora llama `POST /api/imaging/ai-analyses/{id}/review`.
- `Exportar CSV` llama `POST /api/reports/export`.
- `Validar receta` ya usa `/api/cdss/evaluate-prescription`.
- `Probar AI Gateway` usa `/api/ai-runtime/health` y no bloquea la app si Docker no esta activo.

### AI Gateway seguro

Si Docker, `AI_GATEWAY_URL` o `MEDGEMMA_ENDPOINT` no estan disponibles, el sistema entra en modo seguro. No falla la HCE y no firma informes automaticamente.

### Agente de ayuda real

Se agrego `GET /api/system/diagnostics` en FastAPI y un agente React que muestra problemas accionables:

- API no responde.
- Catalogo CIE-10 incompleto.
- Google Calendar sin credenciales.
- AI Gateway en modo seguro.
- Orthanc no habilitado.

Cada alerta lleva al modulo correspondiente.

### Reportes

Se agrego `POST /api/reports/export`, que genera CSV real con pacientes, citas y diagnosticos segun el tipo de reporte.

### Produccion local

Se actualizo `frontend/vite.config.ts` para que el proxy use `http://127.0.0.1:8000` por defecto. Cloudflare queda opcional via `VITE_API_URL` o configuracion validada.

Se agregaron ignores para bases SQLite locales:

- `backend/delmat_runtime.db`
- `backend/test_browser_runtime.db`

## Pruebas Ejecutadas

Backend:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\test-backend.ps1
```

Resultado: `13 passed`.

Frontend:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-frontend.ps1
```

Resultado: build TypeScript/Vite exitoso.

## Nota Operativa

Para ejecutar localmente:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run-backend.ps1
powershell -ExecutionPolicy Bypass -File scripts\run-frontend.ps1
```

Abrir:

```text
http://127.0.0.1:5173
```

Google Calendar requiere credenciales reales de Google Cloud. Sin ellas el estado correcto es `configuration_required` o `pending_credentials`, no exito simulado.
