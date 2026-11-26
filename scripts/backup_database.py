r"""Create a consistent timestamped backup of the QuizCraft SQLite database.

Usage:
    .\.venv\Scripts\python.exe scripts/backup_database.py
    python scripts/backup_database.py

On a Linux host the same command works inside the project folder. Backups are
written to ``instance/backups/`` and are never served by the website.
"""

from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

# Allow running this file directly, even though ``config.py`` is one level up.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config  # noqa: E402

SQLITE_PREFIX = "sqlite:///"


def sqlite_path(uri: str) -> Path:
    if not uri.startswith(SQLITE_PREFIX):
        raise SystemExit(
            "This helper only backs up SQLite databases. For PostgreSQL, use "
            "your provider's own backup/snapshot feature."
        )
    raw = uri[len(SQLITE_PREFIX) :]
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def main() -> None:
    source = sqlite_path(Config.SQLALCHEMY_DATABASE_URI)
    if not source.exists():
        raise SystemExit(f"Database not found: {source}")

    destination_dir = source.parent / "backups"
    destination_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    destination = destination_dir / f"quizcraft-{stamp}.db"

    # SQLite's backup API copies a consistent snapshot even while the site is
    # running. A plain file copy can catch a half-written transaction.
    with sqlite3.connect(source) as source_db:
        with sqlite3.connect(destination) as destination_db:
            source_db.backup(destination_db)

    print(f"Backup created: {destination}")
    print(f"Size: {destination.stat().st_size} bytes")


if __name__ == "__main__":
    main()
