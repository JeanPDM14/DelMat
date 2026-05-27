# Seguridad — Clinica DelMat

> Estado al 2026-05-26. Cubre el modelo de seguridad efectivamente
> implementado en `main` + ramas F1 ya mergeadas (auth JWT obligatoria,
> RBAC, refresh tokens en cookie httpOnly, lockout suave, audit).
> Pendiente roadmap al final.

## Modelo de autenticacion

Dos tokens en juego:

| Token | TTL | Donde vive | Quien lo usa |
|---|---|---|---|
| **Access token** (JWT) | `ACCESS_TOKEN_MINUTES` (default 15min) en flujo nuevo; `JWT_EXPIRE_MINUTES` (default 480min = 8h) en flujo legacy | Header `Authorization: Bearer <token>` desde el frontend (memoria o localStorage) | Cualquier endpoint protegido (`Depends(get_current_user)`) |
| **Refresh token** | `REFRESH_TOKEN_DAYS` (default 7 dias) | Cookie httpOnly `delmat_refresh`, `path=/api/auth`, `Secure` segun env, `SameSite=Lax` | Solo `/api/auth/refresh` y `/api/auth/logout` |

### Flujo

```
POST /api/auth/login {email, password}
  -> 200 { access_token, token_type:"bearer", user }
     Set-Cookie: delmat_refresh=...; HttpOnly; Secure; SameSite=Lax; Path=/api/auth

GET /api/cualquier-cosa
  Header: Authorization: Bearer <access_token>
  -> 200 datos / 401 si expirado o invalido

POST /api/auth/refresh
  Cookie automatica
  -> 200 { access_token (15min), token_type, expires_in }
     Set-Cookie: delmat_refresh=NUEVO; HttpOnly; Secure; SameSite=Lax; Path=/api/auth
  (el refresh viejo queda revoked; reusarlo devuelve 401)

POST /api/auth/logout
  Cookie automatica
  -> 200 { status:"ok" }
     Set-Cookie elimina delmat_refresh
```

### Refresh tokens — invariantes

- El plano del refresh **nunca** se persiste. La tabla `refresh_tokens`
  guarda solo el SHA-256 (`token_hash`) y metadata (user_agent,
  ip_address, expires_at, revoked_at, rotated_from_id).
- Cada rotacion crea una fila nueva apuntando a la anterior con
  `rotated_from_id`. Esto permite reconstruir cadenas y detectar reuso.
- Si un atacante intenta usar un refresh ya rotado, la BD ya tiene
  `revoked_at` puesto -> rechazo 401 inmediato.
- Logout marca `revoked_at`. Si se sospecha compromiso de un usuario,
  ejecutar:
  ```python
  from app.security import revoke_all_refresh_tokens_for_user
  revoke_all_refresh_tokens_for_user(db, user_id)
  ```

## Autorizacion — RBAC

Modelo `Permission` / `Role` / `RolePermission` / `UserRole` ya
existente. Cada endpoint sensible declara:

```python
@app.get("/api/foo", dependencies=[Depends(require_permission("foo.read"))])
def list_foo(...): ...
```

`require_any_permission(*codes)` esta disponible para casos donde
varios permisos cubren la misma operacion.

Para super-admins (operaciones cross-tenant), usar:

```python
@app.post("/api/admin/users", dependencies=[Depends(require_permission("users.manage"))])
```

`users.manage` es la heuristica que el lockout suave usa para no
lockear admins (ver mas abajo).

## Lockout suave + audit de login

Tres mecanismos coexisten para frenar abuso de `/api/auth/login`:

1. **Rate-limit por IP** (`LOGIN_RATE_LIMIT_PER_MINUTE`, default 10):
   in-memory deque por IP. Reset cada 60s. Sirve para mitigar burst
   tools, **no** depende del email -> no DOS-lockeable.
2. **Lockout suave por email** (`LOCKOUT_CONSECUTIVE_FAILURES`,
   default 10 / `LOCKOUT_WINDOW_MINUTES` 60 / `LOCKOUT_COOLDOWN_MINUTES`
   15): tras N fallos `bad_password` en la ventana, los siguientes
   intentos de ese email devuelven 429 con `Retry-After`. Solo
   `bad_password` cuenta hacia el lockout (no `rate_limited`, no
   `unknown_user`), asi un atacante no puede DOS-lockear a una victima
   simplemente martillando.
3. **Exencion admin**: si el usuario tiene permiso `users.manage`, el
   lockout suave no aplica. Asi evitamos quedarnos sin admin si una
   campana de spray nos lockea al admin.

Cada intento de login persiste una fila en `auth_attempts` con `reason`
en `{ok, bad_password, user_disabled, unknown_user, rate_limited,
locked}`. Util para forenses, dashboards y para el lockout mismo.

### Recuperar acceso si tu cuenta quedo lockeada

- Esperar `LOCKOUT_COOLDOWN_MINUTES`.
- O un admin (con `users.manage`) puede limpiar los intentos recientes:

```sql
DELETE FROM auth_attempts
WHERE email = 'usuario@delmat.local'
  AND reason = 'bad_password'
  AND created_at >= NOW() - INTERVAL '60 minutes';
```

## Multi-organizacion

`organization_id` se deriva del usuario autenticado
(`request.state.organization_id`). El helper `ensure_organization_access`
en `security.py` rechaza acceso cruzado salvo que el caller tenga el
permiso correspondiente (`organizations.manage` para super-admin).

Endpoints que aceptan `organization_id` como query param lo validan
contra el usuario, **nunca** lo confian del query directamente.

## CORS

`DELMAT_ALLOWED_ORIGINS` (lista separada por comas). Default:
`http://localhost:5173,http://127.0.0.1:5173`. NUNCA usar `*` con
credentials. En produccion la lista debe ser explicita.

## Generar secretos locales

```bash
python scripts/gen-secrets.py                # imprime al stdout
python scripts/gen-secrets.py --append       # agrega claves faltantes a .env
python scripts/gen-secrets.py --force        # sobrescribe valores existentes
```

Salidas:

| Clave | Uso |
|---|---|
| `JWT_SECRET` | Firma de access tokens. Cambiar invalida TODAS las sesiones activas. |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | docker-compose Postgres |
| `ORTHANC_USERNAME` / `ORTHANC_PASSWORD` | docker-compose Orthanc (DICOM) |
| `AI_GATEWAY_TOKEN` | Bearer compartido backend <-> ai_gateway |

`.env` esta en `.gitignore`. Nunca commitearlo.

## Fail-fast en produccion (`DELMAT_ENV=production`)

`require_production_secrets()` verifica al arranque:

- `DATABASE_URL` apunta a Postgres (no sqlite)
- `JWT_SECRET` no es vacio ni esta en `INSECURE_DEFAULT_SECRETS`
- `FILE_STORAGE_PATH` definido
- `ORTHANC_URL`, `ORTHANC_USERNAME`, `ORTHANC_PASSWORD` completos

Si falta alguno, el `lifespan` rechaza arrancar y loguea cual.

## Variables de entorno relevantes

| Variable | Default | Descripcion |
|---|---|---|
| `DELMAT_ENV` | `development` | `development` / `staging` / `production` / `test` |
| `DATABASE_URL` | `sqlite:///./delmat_runtime.db` | URL SQLAlchemy. Postgres en prod. |
| `JWT_SECRET` | (vacio en dev, generado efimero) | Obligatorio en prod, >=32 chars. |
| `JWT_ALGORITHM` | `HS256` | HS256/384/512 o RS256. |
| `JWT_EXPIRE_MINUTES` | `480` | Legacy single-token TTL. |
| `ACCESS_TOKEN_MINUTES` | `15` | Access token corto en flujo refresh. |
| `REFRESH_TOKEN_DAYS` | `7` | TTL de refresh token. |
| `COOKIE_SECURE` | `true` | Set-Cookie Secure. Poner false en dev http. |
| `COOKIE_SAMESITE` | `lax` | `lax` / `strict` / `none`. |
| `DELMAT_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | CSV, sin wildcard en prod. |
| `LOGIN_RATE_LIMIT_PER_MINUTE` | `10` | Burst per-IP. |
| `LOCKOUT_CONSECUTIVE_FAILURES` | `10` | Umbral por email. |
| `LOCKOUT_WINDOW_MINUTES` | `60` | Ventana de observacion. |
| `LOCKOUT_COOLDOWN_MINUTES` | `15` | Pausa tras lockout. |
| `ORTHANC_URL`, `ORTHANC_USERNAME`, `ORTHANC_PASSWORD` | (sin defaults) | PACS. Falla 503 si faltan al sincronizar. |
| `AI_GATEWAY_TOKEN` | (vacio) | Si esta seteado, backend envia Bearer al ai_gateway. |
| `KEYCLOAK_ISSUER` | (vacio) | SSO opcional. |
| `SENTRY_DSN` | (vacio) | Errores. |

## Roadmap pendiente (fuera de F1)

- **2FA TOTP** obligatorio para roles con `users.manage` / `settings.manage`.
- **Encriptacion at-rest** de campos PII sensibles (DNI, telefono, etc.).
- **Audit log con cadena de hash** (tamper-evident).
- **Secrets manager externo** (AWS Secrets Manager / HashiCorp Vault).
- **Politica de complejidad de contrasena** (zxcvbn o similar).
- **WAF/IDS** delante del backend para mitigar exploits genericos.
- **Rotacion automatica** de JWT_SECRET con periodo de gracia para
  tokens en vuelo.

## Reportar vulnerabilidades

Email confidencial: `security@clinica-delmat.local` (placeholder — ajustar
en deploy real). No abrir issues publicos en GitHub para temas sensibles.
