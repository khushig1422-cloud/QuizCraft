# QuizCraft — Render + Neon PostgreSQL deployment guide

This guide moves QuizCraft to a public HTTPS website on Render using Neon PostgreSQL.
It preserves the existing SQLite data by copying it into an **empty** Neon database.
The original SQLite database is never modified, deleted, overwritten, or uploaded.

Do not send passwords, secret keys, database URLs or API keys to anyone. Enter them
directly in Render or your local shell.

---

## 1. What was prepared locally

| File | Purpose |
|---|---|
| `requirements.txt` | Adds `psycopg[binary]` for PostgreSQL. |
| `config.py` | Keeps SQLite locally; normalises hosted PostgreSQL URLs to psycopg 3. |
| `wsgi.py` | Production WSGI entry point used by Gunicorn. |
| `Procfile` | Gunicorn start command using Render's `PORT`. |
| `render.yaml` | Render Web Service definition, health check and environment-variable names. |
| `scripts/migrate_sqlite_to_postgres.py` | Dry-run-by-default SQLite → PostgreSQL data copier. |
| `scripts/deployment_check.py` | Read-only deployment readiness checks. |
| `scripts/smoke_test_site.py` | Read-only public URL checks. |
| `app/auth/password_reset.py` | Adds HTTPS email API delivery for Render. |
| `.gitignore` | Excludes `.env`, databases, backups, virtual environments and archives. |

The app still supports SQLite locally. Nothing here runs a migration or deploys anything.

---

## 2. Important Render limitations

- Render free Web Services sleep when inactive; the first request after sleep can be slow.
- Render's filesystem is ephemeral. SQLite must **not** be the production database;
  the app now refuses to start in `APP_ENV=production` if `DATABASE_URL` is SQLite.
- Render free services block outbound SMTP ports 25, 465 and 587. Use the HTTPS email API
  configuration below. Without it, forgot-password fails safely: no reset link is logged
  or shown.
- Do not activate paid plans or buy a custom domain unless you explicitly decide to.

---

## 3. Neon PostgreSQL setup — exact steps

1. Go to <https://neon.tech/> and sign up with the free tier. Do not choose paid options.
2. Create a new project.
3. Choose a region close to your Render service region.
4. Create a database named `quizcraft` (or any clear name you prefer).
5. Open **Connection Details**.
6. Select the **pooled** connection string, not the direct one.
7. Ensure the URL includes `sslmode=require`. If it does not, append:

   ```text
   ?sslmode=require
   ```

   If the URL already has query parameters, append `&sslmode=require` instead.
8. Keep this URL private. You will use it in two places:
   - locally as `TARGET_DATABASE_URL` for the one-time data migration;
   - in Render as `DATABASE_URL`.

Do not create tables manually in Neon. The migration script runs the project's existing
Alembic migrations and refuses a non-empty destination database.

---

## 4. Local database backup and migration procedure

Run these from:

```powershell
cd C:\Users\LOQ\OneDrive\Desktop\QuizCraft
```

### 4.1 Check the current local data

```powershell
.\.venv\Scripts\python.exe scripts\deployment_check.py
```

Expected counts include:

- `users`: 4
- `classrooms`: 1
- `quizzes`: 1
- `questions`: 10
- `skillforge_questions`: 525
- `quiz_attempts`: 1
- `skillforge_attempts`: 5
- `password_reset_tokens`: 0

If these counts are unexpected, stop and investigate before migrating.

### 4.2 Make an extra timestamped backup

```powershell
.\.venv\Scripts\python.exe scripts\backup_database.py
```

This writes to `instance\backups\`. The original `instance\quizcraft.db` is not changed.

### 4.3 Set the private target URL in the current PowerShell session

```powershell
$env:TARGET_DATABASE_URL = "PASTE_NEON_POOLED_URL_HERE"
```

Do not commit this command. Do not paste the URL into chat.

### 4.4 Dry run — default, makes no changes

```powershell
.\.venv\Scripts\python.exe scripts\migrate_sqlite_to_postgres.py
```

The dry run prints source counts, confirms the Neon database is empty, and stops without
creating backups or writing data.

### 4.5 Apply — only after reviewing the dry run

```powershell
.\.venv\Scripts\python.exe scripts\migrate_sqlite_to_postgres.py --apply
```

What this does:

1. Creates a separate timestamped SQLite backup under `instance\backups\`.
2. Verifies that backup with SHA-256.
3. Rechecks that the Neon database is empty.
4. Runs the existing Alembic migrations.
5. Copies rows with explicit primary keys and foreign keys.
6. Advances PostgreSQL sequences.
7. Verifies row counts, primary keys, every copied column value and foreign-key
   relationships.
8. Leaves the original SQLite database untouched.

If any safety check fails, stop. Do not drop tables or truncate data.

---

## 5. Forgot-password email on Render

SMTP ports are blocked on Render. Use an HTTPS email API.

This project supports **Resend** through HTTPS. Create a free account at
<https://resend.com/>, verify a sending domain or use your approved sender, then create
an API key. Do not put the key in GitHub.

Configure these Render environment variables:

| Name | Value |
|---|---|
| `EMAIL_API_PROVIDER` | `resend` |
| `EMAIL_API_KEY` | your Resend API key, entered only in Render |
| `MAIL_DEFAULT_SENDER` | a verified sender address such as `QuizCraft <no-reply@your-domain>` |
| `PASSWORD_RESET_TOKEN_TTL_MINUTES` | `60` |

Optional:

| Name | Default |
|---|---|
| `EMAIL_API_URL` | `https://api.resend.com/emails` |
| `EMAIL_API_TIMEOUT_SECONDS` | `30` |

If no email provider is configured, forgot-password still creates secure tokens, but
delivery fails safely: the reset link is never written to logs or shown in the browser.
Configure an HTTPS email API to actually deliver links.

---

## 6. Exact environment variables in Render

Set these in the Render dashboard or through `render.yaml` placeholders. Enter secret
values directly in Render. Never print them.

| Variable | Required | Meaning |
|---|---:|---|
| `APP_ENV` | yes | Must be `production` (case/whitespace are normalized; required on Render). |
| `FLASK_DEBUG` | yes | Must be `0`. |
| `SECRET_KEY` | yes | Long random value; generate locally with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `DATABASE_URL` | yes | Neon pooled PostgreSQL URL with `sslmode=require`. |
| `EMAIL_API_PROVIDER` | recommended | `resend`. |
| `EMAIL_API_KEY` | recommended | Resend API key. |
| `MAIL_DEFAULT_SENDER` | recommended | Verified sender address. |
| `PASSWORD_RESET_TOKEN_TTL_MINUTES` | yes | `60`. |
| `SKILLFORGE_DAILY_REFRESH_ENABLED` | yes | `0`. |
| `PYTHONUNBUFFERED` | yes | `1`. |

Generate `SECRET_KEY` locally but do not paste it into chat or commit it.

Render supplies `RENDER`, `RENDER_SERVICE_ID` and `PORT` automatically; do not
add them manually. If `APP_ENV` is missing or invalid on Render, startup now
fails closed instead of silently using development/SQLite settings.

---

## 7. GitHub safety

Before creating or updating GitHub:

1. Confirm `.gitignore` contains `.env`, `.env.*`, `!.env.example`, `instance/`,
   `backups/`, `*.db`, `*.db.*`, `*.sqlite*`, `.venv/`, `venv/`, `env/`, and `*.zip`.
2. Never add `.env`, database files, backup files, `.venv`, or ZIP archives.
3. `render.yaml`, `requirements.txt`, `wsgi.py`, `Procfile`, `app/`, `migrations/`,
   `scripts/`, `tests/`, `README.md`, `DEPLOYMENT.md` and `RENDER_DEPLOYMENT.md`
   are safe to commit.

Local Git commands only when you are ready:

```powershell
git status --short
git add .
git commit -m "Prepare QuizCraft for Render and Neon PostgreSQL"
git branch -M main
```

Then create a repository on GitHub yourself and follow GitHub's shown commands to connect
the remote and push. Do not push until you have reviewed `git status --short`.

---

## 8. Exact Render setup steps

1. Go to <https://dashboard.render.com/> and sign in.
2. Click **New +** → **Web Service**.
3. Connect your GitHub repository.
4. Choose the **Free** plan. Do not select paid options.
5. Runtime: **Python**.
6. If Render detects `render.yaml`, accept the detected settings.
7. Otherwise set manually:

   - **Build Command**

     ```bash
     pip install -r requirements.txt
     ```

   - **Start Command**

     ```bash
     python -m flask --app "app:create_app" db upgrade && gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 120 wsgi:application
     ```

   - **Health Check Path**

     ```text
     /healthz
     ```

8. Add all environment variables from section 6.
9. Set `APP_ENV=production` and `FLASK_DEBUG=0`.
10. Click **Create Web Service**.
11. Wait for the first deploy to finish.
12. Render gives you an HTTPS URL such as:

    ```text
    https://YOUR-SERVICE.onrender.com
    ```

The start command uses Gunicorn and Render's `PORT`. It never uses Flask's development
server. The `db upgrade` step is idempotent and only applies pending migrations.

---

## 9. Post-deploy checks

From your PC:

```powershell
.\.venv\Scripts\python.exe scripts\deployment_check.py --url https://YOUR-SERVICE.onrender.com
.\.venv\Scripts\python.exe scripts\smoke_test_site.py https://YOUR-SERVICE.onrender.com
```

Then test manually on desktop and mobile:

1. Admin login and dashboard.
2. Teacher signup, admin approval, teacher dashboard.
3. Student signup/login and dashboard.
4. Classroom creation and joining.
5. Quiz questions, submission, score and history.
6. SkillForge practice, history and progress.
7. Forgot password for student and teacher.

If forgot-password fails, check Render logs for the generic error type. Do not print or
share `EMAIL_API_KEY`.

---

## 10. Updating the app later

1. Pull or commit code changes.
2. Push to GitHub.
3. Render redeploys automatically if `autoDeploy: true` is active.
4. If you add a new Alembic migration, commit it. The start command applies it safely.
5. Never run `db.create_all()` on Neon as a migration strategy.
6. Use Neon's backup/restore tools for PostgreSQL backups.

---

## 11. Remaining limitations

- Render free services sleep; the first request after sleep can be slow.
- Neon free-plan limits may change; check the Neon dashboard. No paid action is required.
- SkillForge AI generation stays disabled unless you configure an HTTPS-compatible AI
  provider. The built-in 525-question sample bank works without AI.
- Password reset requires a configured HTTPS email API on Render; otherwise requests
  fail safely without logging or displaying links.
