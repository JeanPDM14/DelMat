"""Tests para los modelos de seguridad agregados en Phase B."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_models_security.db")
os.environ.setdefault("JWT_SECRET", "x" * 48)
os.environ.setdefault("DELMAT_ENV", "test")


@pytest.fixture(scope="module")
def db_session():
    from app.config import reset_settings_cache

    reset_settings_cache()
    from app.database import Base, SessionLocal, engine
    from app.seed import ensure_demo_data

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    ensure_demo_data(session)
    yield session
    session.close()


def test_can_insert_refresh_token(db_session):
    from app.models import RefreshToken, User

    user = db_session.query(User).filter(User.email == "doctor@delmat.local").first()
    assert user is not None

    rt = RefreshToken(
        user_id=user.id,
        token_hash="a" * 64,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        user_agent="pytest",
        ip_address="127.0.0.1",
    )
    db_session.add(rt)
    db_session.flush()
    assert rt.id is not None
    assert rt.issued_at is not None
    assert rt.revoked_at is None

    db_session.rollback()


def test_refresh_token_hash_is_unique(db_session):
    from app.models import RefreshToken, User

    user = db_session.query(User).filter(User.email == "doctor@delmat.local").first()
    shared_hash = "b" * 64
    rt1 = RefreshToken(
        user_id=user.id,
        token_hash=shared_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db_session.add(rt1)
    db_session.flush()

    rt2 = RefreshToken(
        user_id=user.id,
        token_hash=shared_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db_session.add(rt2)
    with pytest.raises(Exception):
        db_session.flush()

    db_session.rollback()


def test_can_insert_auth_attempt(db_session):
    from app.models import AuthAttempt

    attempt = AuthAttempt(
        email="doctor@delmat.local",
        ip_address="127.0.0.1",
        success=True,
        reason="ok",
        user_agent="pytest",
    )
    db_session.add(attempt)
    db_session.flush()
    assert attempt.id is not None
    assert attempt.created_at is not None

    db_session.rollback()


def test_auth_attempt_reasons_we_use(db_session):
    """Documenta los valores validos de `reason` que el codigo de login emite."""
    from app.models import AuthAttempt

    expected_reasons = {"ok", "bad_password", "user_disabled", "unknown_user", "rate_limited", "locked"}
    for reason in expected_reasons:
        attempt = AuthAttempt(email="probe@delmat.local", success=(reason == "ok"), reason=reason)
        db_session.add(attempt)
    db_session.flush()
    assert db_session.query(AuthAttempt).filter(AuthAttempt.email == "probe@delmat.local").count() == len(expected_reasons)

    db_session.rollback()
