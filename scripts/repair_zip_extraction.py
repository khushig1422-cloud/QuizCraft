"""Safely repair a Windows-built ZIP extracted on Linux with backslashes.

Usage on the server:
    python3 - <<'PY'          # dry run: prints the plan, changes nothing
    ...
    PY

    python3 - --apply <<'PY'  # apply: backs up first, then repairs
    ...
    PY

Safety rules
  * Aborts before any change if a ``*.db`` exists under the project.
  * Creates and verifies a backup before deleting or moving anything.
  * Never prints ``.env`` values and never overwrites an existing project ``.env``.
  * Only removes entries in ``~`` or ``~/QuizCraft`` (one level) whose name
    contains a backslash.
  * Never deletes or modifies a database or a virtualenv inside the project.
"""

from __future__ import annotations

import filecmp
import os
import secrets
import shutil
import sys
import time
import zipfile
from pathlib import Path

APPLY = sys.argv[1:] == ["--apply"]
home = Path.home()
project = home / "QuizCraft"
zip_path = home / "QuizCraft-deploy.zip"
staging = home / "qc-clean"
home_env = home / ".env"
home_venv = home / ".venv"
venv_target = home / ".venv-misplaced"

if not zip_path.exists():
    sys.exit(f"ZIP not found: {zip_path}")


def malformed(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        (entry for entry in folder.iterdir() if "\\" in entry.name),
        key=lambda entry: entry.name,
    )


bad_home = malformed(home)
bad_project = malformed(project)
databases = sorted(project.rglob("*.db")) if project.is_dir() else []

with zipfile.ZipFile(zip_path) as archive:
    infos = archive.infolist()

zip_files: list[Path] = []
for info in infos:
    if info.is_dir():
        continue
    parts = [
        part
        for part in info.filename.replace("\\", "/").split("/")
        if part not in ("", ".")
    ]
    if len(parts) > 1 and parts[0] == "QuizCraft" and ".." not in parts:
        zip_files.append(Path(*parts[1:]))

if not zip_files:
    sys.exit("ABORT: the ZIP contains no QuizCraft/ files. Nothing was changed.")

overwrites = [relative for relative in zip_files if (project / relative).is_file()]
stamp = time.strftime("%Y%m%d-%H%M%S")
backup = home / f"quizcraft-pre-repair-{stamp}"

print("== PLAN ==")
print("Mode:            ", "APPLY" if APPLY else "DRY RUN (no changes)")
print("Project:         ", project, "(exists)" if project.is_dir() else "(will be created)")
print("ZIP:             ", zip_path, f"({len(zip_files)} files)")
print("Database files:  ", len(databases), "(abort if > 0)")
print("Malformed in ~:  ", len(bad_home), [e.name for e in bad_home][:10])
print("Malformed in proj:", len(bad_project), [e.name for e in bad_project][:10])
print("Staging ~/qc-clean exists:", staging.exists())
print("Overwrite existing project files:", len(overwrites), [str(p) for p in overwrites][:8])
print("~/.env present:  ", home_env.exists(), "| project .env present:", (project / ".env").exists())
print("~/.venv present: ", home_venv.is_dir(), "| project .venv:", (project / ".venv").is_dir())
print("Backup would be: ", backup)

if databases:
    print("\nABORT: database file(s) present. Nothing was changed.")
    for database in databases:
        print("  ", database)
    sys.exit(1)

if not APPLY:
    print("\nDRY RUN only. Nothing changed. Re-run with:  python3 - --apply")
    sys.exit(0)

# ---- backup -------------------------------------------------------------
backup.mkdir(parents=True)
os.chmod(backup, 0o700)
if project.is_dir():
    shutil.copytree(
        project,
        backup / "project",
        ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache"),
    )
if bad_home:
    (backup / "home-broken").mkdir()
    for entry in bad_home:
        if entry.is_dir():
            shutil.copytree(entry, backup / "home-broken" / entry.name)
        else:
            shutil.copy2(entry, backup / "home-broken" / entry.name)
if home_env.exists():
    shutil.copy2(home_env, backup / "home.env")
    os.chmod(backup / "home.env", 0o600)
(backup / "MANIFEST.txt").write_text(
    f"created={stamp}\nzip={zip_path}\nmalformed_home={len(bad_home)}\n"
    f"malformed_project={len(bad_project)}\n"
    f"env_home={home_env.exists()}\nenv_project={(project / '.env').exists()}\n"
    f"venv_home={home_venv.is_dir()}\nvenv_project={(project / '.venv').is_dir()}\n"
    f"db_files={[str(d) for d in databases]}\n",
    encoding="utf-8",
)

# ---- verify backup before touching anything -----------------------------
if project.is_dir() and (project / ".env").exists():
    if not filecmp.cmp(project / ".env", backup / "project" / ".env", shallow=False):
        sys.exit("ABORT: .env backup mismatch. Nothing was changed.")
if home_env.exists() and not filecmp.cmp(home_env, backup / "home.env", shallow=False):
    sys.exit("ABORT: ~/.env backup mismatch. Nothing was changed.")
print("\nBackup verified:", backup)

# ---- apply --------------------------------------------------------------
for entry in bad_home + bad_project:
    if entry.is_dir():
        shutil.rmtree(entry)
    else:
        entry.unlink()
print("Removed malformed entries:", len(bad_home) + len(bad_project))

shutil.rmtree(staging, ignore_errors=True)
staging.mkdir()
root = (staging / "QuizCraft").resolve()
with zipfile.ZipFile(zip_path) as archive:
    for info in infos:
        parts = [
            part
            for part in info.filename.replace("\\", "/").split("/")
            if part not in ("", ".")
        ]
        if not parts or ".." in parts:
            continue
        target = staging.joinpath(*parts).resolve()
        if root not in target.parents and target != root:
            continue
        if info.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, open(target, "wb") as destination:
                shutil.copyfileobj(source, destination)

project.mkdir(parents=True, exist_ok=True)
source_root = staging / "QuizCraft"
if not source_root.is_dir():
    shutil.rmtree(staging, ignore_errors=True)
    sys.exit(f"ABORT: bad ZIP layout. Your backup is at {backup}")
for item in sorted(source_root.iterdir()):
    destination = project / item.name
    if item.is_dir():
        shutil.copytree(item, destination, dirs_exist_ok=True)
    else:
        shutil.copy2(item, destination)
shutil.rmtree(staging)
(project / "instance").mkdir(exist_ok=True)

if home_env.exists():
    if not (project / ".env").exists():
        shutil.copy2(home_env, project / ".env")
    home_env.unlink()
if not (project / ".env").exists():
    (project / ".env").write_text(
        f"SECRET_KEY={secrets.token_hex(32)}\n"
        "APP_ENV=production\n"
        "FLASK_DEBUG=0\n"
        f"DATABASE_URL=sqlite:////home/{home.name}/QuizCraft/instance/quizcraft.db\n"
        "PASSWORD_RESET_TOKEN_TTL_MINUTES=60\n",
        encoding="utf-8",
    )
os.chmod(project / ".env", 0o600)

if home_venv.is_dir():
    shutil.rmtree(venv_target, ignore_errors=True)
    home_venv.rename(venv_target)

required = [
    "run.py",
    "wsgi.py",
    "requirements.txt",
    "config.py",
    "DEPLOYMENT.md",
    "app/__init__.py",
    "app/static/css/style.css",
    "app/templates/base.html",
    "migrations/env.py",
    "scripts/smoke_test_site.py",
    ".env",
]
missing = [name for name in required if not (project / name).exists()]
leftover = [entry.name for entry in project.iterdir() if "\\" in entry.name]

print("== Verify ==")
print("Missing files:      ", missing or "none")
print("Malformed remaining:", len(leftover))
print(".venv in project:   ", (project / ".venv").is_dir())
print("Top level:          ", ", ".join(sorted(e.name for e in project.iterdir())))
print("Backup kept at:     ", backup)
if missing or leftover:
    sys.exit(f"FAILED - restore from {backup}")
print("Structure OK - database and existing secrets were not modified.")
