"""Tests para los endpoints /api/auth/refresh y /api/auth/logout (Phase D)."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_auth_refresh_logout.db")
os.environ.setdefault("JWT_SECRET", "x" * 48)
os.environ.setdefault("DELMAT_ENV", "test")
os.environ.setdefault("COOKIE_SECURE", "false")


@pytest.fixture(scope="module")
def client():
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

    return TestClient(app)


def _login(client):
    response = client.post("/api/auth/login", json={"email": "doctor@delmat.local", "password": "Demo2026!"})
    assert response.status_code == 200, response.text
    return response


def test_login_now_sets_refresh_cookie(client):
    response = _login(client)
    assert "delmat_refresh" in response.cookies, "El login debe setear cookie delmat_refresh httpOnly."
    assert response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"


def test_refresh_rotates_token_and_returns_new_access(client):
    login = _login(client)
    cookie = login.cookies.get("delmat_refresh")
    assert cookie is not None

    refresh = client.post("/api/auth/refresh", cookies={"delmat_refresh": cookie})
    assert refresh.status_code == 200, refresh.text
    body = refresh.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"] and body["access_token"] != login.json()["access_token"]
    assert body["expires_in"] > 0
    assert body["expires_in"] <= 15 * 60 + 1, "El refresh debe emitir access tokens cortos (<=15min)."

    new_cookie = refresh.cookies.get("delmat_refresh")
    assert new_cookie and new_cookie != cookie, "El refresh debe rotar la cookie."

    # Reusar el cookie viejo despues de rotacion debe fallar.
    again = client.post("/api/auth/refresh", cookies={"delmat_refresh": cookie})
    assert again.status_code == 401


def test_refresh_without_cookie_returns_401(client):
    response = client.post("/api/auth/refresh")
    assert response.status_code == 401


def test_refresh_with_unknown_cookie_returns_401(client):
    response = client.post("/api/auth/refresh", cookies={"delmat_refresh": "not-a-token"})
    assert response.status_code == 401


def test_logout_invalidates_refresh(client):
    login = _login(client)
    cookie = login.cookies.get("delmat_refresh")

    logout = client.post("/api/auth/logout", cookies={"delmat_refresh": cookie})
    assert logout.status_code == 200
    assert logout.json()["status"] == "ok"

    # Tras logout, ese refresh ya no rota.
    again = client.post("/api/auth/refresh", cookies={"delmat_refresh": cookie})
    assert again.status_code == 401


def test_logout_without_session_is_safe(client):
    # No tener cookie no debe explotar.
    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_existing_login_access_token_still_works(client):
    """El access token devuelto en login debe seguir aceptado por endpoints
    protegidos. La emision del refresh es aditiva, no rompe el flujo viejo."""
    login = _login(client)
    token = login.json()["access_token"]
    me = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
    # 200 si el doctor tiene permiso users.* (puede ser 403 segun rol; aceptamos
    # cualquier respuesta autenticada que no sea 401).
    assert me.status_code != 401, me.text
