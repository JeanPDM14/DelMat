"""Modulo de seguridad de DelMat: hashing, JWT y autorizacion RBAC.

Provee:
- hash_password / verify_password (bcrypt)
- create_access_token / decode_access_token
- get_current_user, get_optional_user (FastAPI dependencies)
- require_permission(code) - decorator que exige un permiso efectivo
- require_any_permission(*codes)
- ensure_organization_access(user, organization_id)

Las rutas clinicas DEBEN declarar Depends(get_current_user) o las dependencias
require_permission para evitar exposicion de PHI sin autenticacion.
"""

from __future__ import annotations

import hashlib
import secrets as _secrets
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, Optional, Tuple

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db


password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# auto_error=False para permitir endpoints publicos que aceptan auth opcional.
_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


# ----------------------------------------------------------------------------
# Hashing
# ----------------------------------------------------------------------------


def hash_password(password: str) -> str:
    if not password or len(password) < 8:
        raise ValueError("La contrasena debe tener al menos 8 caracteres.")
    return password_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return password_context.verify(password, hashed_password)
    except Exception:
        return False


# ----------------------------------------------------------------------------
# JWT
# ----------------------------------------------------------------------------


def create_access_token(
    subject: str,
    extra_claims: Optional[dict] = None,
    ttl_minutes: Optional[int] = None,
) -> str:
    """Emite un JWT firmado.

    Si `ttl_minutes` es None usa `settings.jwt_expire_minutes` (flujo legacy
    de un solo token largo). Cuando el frontend usa refresh tokens, pasar
    explicitamente `settings.access_token_minutes` (15 por default) para
    obtener un access token corto.
    """
    settings = get_settings()
    ttl = ttl_minutes if ttl_minutes is not None else settings.jwt_expire_minutes
    issued_at = datetime.now(timezone.utc)
    expires_at = issued_at + timedelta(minutes=ttl)
    payload: dict = {
        "sub": str(subject),
        "exp": int(expires_at.timestamp()),
        "iat": int(issued_at.timestamp()),
        "iss": "delmat",
    }
    if extra_claims:
        # Nunca incluir secretos en el token
        for protected in ("password", "hashed_password", "client_secret"):
            extra_claims.pop(protected, None)
        payload.update(extra_claims)
    return jwt.encode(payload, settings.effective_jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.effective_jwt_secret, algorithms=[settings.jwt_algorithm], issuer="delmat")
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Token invalido: {exc}") from exc


# ----------------------------------------------------------------------------
# Dependencies
# ----------------------------------------------------------------------------


def get_current_user(
    request: Request,
    token: Optional[str] = Depends(_oauth2_scheme),
    db: Session = Depends(get_db),
):
    """Devuelve el usuario autenticado o lanza 401."""
    # Import diferido para evitar ciclos
    from . import models

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticacion requerida",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(token)
    user_id_raw = payload.get("sub")
    if not user_id_raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token sin subject")

    try:
        user_id = int(user_id_raw)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Subject de token invalido") from exc

    user = (
        db.query(models.User)
        .filter(models.User.id == user_id, models.User.deleted_at.is_(None), models.User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado o inactivo")

    # Adjuntar al request para uso en middlewares/logging
    request.state.user_id = user.id
    request.state.organization_id = user.organization_id
    return user


def get_optional_user(
    request: Request,
    token: Optional[str] = Depends(_oauth2_scheme),
    db: Session = Depends(get_db),
):
    """Como get_current_user pero retorna None si no hay token (no lanza 401)."""
    if not token:
        return None
    try:
        return get_current_user(request=request, token=token, db=db)
    except HTTPException:
        return None


def get_user_effective_permission_codes(db: Session, user_id: int) -> set[str]:
    """Calcula los codigos de permiso efectivos del usuario via RBAC."""
    from . import models

    rows = (
        db.query(models.Permission.code)
        .join(models.RolePermission, models.RolePermission.permission_id == models.Permission.id)
        .join(models.UserRole, models.UserRole.role_id == models.RolePermission.role_id)
        .filter(
            models.UserRole.user_id == user_id,
            models.UserRole.deleted_at.is_(None),
            models.RolePermission.deleted_at.is_(None),
            models.Permission.deleted_at.is_(None),
        )
        .distinct()
        .all()
    )
    return {row[0] for row in rows}


def require_permission(code: str) -> Callable:
    """Devuelve dependencia FastAPI que exige un permiso especifico."""

    def dependency(
        current_user=Depends(get_current_user),
        db: Session = Depends(get_db),
    ):
        codes = get_user_effective_permission_codes(db, current_user.id)
        if code not in codes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permiso requerido: {code}",
            )
        return current_user

    return dependency


def require_any_permission(*codes: str) -> Callable:
    """Dependencia que exige al menos uno de los permisos dados."""

    needed = set(codes)

    def dependency(
        current_user=Depends(get_current_user),
        db: Session = Depends(get_db),
    ):
        user_codes = get_user_effective_permission_codes(db, current_user.id)
        if not needed.intersection(user_codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requiere al menos uno de: {sorted(needed)}",
            )
        return current_user

    return dependency


def ensure_organization_access(user, organization_id: Optional[int]) -> int:
    """Verifica que el usuario tenga acceso a la organizacion solicitada.

    Si no se especifica organization_id, devuelve la del usuario.
    Si se especifica una distinta, requiere permiso 'organizations.manage'.
    """
    if organization_id is None or organization_id == user.organization_id:
        return user.organization_id
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="No tiene acceso a esta organizacion",
    )


def has_permission(db: Session, user_id: int, code: str) -> bool:
    return code in get_user_effective_permission_codes(db, user_id)


# ----------------------------------------------------------------------------
# Refresh tokens (Phase C)
# ----------------------------------------------------------------------------
#
# El refresh token plano vive solo en la cookie httpOnly del cliente. El
# servidor guarda unicamente su SHA-256 en `refresh_tokens.token_hash`. Al
# rotar (cliente pide /api/auth/refresh) el token viejo se revoca y se
# emite uno nuevo apuntando con `rotated_from_id` al anterior.
#
# Esto permite:
# - Revocar sesiones individuales sin invalidar otras del mismo usuario.
# - Detectar reuso de un refresh ya rotado (token roto / robado): el lookup
#   por hash falla porque `revoked_at` esta seteado.


def _hash_refresh_token(plain: str) -> str:
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()


def _extract_client_meta(request: Optional[Request]) -> tuple[Optional[str], Optional[str]]:
    if request is None:
        return None, None
    user_agent = None
    ip_address = None
    try:
        user_agent = (request.headers.get("user-agent") or "")[:255] or None
    except Exception:
        user_agent = None
    try:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            ip_address = forwarded.split(",")[0].strip()[:64]
        elif request.client is not None:
            ip_address = (request.client.host or "")[:64] or None
    except Exception:
        ip_address = None
    return user_agent, ip_address


def issue_refresh_token(db: Session, user, request: Optional[Request] = None):
    """Crea un refresh token nuevo y devuelve `(plain_token, RefreshToken)`."""
    from . import models

    settings = get_settings()
    plain = _secrets.token_urlsafe(48)
    user_agent, ip_address = _extract_client_meta(request)

    rt = models.RefreshToken(
        user_id=user.id,
        token_hash=_hash_refresh_token(plain),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days),
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.add(rt)
    db.flush()
    db.commit()
    return plain, rt


def rotate_refresh_token(db: Session, plain: str, request: Optional[Request] = None):
    """Verifica el refresh, lo revoca y emite uno nuevo. Devuelve `(user, new_plain, new_rt)`.

    Lanza 401 si el token no existe, esta revocado, expirado, o si el usuario
    asociado fue deshabilitado.
    """
    from . import models

    if not plain:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sin refresh token")

    token_hash = _hash_refresh_token(plain)
    rt = (
        db.query(models.RefreshToken)
        .filter(models.RefreshToken.token_hash == token_hash)
        .first()
    )
    now = datetime.now(timezone.utc)

    def _reject(detail: str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)

    if rt is None:
        _reject("Refresh token invalido")
    if rt.revoked_at is not None:
        _reject("Refresh token ya revocado")
    if rt.expires_at <= now:
        _reject("Refresh token expirado")

    user = (
        db.query(models.User)
        .filter(
            models.User.id == rt.user_id,
            models.User.deleted_at.is_(None),
            models.User.is_active.is_(True),
        )
        .first()
    )
    if user is None:
        rt.revoked_at = now
        db.commit()
        _reject("Usuario inactivo")

    # Revoca el viejo y emite el nuevo apuntando con rotated_from_id.
    rt.revoked_at = now
    db.flush()
    new_plain = _secrets.token_urlsafe(48)
    settings = get_settings()
    user_agent, ip_address = _extract_client_meta(request)
    new_rt = models.RefreshToken(
        user_id=user.id,
        token_hash=_hash_refresh_token(new_plain),
        expires_at=now + timedelta(days=settings.refresh_token_days),
        rotated_from_id=rt.id,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.add(new_rt)
    db.flush()
    db.commit()
    return user, new_plain, new_rt


def revoke_refresh_token(db: Session, plain: str) -> bool:
    """Marca el refresh como revocado. Devuelve True si encontro y revoco."""
    from . import models

    if not plain:
        return False
    rt = (
        db.query(models.RefreshToken)
        .filter(
            models.RefreshToken.token_hash == _hash_refresh_token(plain),
            models.RefreshToken.revoked_at.is_(None),
        )
        .first()
    )
    if rt is None:
        return False
    rt.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return True


def revoke_all_refresh_tokens_for_user(db: Session, user_id: int) -> int:
    """Revoca todos los refresh tokens activos del usuario. Devuelve cuantos."""
    from . import models

    now = datetime.now(timezone.utc)
    affected = (
        db.query(models.RefreshToken)
        .filter(models.RefreshToken.user_id == user_id, models.RefreshToken.revoked_at.is_(None))
        .update({models.RefreshToken.revoked_at: now}, synchronize_session=False)
    )
    db.commit()
    return int(affected or 0)


# Backwards-compat: algunos modulos siguen importando estas constantes
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60 * 8
