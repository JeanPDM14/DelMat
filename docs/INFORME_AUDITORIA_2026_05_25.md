# Informe de Auditoría DelMat - Software Médico

**Fecha:** 2026-05-25
**Auditor:** Claude (Sonnet 4.5)
**Alcance:** Backend (FastAPI), Frontend (React/TS), AI Gateway, Infraestructura

---

## Resumen Ejecutivo

El sistema DelMat es un EMR (Electronic Medical Record) modular con cobertura amplia:
HCE, agenda, facturación, imágenes/PACS, IA preliminar, hospitalización y CRM. La
arquitectura es razonable (FastAPI + React + PostgreSQL + Redis + Orthanc), pero
**no es apto para producción médica en su estado actual** debido a vulnerabilidades
de seguridad críticas relacionadas con el manejo de PHI (Protected Health Information).

### Métricas de código

| Archivo                          | Líneas | Estado                                  |
|----------------------------------|--------|-----------------------------------------|
| `backend/app/main.py`            | 889    | Monolítico, requiere división en routers |
| `backend/app/models.py`          | 809    | OK estructura, falta indexación FK      |
| `backend/app/schemas.py`         | 1083   | OK                                      |
| `backend/app/clinical_services.py` | 830  | OK                                      |
| `backend/app/imaging_services.py` | 596   | OK                                      |
| `frontend/src/App.tsx`           | 5027   | **Crítico: monolito React**             |
| `backend/tests/test_api.py`      | 457    | Sin tests de auth/RBAC                  |

---

## Hallazgos por Prioridad

### P0 - Críticos (bloquean producción médica)

#### P0-1: Toda la API expone PHI sin autenticación
**Severidad:** Crítica
**Ubicación:** `backend/app/main.py` (todos los endpoints excepto `/health` y `/api/auth/login`)

El backend acepta el token JWT del frontend (`apiClient.ts:70` envía
`Authorization: Bearer ...`) pero **ningún endpoint usa `Depends(get_current_user)`**.
Cualquier llamada anónima a `/api/patients`, `/api/clinical-encounters`,
`/api/users`, `/api/audit-logs`, etc. retorna datos clínicos reales.

**Impacto:**
- Violación de confidencialidad médica
- No conforme con HIPAA / Ley 29733 (Perú) / GDPR
- Cualquier usuario sin login puede crear, modificar o leer historias clínicas

**Fix:**
- Implementar `get_current_user` y `require_permission(code)` en `security.py`
- Aplicar a TODOS los endpoints clínicos y administrativos
- Solo `/health`, `/api/auth/login`, `/api/system/diagnostics` (degradado) pueden ser anónimos
- Validar que `organization_id` provenga del token, no del query param

#### P0-2: CORS con wildcard + credenciales habilitadas
**Severidad:** Crítica
**Ubicación:** `backend/app/main.py:26-32`

```python
allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
allow_credentials=True,
```

Combinación prohibida por la especificación CORS y rechazada por navegadores
modernos, pero algunos clientes (curl, Postman, ataques server-side) lo aprovechan.
Permite a cualquier origen lanzar peticiones autenticadas.

**Fix:** Quitar `"*"`, mantener únicamente los orígenes válidos. Usar variable de
entorno `DELMAT_ALLOWED_ORIGINS` parseable.

#### P0-3: JWT_SECRET con fallback inseguro
**Severidad:** Crítica
**Ubicación:** `backend/app/security.py:27`

```python
return jwt.encode(payload, os.getenv("JWT_SECRET", "change-me-in-production"), ...)
```

Si `JWT_SECRET` no está definido en producción, se firma con `"change-me-in-production"`.
Como `validate_runtime_configuration()` solo bloquea cuando `DELMAT_ENV=production`,
un despliegue mal configurado emite tokens triviales de forjar.

**Fix:**
- Cargar el secreto una sola vez al iniciar y rechazar si está vacío o es el valor por defecto.
- Mover a settings tipados (`pydantic-settings`).

#### P0-4: OAuth Google Calendar - state no validado (CSRF)
**Severidad:** Alta
**Ubicación:** `backend/app/settings_services.py:457-507`

`handle_google_oauth_callback()` solo guarda `state` como `last_state`, sin compararlo
con `last_oauth_state` emitido en `start_google_oauth()`. Permite ataques CSRF
en el flujo OAuth (atacante puede inyectar tokens propios en la cuenta de la víctima).

**Fix:** Comparar `state` recibido vs `last_oauth_state` almacenado y rechazar
si no coinciden. Limpiar el state tras consumir.

#### P0-5: CSV Injection en exportación de reportes
**Severidad:** Alta
**Ubicación:** `backend/app/main.py:145-168` (`export_report`)

Los campos como nombres de pacientes o descripciones de diagnóstico se escriben
en CSV sin escapar. Un valor como `=cmd|'/c calc'!A1` ejecutaría comandos en Excel.

Adicionalmente, `report_type` no tiene whitelist y `payload: dict` no está validado.

**Fix:**
- Sanitizar valores que empiezan con `=`, `+`, `-`, `@` o tab/CR.
- Validar `report_type` contra enum tipado.
- Reemplazar `payload: dict` por `schemas.ReportExportRequest`.

#### P0-6: Audit log hardcodea organization_id=1
**Severidad:** Alta
**Ubicación:** `backend/app/crud.py:353-377` (`create_audit_log`)

```python
audit = models.AuditLog(organization_id=1, ...)
```

Rompe el multi-tenant. Auditoría de la organización 2 termina atribuida a la 1.

**Fix:** Aceptar `organization_id` desde el llamador y, mientras no haya autenticación,
inferirlo del recurso afectado.

#### P0-7: Credenciales Orthanc por defecto hardcodeadas
**Severidad:** Alta
**Ubicación:** `backend/app/imaging_services.py:39-44`

```python
"username": os.getenv("ORTHANC_USERNAME") or config.get("username") or "orthanc",
"password": os.getenv("ORTHANC_PASSWORD") or config.get("password") or "orthanc",
```

Si fallan ambos, se intenta conexión con `orthanc/orthanc`. En producción podría
quedar como credencial real si nunca se configura PACS correctamente.

**Fix:** Lanzar `HTTPException 503` con mensaje claro si no hay credenciales válidas.

---

### P1 - Importantes (calidad y mantenibilidad)

#### P1-1: `on_event` deprecated en FastAPI
**Ubicación:** `backend/app/main.py:37`

Reemplazar `@app.on_event("startup")` por `lifespan` async context manager.

#### P1-2: `payload: dict` sin validación
**Ubicación:** `backend/app/main.py:146` (`export_report`), `main.py:379` (`update_appointment`)

Aceptar Pydantic schemas tipados.

#### P1-3: `App.tsx` con 5027 líneas
Imposible de mantener y revisar. Dividir mínimo en:
- `App.tsx` - Routing y shell
- `views/` - Una carpeta por vista (Dashboard, Patients, Appointments, etc.)
- `components/` - Botón, Input, Modal compartidos
- `hooks/` - useCurrentUser, useApiQuery, useToasts
- `lib/` - mapping/normalización

#### P1-4: `main.py` con 889 líneas
Dividir con `APIRouter`:
- `routers/auth.py`
- `routers/patients.py`
- `routers/clinical.py`
- `routers/imaging.py`
- `routers/billing.py`
- `routers/admin.py`
- `routers/system.py`

#### P1-5: `create_all` en startup duplica Alembic
**Ubicación:** `backend/app/main.py:18`

`models.Base.metadata.create_all(bind=engine)` solo debe correr en entorno de desarrollo
SQLite. En producción con PostgreSQL, Alembic gestiona el esquema.

#### P1-6: Sin rate limiting en `/api/auth/login`
Vulnerable a fuerza bruta. Implementar `slowapi` o middleware basado en Redis.

#### P1-7: Sin error handlers globales
Exceptions sin tipar (httpx, valueerrors) escapan como 500 sin contexto.

#### P1-8: AI Gateway sin autenticación interna
**Ubicación:** `ai_gateway/main.py`

Cualquier proceso en la red Docker puede invocar `/analyze`. Aunque solo se llama desde
backend, debería requerir token compartido (`AI_GATEWAY_TOKEN`).

#### P1-9: `payload.client_secret` se logea en error de OAuth
**Ubicación:** `settings_services.py:493-495`

Cuando falla el intercambio de token, `str(exc)` puede incluir el `client_secret`.
Sanitizar antes de almacenar como `oauth_error`.

---

### P2 - Mejoras recomendadas

- **P2-1:** Paginación sin total count - el frontend no puede mostrar "1-100 de 3500".
- **P2-2:** Sin tests de auth/RBAC en `test_api.py`.
- **P2-3:** No hay pre-commit hooks (ruff, mypy, eslint).
- **P2-4:** `validate_runtime_configuration()` debe correr ANTES de crear tablas.
- **P2-5:** AuditLog debería usar JSONB en PostgreSQL para queries eficientes.
- **P2-6:** Falta logging estructurado (json) con request_id.
- **P2-7:** Sin reintentos / circuit breaker en llamadas a Orthanc / AI Gateway.
- **P2-8:** Patient.document_id no es único - permite duplicados.
- **P2-9:** Sin validación de fortaleza de contraseña en `PasswordChangeRequest`.
- **P2-10:** El frontend resuelve URLs por orden incluyendo Cloudflare tunnel - frágil para clínicas con tunnel apagado.

---

## Plan de Corrección Ejecutado

### Fase 1: Seguridad P0 (esta auditoría)

1. **Autenticación obligatoria en endpoints clínicos**
   - Nuevo módulo `security.py` con `get_current_user`, `require_permission`
   - Aplicar a `main.py` endpoints sensibles
2. **CORS endurecido**
   - Lista blanca desde env, sin wildcard cuando hay credenciales
3. **JWT_SECRET sin fallback inseguro**
   - Settings tipados con `pydantic-settings`
   - Falla inmediata si está vacío
4. **OAuth state validation**
   - Compare state Google contra valor guardado
5. **CSV injection mitigation**
   - Sanitizar prefijos peligrosos
   - Schema tipado para `report_type`
6. **AuditLog multi-tenant**
   - Recibir `organization_id` real
7. **Orthanc credentials**
   - Eliminar fallback "orthanc/orthanc"

### Fase 2: Mejoras P1 (esta auditoría)

8. **lifespan FastAPI**
9. **Schemas tipados en endpoints `dict`**
10. **`models.Base.metadata.create_all` solo en dev**
11. **Rate limiting login**
12. **Error handlers globales**

### Fase 3: Refactor estructural (recomendado, fuera de scope inmediato)

- Dividir `App.tsx` en componentes
- Dividir `main.py` en routers
- Crear suite de tests autenticados

---

## Apéndice: Comandos para verificar

```powershell
# Tests backend
cd backend
pytest -q

# Build frontend
cd ../frontend
npm run build

# Lint (recomendado agregar)
ruff check backend/app
npx tsc --noEmit
```
