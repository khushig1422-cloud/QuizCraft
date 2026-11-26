"""One-shot, verified repair of the broken QuizCraft extraction.

Target state, confirmed by the dry-run inspection on the server:

    project folder          : /home/myquizcraft/QuizCraft
    ZIP                     : /home/myquizcraft/QuizCraft-deploy.zip
    ZIP entries             : 120, all with Windows backslash paths
    malformed in project    : 120
    malformed in home       : 0
    project .env            : present
    project .venv           : present
    database files          : none

Order of operations:

    1. pre-flight checks          (writes nothing)
         - staging folder must not exist
         - no .db / .sqlite / .sqlite3 files anywhere in the project
         - ZIP opened, fully validated with testzip()
         - ZIP root layout and required members checked
         - exactly 120 backslash entries and 120 malformed files expected
    2. full backup of the project (excludes only the rebuildable .venv)
    3. backup verification        (.env byte-for-byte + file count)
    4. delete exactly 120 malformed entries
    5. extract the ZIP with POSIX paths into a staging folder created by
       this script, then merge
    6. final verification         (.env identical, .venv intact, files present)

The script never prints, copies, rewrites or chmods .env contents. Every abort
in steps 1 and 3 happens before the destructive step, and step 6 reports the
backup path if anything looks wrong.
"""

from __future__ import annotations

import filecmp
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

ACCOUNT = Path.home()
PROJECT = ACCOUNT / "QuizCraft"
ZIP_PATH = ACCOUNT / "QuizCraft-deploy.zip"
STAGING = ACCOUNT / "qc-clean"
EXPECTED_MALFORMED = 120
EXCLUDED = {".venv", "__pycache__", ".pytest_cache"}
DATABASE_SUFFIXES = {".db", ".sqlite", ".sqlite3"}

STAMP = time.strftime("%Y%m%d-%H%M%S")
BACKUP = ACCOUNT / f"quizcraft-pre-repair-{STAMP}"

REQUIRED = [
    "run.py",
    "wsgi.py",
    "requirements.txt",
    "config.py",
    "README.md",
    "DEPLOYMENT.md",
    "Procfile",
    ".env.example",
    "app/__init__.py",
    "app/static/css/style.css",
    "app/templates/base.html",
    "migrations/env.py",
    "scripts/smoke_test_site.py",
    ".env",
]

REQUIRED_IN_ZIP = [
    "run.py",
    "wsgi.py",
    "config.py",
    "requirements.txt",
    "app/__init__.py",
    "app/templates/base.html",
    "migrations/env.py",
]


def abort(message: str, backup: Path | None = None) -> None:
    print(f"\nABORT: {message}")
    if backup is None:
        print("No files were changed.")
    else:
        print(f"Partial changes may exist. Restore from: {backup}")
    sys.exit(1)


def malformed(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        (entry for entry in folder.iterdir() if "\\" in entry.name),
        key=lambda entry: entry.name,
    )


def database_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in DATABASE_SUFFIXES
    )


def count_files(root: Path) -> int:
    total = 0
    for _, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs if name not in EXCLUDED]
        total += len(files)
    return total


# --------------------------------------------------------------------------
# 1. Pre-flight checks - nothing is written in this section
# --------------------------------------------------------------------------
print("== 1. Pre-flight ==")

if not PROJECT.is_dir():
    abort(f"project folder not found: {PROJECT}")
if not ZIP_PATH.is_file():
    abort(f"ZIP not found: {ZIP_PATH}")
if not (PROJECT / ".env").is_file():
    abort("project .env is missing; refusing to continue")
if not (PROJECT / ".venv").is_dir():
    abort("project .venv is missing; refusing to continue")

if STAGING.exists():
    abort(
        f"staging folder already exists: {STAGING}\n"
        f"Move it away first, then re-run:  mv {STAGING} {STAGING}.old"
    )

databases = database_files(PROJECT)
if databases:
    print("Database file(s) detected:")
    for database in databases:
        print("  ", database)
    abort("a database file exists - the database must never be touched")

bad_project = malformed(PROJECT)
if len(bad_project) != EXPECTED_MALFORMED:
    print(f"Malformed entries in project: {len(bad_project)} (expected {EXPECTED_MALFORMED})")
    print("First entries:", [entry.name for entry in bad_project[:5]])
    abort("the folder does not match the inspected state; re-run the dry run")

bad_home = malformed(ACCOUNT)
if bad_home:
    abort(f"unexpected malformed entries in the home folder: {len(bad_home)}")

if BACKUP.exists():
    abort(f"backup folder already exists: {BACKUP}")

# ---- ZIP: full integrity and layout validation ---------------------------
try:
    with zipfile.ZipFile(ZIP_PATH) as archive:
        corrupt_member = archive.testzip()
        infos = archive.infolist()
        names = archive.namelist()
except (zipfile.BadZipFile, OSError) as exc:
    abort(f"the ZIP cannot be read: {exc}")

if corrupt_member is not None:
    abort(f"ZIP integrity check (testzip) failed at member: {corrupt_member}")

normalised = [name.replace("\\", "/") for name in names]

unsafe = [
    name
    for name in normalised
    if name.startswith("/") or ".." in name.split("/")
]
if unsafe:
    abort(f"the ZIP contains unsafe paths: {unsafe[:5]}")

outside_root = [
    name
    for name in normalised
    if not (name == "QuizCraft" or name.startswith("QuizCraft/"))
]
if outside_root:
    abort(f"the ZIP has entries outside the QuizCraft/ folder: {outside_root[:5]}")

zip_relative = {
    name[len("QuizCraft/"):]
    for name in normalised
    if name.startswith("QuizCraft/")
}
missing_in_zip = sorted(path for path in REQUIRED_IN_ZIP if path not in zip_relative)
if missing_in_zip:
    abort(f"the ZIP is missing expected files: {missing_in_zip}")

if "QuizCraft/.env" in normalised:
    abort("the ZIP contains a .env file; refusing to overwrite the existing .env")

zip_databases = [
    name
    for name in normalised
    if Path(name).suffix.lower() in DATABASE_SUFFIXES
]
if zip_databases:
    abort(f"the ZIP contains database file(s): {zip_databases[:5]}")

windows_names = [name for name in names if "\\" in name]
if len(windows_names) != EXPECTED_MALFORMED:
    abort(
        f"the ZIP contains {len(windows_names)} backslash entries, "
        f"expected {EXPECTED_MALFORMED}"
    )

zip_file_count = sum(1 for info in infos if not info.is_dir())

print(f"Project:              {PROJECT}")
print(f"ZIP:                  {ZIP_PATH}")
print(f"ZIP integrity:        OK (testzip)")
print(f"ZIP root layout:      QuizCraft/ only")
print(f"ZIP entries:          {len(names)} ({zip_file_count} files, "
      f"{len(windows_names)} with backslashes)")
print(f"Malformed in project: {len(bad_project)}")
print(f"Malformed in home:    {len(bad_home)}")
print(f"Database files:       {len(databases)}")
print(f"Staging folder:       absent ({STAGING})")
print(f"Backup target:        {BACKUP}")

# --------------------------------------------------------------------------
# 2. Backup - complete project copy, before anything is removed
# --------------------------------------------------------------------------
print("\n== 2. Backup ==")

BACKUP.mkdir(parents=True)
os.chmod(BACKUP, 0o700)
shutil.copytree(
    PROJECT,
    BACKUP / "project",
    ignore=shutil.ignore_patterns(*EXCLUDED),
)
shutil.copy2(PROJECT / ".env", BACKUP / "project.env")
os.chmod(BACKUP / "project.env", 0o600)

(BACKUP / "MANIFEST.txt").write_text(
    "\n".join(
        [
            f"created={STAMP}",
            f"project={PROJECT}",
            f"zip={ZIP_PATH}",
            f"zip_entries={len(names)}",
            f"zip_files={zip_file_count}",
            f"zip_backslash_entries={len(windows_names)}",
            f"malformed_project={len(bad_project)}",
            f"malformed_home={len(bad_home)}",
            f"database_files={len(databases)}",
            f"env_present={(PROJECT / '.env').is_file()}",
            f"venv_present={(PROJECT / '.venv').is_dir()}",
        ]
    )
    + "\n",
    encoding="utf-8",
)
print(f"Backup written:       {BACKUP}")

# --------------------------------------------------------------------------
# 3. Verify the backup before deleting anything
# --------------------------------------------------------------------------
print("\n== 3. Verify backup ==")

if not (BACKUP / "project" / ".env").is_file():
    abort("the backup does not contain .env", BACKUP)
if not filecmp.cmp(PROJECT / ".env", BACKUP / "project" / ".env", shallow=False):
    abort("the backed-up .env differs from the original", BACKUP)
print("  OK   .env inside project backup: byte-for-byte identical")

if not filecmp.cmp(PROJECT / ".env", BACKUP / "project.env", shallow=False):
    abort("the standalone .env copy differs from the original", BACKUP)
print("  OK   standalone .env copy: byte-for-byte identical")

original_count = count_files(PROJECT)
backup_count = count_files(BACKUP / "project")
if original_count != backup_count:
    abort(f"backup has {backup_count} files, original has {original_count}", BACKUP)
print(f"  OK   file count: {backup_count} files match")

print("Backup verified - safe to continue")

# --------------------------------------------------------------------------
# 4. Remove exactly the 120 malformed entries
# --------------------------------------------------------------------------
print("\n== 4. Remove malformed entries ==")

removed = 0
for entry in bad_project:
    if not entry.exists():
        continue
    if entry.is_dir():
        shutil.rmtree(entry)
    else:
        entry.unlink()
    removed += 1
print(f"Removed:              {removed} entries")

if malformed(PROJECT):
    abort(f"{len(malformed(PROJECT))} malformed entries remain", BACKUP)

# --------------------------------------------------------------------------
# 5. Extract the ZIP with corrected POSIX paths
# --------------------------------------------------------------------------
print("\n== 5. Extract ==")

# Pre-flight proved this does not exist, and nothing above creates it.
# The script never deletes a pre-existing staging folder.
if STAGING.exists():
    abort(f"staging folder appeared during the run: {STAGING}", BACKUP)
STAGING.mkdir()
root = (STAGING / "QuizCraft").resolve()

try:
    with zipfile.ZipFile(ZIP_PATH) as archive:
        for info in archive.infolist():
            parts = [
                part
                for part in info.filename.replace("\\", "/").split("/")
                if part not in ("", ".")
            ]
            if not parts or ".." in parts:
                continue
            target = STAGING.joinpath(*parts).resolve()
            if root not in target.parents and target != root:
                continue
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, open(target, "wb") as destination:
                    shutil.copyfileobj(source, destination)
except (zipfile.BadZipFile, OSError) as exc:
    shutil.rmtree(STAGING, ignore_errors=True)  # folder created by this script
    abort(f"extraction failed: {exc}", BACKUP)

source_root = STAGING / "QuizCraft"
if not source_root.is_dir():
    shutil.rmtree(STAGING, ignore_errors=True)  # folder created by this script
    abort("unexpected ZIP layout; the backup is intact", BACKUP)

for item in sorted(source_root.iterdir()):
    destination = PROJECT / item.name
    if item.is_dir():
        shutil.copytree(item, destination, dirs_exist_ok=True)
    else:
        shutil.copy2(item, destination)

shutil.rmtree(STAGING)  # folder created by this script
(PROJECT / "instance").mkdir(exist_ok=True)
print("Project files extracted; staging folder removed")

# --------------------------------------------------------------------------
# 6. Final verification
# --------------------------------------------------------------------------
print("\n== 6. Verify ==")

failures: list[str] = []

if not filecmp.cmp(PROJECT / ".env", BACKUP / "project.env", shallow=False):
    failures.append(".env changed during the repair")
if not (PROJECT / ".venv").is_dir():
    failures.append(".venv disappeared")
if malformed(PROJECT):
    failures.append(f"{len(malformed(PROJECT))} malformed entries remain")
if STAGING.exists():
    failures.append("staging folder still present")

missing = [name for name in REQUIRED if not (PROJECT / name).exists()]
if missing:
    failures.append(f"missing required files: {missing}")

new_databases = database_files(PROJECT)
if new_databases:
    failures.append(f"unexpected database file(s): {new_databases}")

print(f"  .env identical:      {'.env changed during the repair' not in failures}")
print(f"  .venv present:       {(PROJECT / '.venv').is_dir()}")
print(f"  malformed remaining: {len(malformed(PROJECT))}")
print(f"  missing files:       {missing or 'none'}")
print(f"  database files:      {len(new_databases)}")
print(f"  backup location:     {BACKUP}")

print("\nTop level of the project:")
for entry in sorted(PROJECT.iterdir(), key=lambda path: path.name):
    kind = "dir " if entry.is_dir() else "file"
    print(f"  [{kind}] {entry.name}")

if failures:
    print("\nFAILED:")
    for failure in failures:
        print("  -", failure)
    print("\nRestore with (copy-over, no deletion):")
    print(f"  cp -a {BACKUP}/project/. {PROJECT}/")
    print(f"  cp -a {BACKUP}/project.env {PROJECT}/.env")
    sys.exit(1)

print("\nStructure OK - the database was never touched and .env is unchanged.")
print(f"Backup kept at: {BACKUP}")
print("To restore if ever needed (copy-over, no deletion):")
print(f"  cp -a {BACKUP}/project/. {PROJECT}/")
print(f"  cp -a {BACKUP}/project.env {PROJECT}/.env")
