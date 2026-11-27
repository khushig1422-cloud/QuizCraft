"""Regression tests for production configuration fail-closed rules."""

import secrets

import pytest

import config as config_module
from app import create_app


_POSTGRES_DRIVER_PREFIX = "postgresql+psycopg://"
_SUPPORTED_POSTGRES_SCHEMES = (
    "postgres://",
    "postgresql://",
    "postgresql+psycopg2://",
)


def _production_like(**overrides):
    settings = {
        "IS_PRODUCTION": True,
        "DEBUG": False,
        "SECRET_KEY": secrets.token_hex(16),
        "SQLALCHEMY_DATABASE_URI": config_module._default_database_uri(),
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
    }
    settings.update(overrides)
    return type("ProductionLike", (), settings)


def test_get_config_normalises_app_env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "  PrOdUcTiOn ")
    assert config_module.get_config() is config_module.ProductionConfig


def test_get_config_rejects_invalid_app_env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    with pytest.raises(RuntimeError, match="APP_ENV"):
        config_module.get_config()


def test_get_config_missing_app_env_fails_closed_on_render(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(RuntimeError, match="APP_ENV"):
        config_module.get_config()


def test_get_config_missing_app_env_defaults_locally(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    assert config_module.get_config() is config_module.DevelopmentConfig


@pytest.mark.parametrize("scheme", _SUPPORTED_POSTGRES_SCHEMES)
def test_supported_postgres_schemes_normalise(scheme, monkeypatch):
    assert config_module._normalise_database_url(scheme) == _POSTGRES_DRIVER_PREFIX

    monkeypatch.setenv("DATABASE_URL", scheme)
    assert config_module._database_uri() == _POSTGRES_DRIVER_PREFIX


def test_missing_database_url_is_rejected_in_production(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        create_app(
            _production_like(
                SQLALCHEMY_DATABASE_URI=config_module._database_uri()
            )
        )


def test_blank_database_url_is_rejected_in_production(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "   ")
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        create_app(
            _production_like(
                SQLALCHEMY_DATABASE_URI=config_module._database_uri()
            )
        )


def test_valid_postgres_uri_is_accepted_in_production(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", _POSTGRES_DRIVER_PREFIX + "placeholder")
    # Engine creation is lazy: no query is issued and no network socket opens.
    application = create_app(
        _production_like(
            SQLALCHEMY_DATABASE_URI=config_module._database_uri()
        )
    )
    assert application.config["SQLALCHEMY_DATABASE_URI"] == (
        _POSTGRES_DRIVER_PREFIX + "placeholder"
    )


def test_production_refuses_local_sqlite_uri():
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        create_app(_production_like())


def test_production_refuses_missing_secret():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(_production_like(SECRET_KEY=" " * 8))


def test_production_refuses_non_postgres_uri():
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        create_app(_production_like(SQLALCHEMY_DATABASE_URI="not-a-database"))


def test_production_error_does_not_include_secret_value():
    secret = secrets.token_hex(16)
    with pytest.raises(RuntimeError) as exc_info:
        create_app(_production_like(SECRET_KEY=secret))
    assert secret not in str(exc_info.value)
