r"""Read-only deployment readiness checks for QuizCraft.

This script does not create tables, migrate data, submit forms, or modify files.
It checks local application startup, database connectivity, migration heads,
expected data counts, role separation, password-reset provider configuration and
optionally a live public URL.

Examples:
    python scripts/deployment_check.py
    python scripts/deployment_check.py --url https://your-site.onrender.com
"""

from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path

from sqlalchemy import func, inspect, select, table as sqla_table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

EXPECTED_TABLES = [
    "users",
    "classrooms",
    "quizzes",
    "questions",
    "skillforge_questions",
    "quiz_attempts",
    "skillforge_attempts",
    "password_reset_tokens",
]

PROTECTED_PATHS = [
    ("/student/dashboard", "student"),
    ("/teacher/dashboard", "teacher"),
    ("/admin/dashboard", "admin"),
]


def print_heads() -> bool:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    migrations_dir = PROJECT_ROOT / "migrations"
    config_path = migrations_dir / "alembic.ini"
    if not config_path.is_file():
        print("FAIL  Alembic config missing:", config_path)
        return False

    try:
        config = Config(str(config_path))
        # Flask-Migrate supplies script_location at runtime; this standalone
        # check must set it explicitly before reading the revision files.
        config.set_main_option("script_location", str(migrations_dir))
        heads = ScriptDirectory.from_config(config).get_heads()
    except Exception as exc:
        print(f"FAIL  Alembic revision check: {type(exc).__name__}")
        return False

    print(f"OK    Alembic heads: {', '.join(heads) if heads else 'none'}")
    return len(heads) == 1


def check_database(app, failures: list[str]) -> None:
    from app.extensions import db

    try:
        inspector = inspect(db.engine)
        existing = set(inspector.get_table_names())
        print(f"OK    Database engine: {db.engine.dialect.name}")
        print(f"      Tables present: {len(existing)}")

        with db.engine.connect() as connection:
            for name in EXPECTED_TABLES:
                if name not in existing:
                    print(f"WARN  Missing table: {name}")
                    continue
                count = int(
                    connection.execute(
                        select(func.count()).select_from(sqla_table(name))
                    ).scalar_one()
                )
                print(f"      {name}: {count}")
    except Exception as exc:
        failures.append("database connectivity")
        print(f"FAIL  Database connectivity: {type(exc).__name__}")


def check_app_routes(app, failures: list[str]) -> None:
    client = app.test_client()

    for path in ("/", "/healthz", "/forgot-password", "/login/student"):
        try:
            response = client.get(path)
        except Exception as exc:
            failures.append(f"route {path}")
            print(f"FAIL  Route {path}: {type(exc).__name__}")
            continue

        ok = response.status_code == 200
        print(f"{'OK   ' if ok else 'FAIL '} Route {path}: HTTP {response.status_code}")
        if not ok:
            failures.append(f"route {path}")

        if path == "/healthz" and ok:
            body = response.get_json(silent=True) or {}
            if body.get("status") != "ok":
                failures.append("health endpoint payload")
                print("FAIL  /healthz payload did not report status=ok")

    for path, role in PROTECTED_PATHS:
        try:
            response = client.get(path)
        except Exception as exc:
            failures.append(f"role separation {role}")
            print(f"FAIL  Role separation {role}: {type(exc).__name__}")
            continue
        ok = response.status_code in (302, 401, 403)
        print(
            f"{'OK   ' if ok else 'FAIL '} Role separation {role}: "
            f"HTTP {response.status_code}"
        )
        if not ok:
            failures.append(f"role separation {role}")


def check_password_reset_config(app) -> None:
    api_configured = bool(
        app.config.get("EMAIL_API_PROVIDER") and app.config.get("EMAIL_API_KEY")
    )
    smtp_configured = bool(app.config.get("MAIL_SERVER"))
    print(f"      HTTPS email API configured: {api_configured}")
    print(f"      SMTP configured: {smtp_configured}")
    if not api_configured and not smtp_configured:
        print(
            "WARN  Password-reset delivery is disabled; reset links are not "
            "logged. Configure an HTTPS email API on Render."
        )


def check_live_url(base_url: str, failures: list[str]) -> None:
    base = base_url.rstrip("/")
    print(f"\nLive URL checks: {base}")

    for path in ("/", "/healthz", "/login/student", "/forgot-password"):
        request = urllib.request.Request(
            base + path,
            headers={"User-Agent": "QuizCraft-DeploymentCheck/1.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status = response.status
                body = response.read(300).decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            status = exc.code
            body = ""
        except Exception as exc:
            failures.append(f"live {path}")
            print(f"FAIL  Live {path}: {type(exc).__name__}")
            continue

        ok = status == 200
        print(f"{'OK   ' if ok else 'FAIL '} Live {path}: HTTP {status}")
        if not ok:
            failures.append(f"live {path}")
        if path == "/healthz" and ok and "ok" not in body:
            failures.append("live health payload")
            print("FAIL  Live /healthz payload did not report status=ok")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Optional public HTTPS URL to check.")
    args = parser.parse_args()

    failures: list[str] = []

    print("== QuizCraft deployment readiness ==")
    if not print_heads():
        failures.append("alembic heads")

    from app import create_app

    app = create_app()
    print(f"OK    Application startup (APP_ENV={app.config.get('APP_ENV', 'development')})")
    print(
        "      Database dialect: "
        f"{app.config.get('SQLALCHEMY_DATABASE_URI', '').split(':', 1)[0] or 'unknown'}"
    )

    with app.app_context():
        check_database(app, failures)
    check_app_routes(app, failures)
    check_password_reset_config(app)

    if args.url:
        check_live_url(args.url, failures)

    print()
    if failures:
        print("Deployment checks failed:")
        for failure in failures:
            print("  -", failure)
        return 1

    print("Deployment checks passed (read-only).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
