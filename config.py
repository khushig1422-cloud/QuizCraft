"""QuizCraft configuration.

This file decides HOW the website behaves in each environment
(development, testing, production). Secrets are read from the
`.env` file and are never written directly in this file.
"""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

# Project root folder (the folder that contains config.py)
BASE_DIR = Path(__file__).resolve().parent

# Read values from .env into environment variables.
# override=False means real system variables win over .env values.
load_dotenv(BASE_DIR / ".env", override=False)


def _default_database_uri() -> str:
    """Build an absolute SQLite path so the database never depends on cwd."""
    db_path = (BASE_DIR / "instance" / "quizcraft.db").as_posix()
    return f"sqlite:///{db_path}"


def _normalise_database_url(url: str) -> str:
    """Normalise hosted Postgres URLs to the installed psycopg 3 driver.

    Only the scheme is changed. Credentials, hostname, port, database name and
    query parameters are preserved exactly. The URL is never printed or logged.
    """
    replacements = (
        ("postgres://", "postgresql+psycopg://"),
        ("postgresql://", "postgresql+psycopg://"),
        ("postgresql+psycopg2://", "postgresql+psycopg://"),
    )
    for old_prefix, new_prefix in replacements:
        if url.startswith(old_prefix):
            return new_prefix + url[len(old_prefix) :]
    return url


def _database_uri() -> str:
    """Use DATABASE_URL when provided; otherwise use local SQLite.

    PostgreSQL URLs from Neon/Render are normalised to psycopg 3. SQLite remains
    the default so local development and the existing test suite keep working.
    """
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return _default_database_uri()
    return _normalise_database_url(url)


def _normalise_app_env(value: str | None) -> str:
    """Return a trimmed, lowercase environment name."""
    return (value or "").strip().lower()


def _running_on_render() -> bool:
    """Detect Render's automatic environment without exposing values."""
    render_flag = os.environ.get("RENDER", "").strip().lower()
    return render_flag in {"1", "true", "yes", "on"} or bool(
        os.environ.get("RENDER_SERVICE_ID", "").strip()
    )


class Config:
    """Settings shared by every environment."""

    # --- Security -------------------------------------------------
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-key-change-me")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    APP_ENV = _normalise_app_env(os.environ.get("APP_ENV")) or "development"
    IS_PRODUCTION = False

    # --- CSRF -----------------------------------------------------
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None  # token valid for the whole session

    # --- Database -------------------------------------------------
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # --- Uploads --------------------------------------------------
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB maximum request size
    UPLOAD_FOLDER = BASE_DIR / "uploads"

    # --- SkillForge AI question generation -----------------------
    # Left blank by default. SkillForge then uses its labelled sample bank.
    # No provider key is ever hardcoded in the source.
    SKILLFORGE_AI_PROVIDER = os.environ.get("SKILLFORGE_AI_PROVIDER", "").strip()
    SKILLFORGE_AI_API_KEY = os.environ.get("SKILLFORGE_AI_API_KEY", "").strip()
    SKILLFORGE_AI_MODEL = os.environ.get("SKILLFORGE_AI_MODEL", "").strip()
    SKILLFORGE_AI_BASE_URL = os.environ.get(
        "SKILLFORGE_AI_BASE_URL", "https://api.openai.com/v1"
    ).strip()
    SKILLFORGE_DAILY_REFRESH_ENABLED = os.environ.get(
        "SKILLFORGE_DAILY_REFRESH_ENABLED", "0"
    ).strip().lower() in {"1", "true", "yes", "on"}

    # --- Password reset & email ----------------------------------
    PASSWORD_RESET_TOKEN_TTL_MINUTES = int(
        os.environ.get("PASSWORD_RESET_TOKEN_TTL_MINUTES", "60")
    )
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "").strip()
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "1").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "0").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    MAIL_DEFAULT_SENDER = os.environ.get(
        "MAIL_DEFAULT_SENDER", "no-reply@quizcraft.local"
    ).strip()

    # HTTPS email API for hosts such as Render that block outbound SMTP.
    # Resend is supported through its HTTPS API. No key is hardcoded.
    EMAIL_API_PROVIDER = os.environ.get("EMAIL_API_PROVIDER", "").strip().lower()
    EMAIL_API_KEY = os.environ.get("EMAIL_API_KEY", "").strip()
    EMAIL_API_URL = os.environ.get(
        "EMAIL_API_URL", "https://api.resend.com/emails"
    ).strip()
    EMAIL_API_TIMEOUT_SECONDS = int(
        os.environ.get("EMAIL_API_TIMEOUT_SECONDS", "30")
    )

    # --- Misc -----------------------------------------------------
    SITE_NAME = "QuizCraft"
    ITEMS_PER_PAGE = 12


class DevelopmentConfig(Config):
    """Local development on your computer."""

    DEBUG = True
    SQLALCHEMY_ECHO = False


class TestingConfig(Config):
    """Used by pytest. Fast, in-memory database, CSRF switched off."""

    TESTING = True
    DEBUG = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


class ProductionConfig(Config):
    """Live server settings."""

    DEBUG = False
    IS_PRODUCTION = True
    SESSION_COOKIE_SECURE = True  # cookies only over HTTPS
    REMEMBER_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None):
    """Return the config class for the environment name.

    APP_ENV is trimmed and lowercased. Unknown values fail closed. On Render,
    a missing APP_ENV also fails closed; local development keeps its default.
    """
    raw_value = name if name is not None else os.environ.get("APP_ENV")
    env = _normalise_app_env(raw_value)

    if env not in config_by_name:
        if env or _running_on_render():
            allowed = ", ".join(config_by_name)
            raise RuntimeError(
                f"APP_ENV must be one of: {allowed}. Set APP_ENV=production "
                "on Render."
            )
        env = "development"

    return config_by_name[env]
