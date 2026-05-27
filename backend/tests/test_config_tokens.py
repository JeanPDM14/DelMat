"""Tests para los nuevos campos de config (TTLs de tokens y lockout)."""

from __future__ import annotations

import pytest

from app.config import Settings, reset_settings_cache


@pytest.fixture(autouse=True)
def _reset_cache():
    reset_settings_cache()
    yield
    reset_settings_cache()


def test_default_token_ttls_have_sensible_values():
    settings = Settings()
    assert settings.access_token_minutes == 15
    assert settings.refresh_token_days == 7


def test_default_cookie_flags():
    settings = Settings()
    assert settings.cookie_secure is True
    assert settings.cookie_samesite == "lax"


def test_lockout_defaults_match_spec():
    settings = Settings()
    assert settings.lockout_consecutive_failures == 10
    assert settings.lockout_window_minutes == 60
    assert settings.lockout_cooldown_minutes == 15


def test_cookie_samesite_normalized_to_lowercase():
    settings = Settings(COOKIE_SAMESITE="STRICT")
    assert settings.cookie_samesite == "strict"


def test_cookie_samesite_rejects_unknown_value():
    with pytest.raises(ValueError, match="cookie_samesite"):
        Settings(COOKIE_SAMESITE="ninguno")


def test_access_token_minutes_rejects_zero():
    with pytest.raises(ValueError, match="access_token_minutes"):
        Settings(ACCESS_TOKEN_MINUTES=0)


def test_refresh_token_days_rejects_negative():
    with pytest.raises(ValueError, match="refresh_token_days"):
        Settings(REFRESH_TOKEN_DAYS=-1)


def test_jwt_expire_minutes_kept_for_backwards_compatibility():
    """Hasta que el flujo de refresh este wired end-to-end, el login legacy
    sigue usando jwt_expire_minutes. Verificamos que el default no cambio."""
    settings = Settings()
    assert settings.jwt_expire_minutes == 60 * 8


def test_env_override_via_environment(monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN_MINUTES", "30")
    monkeypatch.setenv("REFRESH_TOKEN_DAYS", "14")
    monkeypatch.setenv("LOCKOUT_CONSECUTIVE_FAILURES", "5")
    settings = Settings()
    assert settings.access_token_minutes == 30
    assert settings.refresh_token_days == 14
    assert settings.lockout_consecutive_failures == 5
