"""Tests para refresh tokens (Phase C)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_security_refresh.db")
os.environ.setdefault("JWT_SECRET", "x" * 48)
os.environ.setdefault("DELMAT_ENV", "test")


class _FakeRequest:
    """Fake Request con la API minima que usa _extract_client_meta."""

    class _Client:
        host = "127.0.0.1"

    client = _Client()
    headers = {"user-agent": "pytest-suite", "x-forwarded-for": "203.0.113.5, 10.0.0.1"}


@pytest.fixture(scope="module")
def db():
    from app.config import reset_settings_cache

    reset_settings_cache()
    from app.database import Base, SessionLocal, engine
    from app.seed import ensure_demo_data

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    ensure_demo_data(session)
    yield session
    session.close()


def _doctor(db):
    from app.models import User

    return db.query(User).filter(User.email == "doctor@delmat.local").first()


def test_issue_returns_plain_and_persists_only_hash(db):
    from app.models import RefreshToken
    from app.security import _hash_refresh_token, issue_refresh_token

    user = _doctor(db)
    plain, rt = issue_refresh_token(db, user, _FakeRequest())
    assert plain and len(plain) > 32
    assert rt.token_hash == _hash_refresh_token(plain)
    # El plano nunca se almacena en columnas.
    persisted = db.query(RefreshToken).filter(RefreshToken.id == rt.id).first()
    assert persisted.token_hash != plain
    # IP toma la primera de X-Forwarded-For.
    assert persisted.ip_address == "203.0.113.5"
    assert persisted.user_agent == "pytest-suite"


def test_rotate_revokes_old_and_emits_new(db):
    from app.security import issue_refresh_token, rotate_refresh_token

    user = _doctor(db)
    plain1, rt1 = issue_refresh_token(db, user, _FakeRequest())

    rotated_user, plain2, rt2 = rotate_refresh_token(db, plain1, _FakeRequest())
    assert rotated_user.id == user.id
    assert plain2 != plain1
    assert rt2.rotated_from_id == rt1.id

    db.refresh(rt1)
    assert rt1.revoked_at is not None


def test_rotate_rejects_reused_revoked_token(db):
    from fastapi import HTTPException

    from app.security import issue_refresh_token, rotate_refresh_token

    user = _doctor(db)
    plain, _ = issue_refresh_token(db, user, _FakeRequest())
    rotate_refresh_token(db, plain, _FakeRequest())  # consume it

    with pytest.raises(HTTPException) as excinfo:
        rotate_refresh_token(db, plain, _FakeRequest())
    assert excinfo.value.status_code == 401


def test_rotate_rejects_unknown_token(db):
    from fastapi import HTTPException

    from app.security import rotate_refresh_token

    with pytest.raises(HTTPException) as excinfo:
        rotate_refresh_token(db, "definitely-not-a-real-token", _FakeRequest())
    assert excinfo.value.status_code == 401


def test_rotate_rejects_expired_token(db):
    from fastapi import HTTPException

    from app.models import RefreshToken
    from app.security import _hash_refresh_token, rotate_refresh_token

    user = _doctor(db)
    plain = "expired-token-plain"
    expired = RefreshToken(
        user_id=user.id,
        token_hash=_hash_refresh_token(plain),
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    db.add(expired)
    db.commit()

    with pytest.raises(HTTPException) as excinfo:
        rotate_refresh_token(db, plain, _FakeRequest())
    assert excinfo.value.status_code == 401


def test_revoke_marks_token(db):
    from app.security import issue_refresh_token, revoke_refresh_token

    user = _doctor(db)
    plain, rt = issue_refresh_token(db, user, _FakeRequest())
    assert revoke_refresh_token(db, plain) is True
    db.refresh(rt)
    assert rt.revoked_at is not None
    # Idempotente: segunda vez devuelve False.
    assert revoke_refresh_token(db, plain) is False


def test_revoke_unknown_returns_false(db):
    from app.security import revoke_refresh_token

    assert revoke_refresh_token(db, "nope") is False
    assert revoke_refresh_token(db, "") is False


def test_revoke_all_marks_only_active(db):
    from app.security import (
        issue_refresh_token,
        revoke_all_refresh_tokens_for_user,
        revoke_refresh_token,
    )

    user = _doctor(db)
    plain_a, rt_a = issue_refresh_token(db, user, _FakeRequest())
    plain_b, rt_b = issue_refresh_token(db, user, _FakeRequest())
    revoke_refresh_token(db, plain_a)

    affected = revoke_all_refresh_tokens_for_user(db, user.id)
    # rt_a ya estaba revocado, asi que solo rt_b deberia haber sido revocado por esta llamada.
    assert affected >= 1
    db.refresh(rt_b)
    assert rt_b.revoked_at is not None


def test_create_access_token_supports_short_ttl():
    """El nuevo parametro ttl_minutes permite generar access tokens cortos
    sin tocar el legacy `jwt_expire_minutes`.
    """
    from jose import jwt

    from app.config import get_settings
    from app.security import create_access_token

    settings = get_settings()
    token_short = create_access_token("42", ttl_minutes=15)
    token_default = create_access_token("42")
    payload_short = jwt.decode(token_short, settings.effective_jwt_secret, algorithms=[settings.jwt_algorithm], issuer="delmat")
    payload_default = jwt.decode(token_default, settings.effective_jwt_secret, algorithms=[settings.jwt_algorithm], issuer="delmat")
    short_ttl = payload_short["exp"] - payload_short["iat"]
    default_ttl = payload_default["exp"] - payload_default["iat"]
    assert short_ttl == 15 * 60
    assert default_ttl == settings.jwt_expire_minutes * 60
