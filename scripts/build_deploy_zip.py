r"""Build a deployment ZIP that is safe for Linux hosts.

Windows' Compress-Archive writes backslash path separators, which Linux
``unzip`` treats as literal characters ("QuizCraft\app\routes.py") instead of
folders. This script writes POSIX separators and excludes everything secret or
machine-specific:

  * .env files (except .env.example)
  * instance/ (databases and backups)
  * .venv/ and caches
  * *.db, *.sqlite, *.log, *.pyc

Usage:
    .\.venv\Scripts\python.exe scripts\build_deploy_zip.py
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT = PROJECT_ROOT.parent / "QuizCraft-deploy.zip"

EXCLUDE_DIRS = {
    ".venv",
    "venv",
    "instance",
    "__pycache__",
    ".pytest_cache",
    ".git",
    "uploads",
    "reports",
    ".vscode",
    ".idea",
}
EXCLUDE_SUFFIXES = {".pyc", ".db", ".sqlite", ".sqlite3", ".log"}
EXCLUDE_NAMES = {".env", "Thumbs.db", "Desktop.ini", ".DS_Store"}


def is_included(path: Path) -> bool:
    relative = path.relative_to(PROJECT_ROOT)
    if any(part in EXCLUDE_DIRS for part in relative.parts):
        return False
    if path.name in EXCLUDE_NAMES:
        return False
    if path.name.startswith(".env.") and path.name != ".env.example":
        return False
    if path.suffix.lower() in EXCLUDE_SUFFIXES:
        return False
    return True


def main() -> None:
    files = sorted(
        p for p in PROJECT_ROOT.rglob("*") if p.is_file() and is_included(p)
    )
    if not files:
        raise SystemExit("Nothing to package.")

    if OUTPUT.exists():
        OUTPUT.unlink()

    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in files:
            arcname = "QuizCraft/" + file_path.relative_to(PROJECT_ROOT).as_posix()
            archive.write(file_path, arcname)

    with zipfile.ZipFile(OUTPUT) as archive:
        names = archive.namelist()

    bad = [n for n in names if "\\" in n]
    leaked = [
        n
        for n in names
        if n.endswith("/.env")
        or "/instance/" in n
        or "/.venv/" in n
        or n.lower().endswith((".db", ".sqlite", ".log"))
    ]
    if bad or leaked:
        OUTPUT.unlink()
        raise SystemExit(
            f"Refusing to publish an unsafe ZIP (backslashes={len(bad)}, "
            f"secrets/data={len(leaked)})."
        )

    print(f"Created: {OUTPUT}")
    print(f"Files:   {len(names)}")
    print(f"Size:    {OUTPUT.stat().st_size / 1024:.1f} KiB")
    print("Checks:  POSIX separators OK, no .env, no database, no virtualenv")


if __name__ == "__main__":
    sys.exit(main())
