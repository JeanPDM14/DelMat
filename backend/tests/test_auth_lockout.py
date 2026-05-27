"""Tests del lockout suave por bad_password (Phase E)."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_auth_lockout.db")
os.environ.setdefault("JWT_SECRET", "x" * 48)
os.environ.setdefault("DELMAT_ENV", "test")
os.environ.setdefault("COOKIE_SECURE", "false")
# Subimos el rate-limit por IP para no tropezarnos con el otro mecanismo
# durante este test: lo importante aqui es el lockout por email.
os.environ.setdefault("LOGIN_RATE_LIMIT_PER_MINUTE", "1000")
os.environ.setdefault("LOCKOUT_CONSECUTIVE_FAILURES", "3")
os.environ.setdefault("LOCKOUT_WINDOW_MINUTES", "60")
os.environ.setdefault("LOCKOUT_COOLDOWN_MINUTES", "15")


@pytest.fixture(scope="module")
def client_and_session():
    from fastapi.testclient import TestClient

    from app.config import reset_settings_cache

    reset_settings_cache()
    from app.database import Base, SessionLocal, engine
    from app.seed import ensure_demo_data

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_demo_data(db)
    finally:
        db.close()

    from app.main import app

    return TestClient(app), SessionLocal


def _clear_attempts(SessionLocal, email: str):
    from app.models import AuthAttempt

    db = SessionLocal()
    try:
        db.query(AuthAttempt).filter(AuthAttempt.email == email).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_audit_row_on_bad_password(client_and_session):
    client, SessionLocal = client_and_session
    _clear_attempts(SessionLocal, "doctor@delmat.local")
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "wrong"})
    assert response.status_code == 401

    from app.models import AuthAttempt

    db = SessionLocal()
    try:
        rows = db.query(AuthAttempt).filter(AuthAttempt.email == "doctor@delmat.local").all()
        assert len(rows) == 1
        assert rows[0].reason == "bad_password"
        assert rows[0].success is False
    finally:
        db.close()


def test_audit_row_on_unknown_user(client_and_session):
    client, SessionLocal = client_and_session
    _clear_attempts(SessionLocal, "ghost@delmat.local")
    response = client.post("/api/auth/login", json={"email": "ghost@delmat.local", "password": "any"})
    assert response.status_code == 401

    from app.models import AuthAttempt

    db = SessionLocal()
    try:
        rows = db.query(AuthAttempt).filter(AuthAttempt.email == "ghost@delmat.local").all()
        assert len(rows) == 1
        assert rows[0].reason == "unknown_user"
    finally:
        db.close()


def test_audit_row_on_success(client_and_session):
    client, SessionLocal = client_and_session
    _clear_attempts(SessionLocal, "doctor@delmat.local")
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    assert response.status_code == 200

    from app.models import AuthAttempt

    db = SessionLocal()
    try:
        rows = db.query(AuthAttempt).filter(AuthAttempt.email == "doctor@delmat.local").all()
        assert any(r.reason == "ok" and r.success is True for r in rows)
    finally:
        db.close()


def test_lockout_triggers_after_threshold_for_non_admin(client_and_session):
    """El doctor demo tiene rol Medico (no users.manage), asi que es lockeable."""
    client, SessionLocal = client_and_session

    # Creamos un usuario no-admin dedicado para no afectar al doctor demo.
    from app.database import SessionLocal as RawSession
    from app.models import User
    from app.security import hash_password

    target_email = "lockout-target@delmat.local"
    db = RawSession()
    try:
        existing = db.query(User).filter(User.email == target_email).first()
        if existing is None:
            db.add(User(
                organization_id=1, branch_id=1,
                email=target_email,
                hashed_password=hash_password("Strong-Initial-2026!"),
                full_name="Lockout Target",
                role_title="Recepcion",
                is_active=True,
            ))
            db.commit()
    finally:
        db.close()

    _clear_attempts(SessionLocal, target_email)

    # 3 fallos (umbral del test). El 4to debe estar locked.
    for _ in range(3):
        response = client.post("/api/auth/login", json={"email": target_email, "password": "wrong"})
        assert response.status_code == 401

    locked = client.post("/api/auth/login", json={"email": target_email, "password": "Strong-Initial-2026!"})
    assert locked.status_code == 429
    assert "Retry-After" in locked.headers
    # El intento contado con reason='locked' debe existir.
    from app.models import AuthAttempt
    db = SessionLocal()
    try:
        assert db.query(AuthAttempt).filter(AuthAttempt.email == target_email, AuthAttempt.reason == "locked").count() >= 1
    finally:
        db.close()


def test_admin_user_is_not_lockable(client_and_session):
    """Si un usuario tiene `users.manage`, el lockout suave no aplica."""
    client, SessionLocal = client_and_session

    # Crear usuario admin (con role que tenga users.manage).
    from app.database import SessionLocal as RawSession
    from app.models import Permission, Role, RolePermission, User, UserRole
    from app.security import hash_password

    admin_email = "lockout-admin@delmat.local"
    db = RawSession()
    try:
        user = db.query(User).filter(User.email == admin_email).first()
        if user is None:
            user = User(
                organization_id=1, branch_id=1,
                email=admin_email,
                hashed_password=hash_password("AdminPass2026!"),
                full_name="Admin Lockout Test",
                role_title="Admin",
                is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        # Asegurar que el usuario tiene el permiso users.manage via un rol.
        users_manage = db.query(Permission).filter(Permission.code == "users.manage").first()
        if users_manage:
            role_name = "test_admin_lockout"
            role = db.query(Role).filter(Role.name == role_name).first()
            if role is None:
                role = Role(name=role_name, description="rol test admin", scope="organization", is_system=False, organization_id=1)
                db.add(role)
                db.commit()
                db.refresh(role)
            if not db.query(RolePermission).filter(RolePermission.role_id == role.id, RolePermission.permission_id == users_manage.id).first():
                db.add(RolePermission(role_id=role.id, permission_id=users_manage.id))
                db.commit()
            if not db.query(UserRole).filter(UserRole.user_id == user.id, UserRole.role_id == role.id).first():
                db.add(UserRole(user_id=user.id, role_id=role.id, branch_id=1))
                db.commit()
    finally:
        db.close()

    _clear_attempts(SessionLocal, admin_email)

    # 5 fallos consecutivos - bajo el umbral haria lockout. Como es admin, NO.
    for _ in range(5):
        response = client.post("/api/auth/login", json={"email": admin_email, "password": "wrong"})
        assert response.status_code == 401  # bad_password, no 429

    # Y el login correcto sigue funcionando.
    ok = client.post("/api/auth/login", json={"email": admin_email, "password": "AdminPass2026!"})
    assert ok.status_code == 200
