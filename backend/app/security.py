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

from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, Optional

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


def create_access_token(subject: str, extra_claims: Optional[dict] = None) -> str:
    settings = get_settings()
    issued_at = datetime.now(timezone.utc)
    expires_at = issued_at + timedelta(minutes=settings.jwt_expire_minutes)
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


# Backwards-compat: algunos modulos siguen importando estas constantes
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60 * 8
