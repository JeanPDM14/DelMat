# Changelog - Auditoría DelMat 2026-05-26

Aplicado automáticamente como resultado de la auditoría de seguridad
documentada en [`INFORME_AUDITORIA_2026_05_25.md`](INFORME_AUDITORIA_2026_05_25.md).

## Resumen

- **18/18 tests backend pasaron** (13 originales + 5 nuevos de seguridad)
- **Frontend build OK** (`tsc && vite build` exitoso, 1461 modules)
- **0 endpoints clínicos expuestos sin autenticación** (antes: 100% expuestos)
- **CORS endurecido** (sin wildcard cuando hay credenciales)
- **JWT_SECRET seguro** (rechaza valores débiles en producción)
- **CSRF OAuth bloqueado** (state validado contra valor emitido)
- **CSV injection mitigada** (sanitización Excel formula prefixes)

## Archivos modificados

### Nuevos

| Archivo | Descripción |
|---------|-------------|
| `backend/app/config.py` | Settings centralizadas con `pydantic-settings`. Falla rápido si JWT/ORTHANC faltan en producción. |
| `docs/INFORME_AUDITORIA_2026_05_25.md` | Informe completo de hallazgos. |
| `docs/CHANGELOG_AUDITORIA_2026_05_26.md` | Este archivo. |

### Reescritos

| Archivo | Cambios principales |
|---------|---------------------|
| `backend/app/security.py` | Auth completo: `get_current_user`, `require_permission`, `require_any_permission`, `ensure_organization_access`, `has_permission`, `get_user_effective_permission_codes`. Usa `Settings` para JWT y rechaza tokens inválidos con 401. |
| `backend/app/database.py` | Usa `Settings.database_url`, `pool_pre_ping=True`. |
| `backend/app/main.py` | Reescrito: lifespan moderno, CORS estricto, error handlers globales con sanitización, rate limiting login, autenticación obligatoria en todos los endpoints clínicos/admin (excepto `/health`, `/api/auth/login`, `/api/ai-runtime/health`). `export_report` ahora usa schema tipado + CSV-injection guard. |
| `backend/app/crud.py` | Funciones aceptan `audit_user_id` y `audit_organization_id`. Audit log multi-tenant correcto. Redacta secretos antes de auditar. |
| `backend/tests/test_api.py` | Tests usan `_admin_token()` para autenticarse. Nuevos tests: `test_unauthenticated_clinical_endpoints_return_401`, `test_login_with_invalid_credentials_returns_401`, `test_login_rate_limit_returns_429_after_many_attempts`, `test_reports_export_rejects_unknown_report_type`, `test_oauth_callback_rejects_invalid_state`. |
| `ai_gateway/main.py` | Endpoint `/analyze` ahora opcionalmente protegido por `AI_GATEWAY_TOKEN`. `/health` permanece público. |

### Modificados

| Archivo | Cambios |
|---------|---------|
| `backend/app/imaging_services.py` | `get_orthanc_config` elimina fallback `"orthanc"/"orthanc"`. Nuevo `require_orthanc_config` (lanza 503 sin credenciales). `_ai_gateway_auth_headers` para enviar `Bearer` al gateway. |
| `backend/app/settings_services.py` | `handle_google_oauth_callback` ahora valida `state` contra `last_oauth_state` (anti-CSRF). `_sanitize_oauth_error` evita filtrar `client_secret`. |
| `backend/app/schemas.py` | Nuevos schemas tipados: `ReportExportRequest`, `AppointmentUpdate`, `SystemDiagnosticsRequest`. `AiImagingReviewRequest.reviewed_by_id` ahora opcional (se infiere del usuario actual). |
| `backend/app/seed.py` | Añade permisos `users.manage`, `organizations.manage`, `branches.manage`. Amplía permisos del rol "Medico" para uso clínico completo. |
| `docker-compose.yml` | AI Gateway recibe `AI_GATEWAY_TOKEN`. Backend recibe `JWT_SECRET`, `DELMAT_ENV`, `DELMAT_ALLOWED_ORIGINS`, `AI_GATEWAY_TOKEN`, `AI_GATEWAY_URL`. Frontend `VITE_API_URL` default ahora apunta a `localhost:8000` (Cloudflare opcional). |
| `.env.example` | Documenta todas las variables nuevas con comentarios y comando para generar `JWT_SECRET`. |

## Vulnerabilidades cerradas

| Código | Severidad | Descripción | Estado |
|--------|-----------|-------------|--------|
| P0-1 | Crítica | API expone PHI sin autenticación | ✅ Cerrada |
| P0-2 | Crítica | CORS wildcard + credentials | ✅ Cerrada |
| P0-3 | Crítica | JWT_SECRET fallback inseguro | ✅ Cerrada |
| P0-4 | Alta | OAuth state no validado (CSRF) | ✅ Cerrada |
| P0-5 | Alta | CSV Injection en export reports | ✅ Cerrada |
| P0-6 | Alta | AuditLog hardcoded organization_id=1 | ✅ Cerrada |
| P0-7 | Alta | Credenciales Orthanc default `orthanc/orthanc` | ✅ Cerrada |
| P1-1 | Media | `on_event` deprecated | ✅ Cerrada (lifespan) |
| P1-2 | Media | `payload: dict` sin validación | ✅ Cerrada (schemas tipados) |
| P1-5 | Media | `create_all` siempre activo | ✅ Cerrada (solo dev/sqlite) |
| P1-6 | Media | Sin rate limiting en login | ✅ Cerrada (in-memory; migrar a Redis multi-instance) |
| P1-7 | Media | Sin error handlers globales | ✅ Cerrada |
| P1-8 | Media | AI Gateway sin auth interna | ✅ Cerrada (token opcional) |
| P1-9 | Media | `client_secret` posiblemente loggeado | ✅ Cerrada |

## Recomendaciones pendientes (P2 / refactor estructural)

Quedan fuera del scope inmediato pero documentadas en el informe:

- **P1-3:** Dividir `frontend/src/App.tsx` (5027 líneas) en componentes/views.
- **P1-4:** Dividir `backend/app/main.py` con `APIRouter`.
- **P2-1:** Paginación con `total count`.
- **P2-3:** Pre-commit hooks (`ruff`, `mypy`, `eslint`).
- **P2-5:** Migrar audit log a JSONB en PostgreSQL.
- **P2-6:** Logging estructurado JSON con `request_id`.
- **P2-7:** Circuit breaker en llamadas Orthanc / AI Gateway.
- **P2-8:** Constraint único en `Patient.document_id`.
- **P2-9:** Validación de fortaleza de contraseña.

## Comandos de verificación

```powershell
# Backend tests
powershell -ExecutionPolicy Bypass -File scripts\test-backend.ps1
# Resultado esperado: 18 passed

# Frontend build
powershell -ExecutionPolicy Bypass -File scripts\build-frontend.ps1
# Resultado esperado: built without errors
```

## Migración para administradores

Si ya tienes una instalación corriendo:

1. Genera un `JWT_SECRET` real:
   ```powershell
   D:\path\to\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. Actualiza tu `.env` con `JWT_SECRET=<valor generado>`.
3. Define `DELMAT_ALLOWED_ORIGINS=https://tu-dominio.com` (sin `*`).
4. Reinicia el backend; los usuarios deberán volver a loguearse (los tokens viejos quedarán inválidos).
5. Verifica permisos asignados a cada usuario en `/api/users/{id}/effective-permissions`.
6. Si usas Google Calendar, los nuevos flujos OAuth validarán `state` automáticamente.

## Próximos pasos recomendados

1. Configurar Sentry (`SENTRY_DSN`) para captura de excepciones en producción.
2. Habilitar HTTPS y HSTS en el reverse proxy (nginx/traefik).
3. Implementar refresh tokens (actualmente solo access token de 8h).
4. Habilitar 2FA por rol clínico.
5. Migrar rate limiting a Redis si se escala a múltiples instancias.
