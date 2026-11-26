r"""Safely copy QuizCraft SQLite data into an empty PostgreSQL database.

DRY RUN IS THE DEFAULT. Nothing is backed up, changed, or written unless
``--apply`` is supplied.

Required environment variable:
    TARGET_DATABASE_URL   PostgreSQL URL supplied privately by Neon.
                          It is never printed or written to a file by this script.

Examples (PowerShell):
    $env:TARGET_DATABASE_URL = "postgresql://...@.../...?sslmode=require"
    python scripts/migrate_sqlite_to_postgres.py
    python scripts/migrate_sqlite_to_postgres.py --apply

Safety rules:
    * The local SQLite database is never modified.
    * --apply creates a timestamped SQLite backup and verifies it with SHA-256
      before writing anything to PostgreSQL.
    * The destination database must be empty. No table is dropped or truncated.
    * Schema is created with the project's existing Alembic migrations.
    * Row counts, primary keys, every copied column value and foreign-key
      relationships are verified after copying.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    create_engine,
    func,
    inspect,
    select,
    table as sqla_table,
)
from sqlalchemy.exc import SQLAlchemyError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_SQLITE_PATH = PROJECT_ROOT / "instance" / "quizcraft.db"
MIGRATIONS_DIR = PROJECT_ROOT / "migrations"

TARGET_DATABASE_URL_ENV = "TARGET_DATABASE_URL"
LOCAL_SQLITE_PATH_ENV = "LOCAL_SQLITE_PATH"

TABLE_ORDER = [
    "users",
    "student_profiles",
    "teacher_profiles",
    "classrooms",
    "classroom_members",
    "quizzes",
    "questions",
    "question_options",
    "quiz_attempts",
    "quiz_answers",
    "skillforge_questions",
    "skillforge_attempts",
    "skillforge_answers",
    "password_reset_tokens",
]

SCHEMA_PREFIXES = (
    ("postgres://", "postgresql+psycopg://"),
    ("postgresql://", "postgresql+psycopg://"),
    ("postgresql+psycopg2://", "postgresql+psycopg://"),
)


class MigrationError(RuntimeError):
    """A safety check failed. Messages never include connection URLs."""


def _coerce_value(column, value):
    """Adapt SQLite values to PostgreSQL column types without changing meaning."""
    if value is None:
        return None

    python_type = getattr(column.type, "python_type", None)
    try:
        if python_type is bool and not isinstance(value, bool):
            return bool(value)
        if (
            python_type is datetime
            and isinstance(value, datetime)
            and getattr(column.type, "timezone", False)
        ):
            # SQLite drops timezone info. The application stores UTC, so make
            # the stored instant explicit and comparable for TIMESTAMPTZ columns.
            if value.tzinfo is None:
                return value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc)
    except NotImplementedError:
        pass
    return value


def normalise_target_url(url: str) -> str:
    cleaned = (url or "").strip()
    if not cleaned:
        raise MigrationError(
            f"Set {TARGET_DATABASE_URL_ENV} privately in your shell before "
            "running this script."
        )
    for old_prefix, new_prefix in SCHEMA_PREFIXES:
        if cleaned.startswith(old_prefix):
            return new_prefix + cleaned[len(old_prefix) :]
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned
    raise MigrationError(
        "The target must be a PostgreSQL URL. The value was not printed."
    )


def sqlite_path_from_env() -> Path:
    configured = os.environ.get(LOCAL_SQLITE_PATH_ENV, "").strip()
    path = Path(configured) if configured else DEFAULT_SQLITE_PATH
    path = path.expanduser().resolve()
    if not path.is_file():
        raise MigrationError(f"SQLite database not found: {path}")
    return path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sqlite_table_counts(path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    with closing(sqlite3.connect(path)) as connection:
        existing = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        for name in TABLE_ORDER:
            if name in existing:
                counts[name] = int(
                    connection.execute(
                        f'SELECT COUNT(*) FROM "{name}"'
                    ).fetchone()[0]
                )
    return counts


def create_verified_backup(path: Path) -> tuple[Path, str]:
    destination_dir = path.parent / "backups"
    destination_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    destination = destination_dir / f"sqlite-to-postgres-{stamp}.db"
    sidecar = destination_dir / f"{destination.name}.sha256"

    if destination.exists() or sidecar.exists():
        raise MigrationError(
            "Refusing to overwrite an existing timestamped backup."
        )

    # SQLite's backup API creates a consistent snapshot without modifying source.
    with closing(sqlite3.connect(path)) as source_db:
        with closing(sqlite3.connect(destination)) as backup_db:
            source_db.backup(backup_db)
            backup_db.commit()

    with closing(sqlite3.connect(destination)) as backup_db:
        integrity = backup_db.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise MigrationError("SQLite backup failed PRAGMA integrity_check.")
    backup_counts = sqlite_table_counts(destination)

    source_counts = sqlite_table_counts(path)
    if backup_counts != source_counts:
        raise MigrationError("SQLite backup row counts do not match the source.")

    digest = sha256_file(destination)
    sidecar.write_text(f"{digest}  {destination.name}\n", encoding="utf-8")

    recorded = sidecar.read_text(encoding="utf-8").split(maxsplit=1)[0].strip()
    verified = sha256_file(destination)
    if recorded != verified or verified != digest:
        raise MigrationError("SQLite backup SHA-256 verification failed.")

    return destination, digest


def target_table_state(target_url: str) -> dict[str, int]:
    engine = create_engine(target_url)
    try:
        with engine.connect() as connection:
            inspector = inspect(connection)
            names = inspector.get_table_names()
            counts: dict[str, int] = {}
            for name in names:
                counts[name] = int(
                    connection.execute(
                        select(func.count()).select_from(sqla_table(name))
                    ).scalar_one()
                )
            return counts
    except SQLAlchemyError as exc:
        raise MigrationError(
            f"Could not connect to PostgreSQL ({type(exc).__name__}). "
            "Check TARGET_DATABASE_URL privately."
        ) from None
    finally:
        engine.dispose()


def assert_target_empty(target_url: str) -> None:
    state = target_table_state(target_url)
    if not state:
        return

    known_tables = sorted(set(state) & set(TABLE_ORDER))
    non_empty = sorted(name for name, count in state.items() if count > 0)

    if known_tables or non_empty:
        raise MigrationError(
            "Destination database is not empty. Choose a fresh, empty "
            "PostgreSQL database. Nothing was changed. Table names only: "
            + ", ".join(sorted(set(known_tables) | set(non_empty)))
        )


def run_alembic_upgrade(target_url: str) -> None:
    # config.py reads environment at import time. Set env before importing app.
    os.environ["DATABASE_URL"] = target_url
    os.environ["APP_ENV"] = "development"
    os.environ["FLASK_DEBUG"] = "0"

    from flask_migrate import upgrade

    from app import create_app

    app = create_app()
    with app.app_context():
        upgrade(directory=str(MIGRATIONS_DIR))


def copy_data(source_path: Path, target_url: str) -> None:
    source_engine = create_engine(
        f"sqlite:///{source_path.as_posix()}"
    )
    target_engine = create_engine(target_url)

    from sqlalchemy import MetaData

    source_metadata = MetaData()
    target_metadata = MetaData()

    try:
        source_metadata.reflect(bind=source_engine)
        target_metadata.reflect(bind=target_engine)

        with source_engine.connect() as source_connection:
            with target_engine.begin() as target_connection:
                for name in TABLE_ORDER:
                    source_table = source_metadata.tables.get(name)
                    target_table = target_metadata.tables.get(name)
                    if source_table is None or target_table is None:
                        continue

                    target_columns = {
                        column.name: column for column in target_table.columns
                    }
                    rows = source_connection.execute(
                        select(source_table)
                    ).mappings()

                    buffer: list[dict[str, object]] = []
                    for row in rows:
                        payload = {
                            key: _coerce_value(target_columns[key], row[key])
                            for key in target_columns
                            if key in row.keys()
                        }
                        buffer.append(payload)
                        if len(buffer) >= 500:
                            target_connection.execute(
                                target_table.insert(), buffer
                            )
                            buffer.clear()
                    if buffer:
                        target_connection.execute(target_table.insert(), buffer)

                # Explicit primary keys do not advance PostgreSQL sequences.
                for name in TABLE_ORDER:
                    target_table = target_metadata.tables.get(name)
                    if target_table is None:
                        continue
                    for column in target_table.primary_key.columns:
                        sequence = target_connection.execute(
                            text_select_pg_sequence(),
                            {"table": name, "column": column.name},
                        ).scalar()
                        if not sequence:
                            continue
                        max_value = target_connection.execute(
                            select(func.max(column))
                        ).scalar_one()
                        target_connection.execute(
                            text_setval(),
                            {
                                "sequence": sequence,
                                "value": int(max_value or 1),
                                "called": bool(max_value is not None),
                            },
                        )
    except SQLAlchemyError as exc:
        raise MigrationError(
            f"Data copy failed ({type(exc).__name__}). No destructive "
            "cleanup was attempted; inspect the destination privately."
        ) from None
    finally:
        source_engine.dispose()
        target_engine.dispose()


def text_select_pg_sequence():
    from sqlalchemy import text

    return text(
        "SELECT pg_get_serial_sequence(:table, :column)"
    )


def text_setval():
    from sqlalchemy import text

    return text("SELECT setval(:sequence, :value, :called)")


def verify_migration(source_path: Path, target_url: str) -> None:
    source_engine = create_engine(f"sqlite:///{source_path.as_posix()}")
    target_engine = create_engine(target_url)

    from sqlalchemy import MetaData

    source_metadata = MetaData()
    target_metadata = MetaData()

    try:
        source_metadata.reflect(bind=source_engine)
        target_metadata.reflect(bind=target_engine)

        source_counts = sqlite_table_counts(source_path)

        with source_engine.connect() as source_connection, target_engine.connect() as target_connection:
            for name in TABLE_ORDER:
                if name not in source_counts:
                    continue
                if name not in source_metadata.tables:
                    raise MigrationError(
                        f"Missing source table during verification: {name}"
                    )
                if name not in target_metadata.tables:
                    raise MigrationError(
                        f"Missing destination table after migration: {name}"
                    )

                source_table = source_metadata.tables[name]
                target_table = target_metadata.tables[name]
                target_count = int(
                    target_connection.execute(
                        select(func.count()).select_from(target_table)
                    ).scalar_one()
                )
                if source_counts[name] != target_count:
                    raise MigrationError(
                        f"Row count mismatch in {name}: "
                        f"SQLite={source_counts[name]}, "
                        f"PostgreSQL={target_count}"
                    )

                source_pk = list(source_table.primary_key.columns)
                target_pk = list(target_table.primary_key.columns)
                if [column.name for column in source_pk] != [
                    column.name for column in target_pk
                ]:
                    raise MigrationError(
                        f"Primary-key definition mismatch in {name}"
                    )
                source_keys = {
                    tuple(row)
                    for row in source_connection.execute(select(*source_pk))
                }
                target_keys = {
                    tuple(row)
                    for row in target_connection.execute(select(*target_pk))
                }
                if source_keys != target_keys:
                    raise MigrationError(f"Primary-key values differ in {name}")

                # Compare every copied column value. Values are normalised with
                # the same type rules used during copy so SQLite/PostgreSQL
                # differences (booleans, naive vs aware UTC datetimes) do not
                # create false mismatches.
                source_column_names = sorted(source_table.columns.keys())
                target_column_names = sorted(target_table.columns.keys())
                if source_column_names != target_column_names:
                    differing = sorted(
                        set(source_column_names) ^ set(target_column_names)
                    )
                    raise MigrationError(
                        f"Column definitions differ in {name}: "
                        + ", ".join(differing)
                    )

                source_columns = [
                    source_table.columns[column_name]
                    for column_name in source_column_names
                ]
                target_columns = [
                    target_table.columns[column_name]
                    for column_name in target_column_names
                ]

                source_rows = {}
                for row in source_connection.execute(
                    select(*source_columns)
                ).mappings():
                    key = tuple(row[column.name] for column in source_pk)
                    source_rows[key] = {
                        column.name: _coerce_value(
                            target_table.columns[column.name], row[column.name]
                        )
                        for column in source_columns
                    }

                target_rows = {}
                for row in target_connection.execute(
                    select(*target_columns)
                ).mappings():
                    key = tuple(row[column.name] for column in target_pk)
                    target_rows[key] = {
                        column.name: _coerce_value(column, row[column.name])
                        for column in target_columns
                    }

                if set(source_rows) != set(target_rows):
                    raise MigrationError(f"Row keys differ in {name}")

                for key in source_keys:
                    for column_name in source_column_names:
                        if (
                            source_rows[key][column_name]
                            != target_rows[key][column_name]
                        ):
                            raise MigrationError(
                                f"Value mismatch in {name}.{column_name} "
                                f"for primary key {key}"
                            )

            for table_obj in target_metadata.sorted_tables:
                for foreign_key in table_obj.foreign_key_constraints:
                    for element in foreign_key.elements:
                        child = element.parent
                        parent = element.column
                        if child.table is None or parent.table is None:
                            continue
                        orphans = int(
                            target_connection.execute(
                                select(func.count())
                                .select_from(child.table)
                                .join(parent.table, child == parent, isouter=True)
                                .where(child.isnot(None), parent.is_(None))
                            ).scalar_one()
                        )
                        if orphans:
                            raise MigrationError(
                                "Foreign-key verification failed for "
                                f"{child.table.name}.{child.name}"
                            )

        print(
            "Verification OK: row counts, primary keys, all column values and "
            "foreign-key relationships match."
        )
        for name in TABLE_ORDER:
            if name in source_counts:
                print(f"  {name}: {source_counts[name]}")
    except SQLAlchemyError as exc:
        raise MigrationError(
            f"Verification failed ({type(exc).__name__})."
        ) from None
    finally:
        source_engine.dispose()
        target_engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely migrate QuizCraft SQLite data into empty PostgreSQL."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually perform the migration. Without this flag, dry-run only.",
    )
    args = parser.parse_args()

    print("== QuizCraft SQLite -> PostgreSQL migration ==")
    print("Mode:", "APPLY" if args.apply else "DRY RUN (no changes)")

    target_url = normalise_target_url(
        os.environ.get(TARGET_DATABASE_URL_ENV, "")
    )
    source_path = sqlite_path_from_env()
    print("SQLite source:", source_path)

    source_counts = sqlite_table_counts(source_path)
    print("SQLite row counts:")
    for name in TABLE_ORDER:
        if name in source_counts:
            print(f"  {name}: {source_counts[name]}")

    print("PostgreSQL target: configured (value hidden)")
    assert_target_empty(target_url)
    print("PostgreSQL target is empty.")

    if not args.apply:
        print("\nDry run complete. No backup was created and no data was copied.")
        print("To perform the migration, set TARGET_DATABASE_URL privately and rerun")
        print("this script with --apply.")
        return 0

    print("\n== Creating verified backup ==")
    backup_path, digest = create_verified_backup(source_path)
    print("Backup:", backup_path)
    print("SHA-256:", digest)

    print("\n== Rechecking destination before writes ==")
    assert_target_empty(target_url)

    print("\n== Applying Alembic schema migrations ==")
    run_alembic_upgrade(target_url)

    print("\n== Copying data ==")
    copy_data(source_path, target_url)

    print("\n== Verifying migration ==")
    verify_migration(source_path, target_url)

    print("\nMigration complete. The original SQLite database was not modified.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except MigrationError as error:
        print(f"\nABORT: {error}")
        raise SystemExit(1) from None
