# QuizCraft — Deployment Guide (beginner friendly)

This guide turns QuizCraft into a public website with **HTTPS** and **keeps all your
existing data** (users, classrooms, quizzes, questions, results, SkillForge questions
and attempts).

Nothing here deletes or resets your local database.

> This guide is for the SQLite deployment on PythonAnywhere. For Render with
> Neon PostgreSQL, use **[RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md)** instead.
> Render's filesystem is ephemeral, so the SQLite file must not be treated as the
> production database there.

---

## 1. What was already prepared

| Change | File | Why |
|---|---|---|
| Production WSGI entry point | `wsgi.py` | Production servers must not use `flask run`. |
| Gunicorn process command | `Procfile` | Used by Render/Railway/Heroku-style hosts. |
| `gunicorn==23.0.0` | `requirements.txt` | Production web server. |
| `DATABASE_URL` support + `postgres://` fix | `config.py` | Lets the host provide a database without editing code. |
| Absolute SQLite path | `config.py` | The database file is found no matter which folder the server starts in. |
| Production flag, HTTPS scheme, secure cookies | `config.py` | `SESSION_COOKIE_SECURE` so login cookies are HTTPS-only. |
| Refuses to start with a default/empty `SECRET_KEY` | `app/__init__.py` | Prevents forged login sessions on a public site. |
| `ProxyFix` + security headers + HSTS | `app/__init__.py` | Correct `https://` links behind the host's proxy. |
| `/healthz` health check | `app/public/routes.py` | Confirms the site **and** database are alive. |
| Backup helper | `scripts/backup_database.py` | Consistent copy of the SQLite file while the site runs. |
| Post-deploy checker | `scripts/smoke_test_site.py` | Tests the live URL from the command line. |

Local test suite: **92 tests passing** after these changes.

---

## 2. Which host should you use?

**Recommended: PythonAnywhere — Beginner (free) plan.**

Why:

- It is made for Python/Flask and has a beginner-friendly web tab (no Docker, no YAML).
- Your site gets free HTTPS at `https://YOURNAME.pythonanywhere.com` — a shareable URL.
- The free plan has a **real, persistent disk**, so the SQLite database survives restarts
  and redeploys. No database migration is needed, and **all your data stays as-is**.
- Free web apps do **not** sleep after inactivity (unlike Render's free tier).
- Free accounts may send mail through **Gmail's SMTP server** only, so Forgot Password
  can work on the free plan with a Gmail App Password.

Free-plan limits you should know:

| Limit | Value | Effect on QuizCraft |
|---|---|---|
| Web apps | 1 | Fine — you need one site. |
| Disk | 512 MB | Your database is ~0.5 MB. Fine. |
| CPU | 100 CPU-seconds/day | Fine for a demo and a class of users; heavy traffic would exhaust it. |
| Outbound internet | Allowlist (HTTP/HTTPS) + **only Gmail SMTP** | SkillForge AI generation needs an allowlisted API; AI is optional and off by default. |
| SSH / scheduled tasks | Not included | Backups are run manually (one command). |
| Web app lifetime | Must click **"Run until 3 months from today"** | The site stops after 3 months unless you extend it. Put a reminder in your calendar. |
| Custom domain | Paid feature | You get `YOURNAME.pythonanywhere.com` free. |

### Alternatives (not recommended for this project's free/first deployment)

- **Render free** — HTTPS is free, but the filesystem is **ephemeral**: a SQLite file is
  wiped on every redeploy/restart. Free Render Postgres **expires after 30 days**, and
  free services **block SMTP ports 25/465/587**. You would need an external database
  (e.g. Neon free Postgres) plus a data migration script. More moving parts, more risk
  of losing marks if something expires during your demo.
- **Railway / Fly.io / Vercel** — no persistent free disk or not designed for Flask +
  SQLite; paid or credit-card required.
- **PythonAnywhere paid ($10/month)** — removes the allowlist and CPU cap. Only needed if
  you later want AI question generation or non-Gmail email. Do not buy it without deciding
  you need it.

> If you ever move to a host with no persistent disk, the safest database change is
> **PostgreSQL** (e.g. Neon free) with a one-time export/import of your SQLite data.
> Do **not** run `db.create_all()` on a fresh database and assume data "comes back".
> A migration is a separate, backed-up operation — ask before doing it.

---

## 3. Before you start (5 minutes)

1. Make a backup on your PC (already done, but do it again before uploading):

   ```powershell
   .\.venv\Scripts\python.exe scripts\backup_database.py
   ```

   This writes `instance\backups\quizcraft-YYYYMMDD-HHMMSS.db`.

2. Keep `instance\quizcraft.db` handy — you will upload this exact file to the host.
3. Never upload `.env`. It contains your local secrets. The guide creates a **new** `.env`
   on the server with a **new** `SECRET_KEY`.

---

## 4. Part A — Create the hosting account (your action)

1. Go to <https://www.pythonanywhere.com/registration/register/beginner/>.
2. Choose the **free "Beginner"** plan (no card).
3. Pick a username — this becomes your URL: `https://USERNAME.pythonanywhere.com`.
   Choose something presentable (e.g. `quizcraft-yourname`).
4. Verify your email address.

Then tell me the username and that you have logged in. **Do not send your password.**
If you prefer to do the steps yourself, follow Parts B–I below; otherwise I can walk you
through them live.

---

## 5. Part B — Upload the code

1. Download the deployment ZIP I created: `QuizCraft-deploy.zip`
   (it contains the project **without** `.env`, `.venv`, databases, caches or backups).
2. On PythonAnywhere open **Files** → **Upload a file** → upload the ZIP to your home
   folder (`/home/USERNAME/`).
3. Open **Consoles** → **Bash** and run:

   ```bash
   cd ~
   unzip -q QuizCraft-deploy.zip -d QuizCraft
   ls QuizCraft
   ```

   Expected: `app  config.py  migrations  requirements.txt  scripts  wsgi.py  ...`

If `unzip` is missing, use:

```bash
python3 -c "import zipfile; zipfile.ZipFile('QuizCraft-deploy.zip').extractall('QuizCraft')"
```

---

## 6. Part C — Create a virtual environment and install packages

In the same Bash console:

```bash
cd ~/QuizCraft
python3.13 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

If `python3.13` is not found, run `ls /usr/bin/python3*` and use the newest
`python3.12` / `python3.13` shown.

---

## 7. Part D — Create the server `.env` (secrets)

In the Bash console:

```bash
cd ~/QuizCraft
python -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))" > .env
cat >> .env <<'EOF'
APP_ENV=production
FLASK_DEBUG=0
DATABASE_URL=sqlite:////home/USERNAME/QuizCraft/instance/quizcraft.db
PASSWORD_RESET_TOKEN_TTL_MINUTES=60
EOF
chmod 600 .env
```

Replace `USERNAME` with your PythonAnywhere username. Notes:

- **Four slashes** after `sqlite:` are correct for an absolute Linux path.
- `SECRET_KEY` is generated on the server and printed **only into `.env`** — never paste
  it into chat, a screenshot, or GitHub.
- Leave the SkillForge AI variables out. AI generation stays disabled and SkillForge uses
  the built-in 525 sample questions.

Verify (this prints only the key names, not values):

```bash
cut -d= -f1 .env
```

---

## 8. Part E — Create the web app

1. Open the **Web** tab → **Add a new web app**.
2. Click **Next** (accept the free `USERNAME.pythonanywhere.com` domain).
3. Choose **Manual configuration** (not "Flask" — this gives correct control).
4. Choose **Python 3.13** (or the newest offered).
5. On the web app page, set:

   | Field | Value |
   |---|---|
   | Source code | `/home/USERNAME/QuizCraft` |
   | Working directory | `/home/USERNAME/QuizCraft` |
   | Virtualenv | `/home/USERNAME/QuizCraft/.venv` |

6. Click the **WSGI configuration file** link and replace the whole file with:

   ```python
   import sys

   path = "/home/USERNAME/QuizCraft"
   if path not in sys.path:
       sys.path.insert(0, path)

   from wsgi import application  # noqa: F401
   ```

   (Replace `USERNAME`.)

7. Under **Static files**, add:

   | URL | Directory |
   |---|---|
   | `/static/` | `/home/USERNAME/QuizCraft/app/static` |

8. Under **Force HTTPS**, choose **Enabled** (redirect HTTP → HTTPS).
9. Click the big green **Reload** button.

Open `https://USERNAME.pythonanywhere.com` — the QuizCraft home page should load with
CSS and images. If you see a PythonAnywhere welcome page instead, the Source code path or
WSGI file is wrong.

---

## 9. Part F — Upload your real database (preserving all data)

Do this **after** the site loads at least once (so `instance/` exists).

1. On your PC, confirm your backup:

   ```powershell
   Get-ChildItem instance\backups | Sort-Object LastWriteTime -Descending | Select-Object -First 3
   ```

2. In PythonAnywhere: **Files** → open `QuizCraft/instance/`.
3. **Upload a file** → choose `C:\Users\LOQ\OneDrive\Desktop\QuizCraft\instance\quizcraft.db`.
4. Confirm the overwrite prompt if one appears.
5. In the Bash console, verify the exact counts:

   ```bash
   cd ~/QuizCraft
   source .venv/bin/activate
   python - <<'PY'
   from app import create_app
   from app.extensions import db
   from sqlalchemy import text
   app = create_app()
   with app.app_context():
       for t in ["users", "classrooms", "quizzes", "questions",
                 "skillforge_questions", "skillforge_attempts"]:
           print(t, db.session.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar())
   PY
   ```

   Expected (matches your local database):
   `users 4`, `classrooms 1`, `quizzes 1`, `questions 10`,
   `skillforge_questions 525`, `skillforge_attempts 5`.

6. Confirm the schema is current (should print `a1c7e3f92b64 (head)` and do nothing):

   ```bash
   flask --app wsgi db upgrade
   ```

7. Click **Reload** on the Web tab.

> If a count is lower than expected, stop and re-upload the backup. Do not run
> `flask db downgrade` or delete tables on the server.

---

## 10. Part G — Make Forgot Password work (Gmail App Password)

Your app already sends reset mail over SMTP. PythonAnywhere free allows SMTP **only to
Gmail**. This is free and takes ~5 minutes.

1. Use (or create) a Gmail account, e.g. `quizcraft.mail@gmail.com`.
2. Turn on **2-Step Verification**: <https://myaccount.google.com/security>.
3. Open <https://myaccount.google.com/apppasswords>, create an app password named
   `QuizCraft`, and copy the **16-character** code.
4. In the Bash console, add these lines to `.env` (replace the address and code):

   ```bash
   cat >> ~/QuizCraft/.env <<'EOF'
   MAIL_SERVER=smtp.gmail.com
   MAIL_PORT=587
   MAIL_USE_TLS=1
   MAIL_USE_SSL=0
   MAIL_USERNAME=quizcraft.mail@gmail.com
   MAIL_PASSWORD=the16charapppassword
   MAIL_DEFAULT_SENDER=quizcraft.mail@gmail.com
   EOF
   chmod 600 ~/QuizCraft/.env
   ```

5. Reload the web app, then use **Forgot password** with a real account email and confirm
   the message arrives (check Spam).

Notes:

- The App Password is a secret. Do not post it, screenshot it, or commit it.
- Gmail's free sending limit (~500 messages/day) is far above a college project's needs.
- If Gmail App Passwords are unavailable for your account, alternatives are: a Brevo
  HTTPS email API (requires asking PythonAnywhere to allowlist `api.brevo.com`, 1–2
  business days), or temporarily leaving password reset unavailable. Tell me which you
  prefer rather than buying anything.

Until mail is configured, password-reset requests fail safely: no reset link is
written to the server log (`Web` tab → error/log file) or shown in the browser.

---

## 11. Part H — Test the live site (desktop + mobile)

From your PC, run the checker (it only performs GET requests):

```powershell
.\.venv\Scripts\python.exe scripts\smoke_test_site.py https://USERNAME.pythonanywhere.com
```

It checks the home page, public pages, all login/signup pages, Forgot Password and
`/healthz`, and prints the HTTP status for each.

Then test by hand:

- [ ] Home page loads over **https** with styling and images.
- [ ] **Desktop browser**: open the site, log in as **Admin**.
- [ ] Admin can see users, classrooms, quizzes, results.
- [ ] Log in as **Teacher**: create/edit a quiz, publish it, view results.
- [ ] Log in as **Student**: join a classroom by code, take a classroom quiz, see the score.
- [ ] **SkillForge**: start a session, answer all 15 questions, finish, see history.
- [ ] **Forgot Password**: request a reset for a test account, receive the email, set a new
      password, log in with it.
- [ ] **Mobile**: open the same URL on your phone over mobile data (not Wi-Fi), check
      layout, menu, login and one quiz.
- [ ] `/healthz` returns `{"status":"ok"}`.
- [ ] Browser padlock shows a valid certificate (no warning).

---

## 12. Updating the website later (exact steps)

Whenever you change the code on your PC:

1. Run the tests locally:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest -q
   ```

2. Back up the **live** database first (in a PythonAnywhere Bash console):

   ```bash
   cd ~/QuizCraft && source .venv/bin/activate
   python scripts/backup_database.py
   ```

3. Upload only the changed files: **Files** tab → open the matching folder →
   **Upload**. (Or upload a fresh ZIP and unzip over the top; that leaves `.env` and
   `instance/` untouched.)
4. If database models changed, apply migrations:

   ```bash
   cd ~/QuizCraft && source .venv/bin/activate
   flask --app wsgi db upgrade
   ```

5. If `requirements.txt` changed, reinstall:

   ```bash
   cd ~/QuizCraft && source .venv/bin/activate && pip install -r requirements.txt
   ```

6. **Web** tab → **Reload**.
7. Re-run `scripts/smoke_test_site.py` and spot-check the changed feature.

Never edit `.env` through a public computer, and never upload your local `.env`.

---

## 13. Managing the deployed app

| Task | How |
|---|---|
| Restart after changes | **Web** tab → **Reload** |
| See errors | **Web** tab → link to the error log (`…error.log`) |
| See access traffic | **Web** tab → access log |
| Run commands | **Consoles** → **Bash** |
| Download a backup | Run `python scripts/backup_database.py`, then **Files** → `instance/backups/` → download |
| Keep the site alive | Every 3 months, Web tab → **Run until 3 months from today** |
| Change the secret key | Edit `.env` (`SECRET_KEY=...`), reload — this logs everyone out |
| Check database health | Visit `/healthz` |
| Add a teacher/student | Use the site's own signup or the Admin area (no shell needed) |
| Extend storage | Delete old files/backups in **Files**; free quota is 512 MB |

Free accounts have no scheduled tasks, so put a monthly reminder to run the backup
command and download the file.

---

## 14. Security rules (please read)

- `.env` stays on the server with permissions `600`. It is never in the ZIP, never in
  Git, and never posted in chat.
- The database file (`instance/quizcraft.db`) is **not** served by the website. Only
  `/static/` is mapped. Still, treat it as private: it contains password hashes.
- `SECRET_KEY` must be long and random. The app now refuses to start in production with
  the default value.
- Production cookies are HTTPS-only. If you test locally with `APP_ENV=production` over
  plain HTTP, login will appear broken — that is expected; use the real HTTPS URL.
- No API keys are hardcoded. AI generation is off unless you add your own key.
- Do not buy a domain or a paid plan without deciding it is necessary. The free
  `pythonanywhere.com` URL is enough for a college demo.

---

## 15. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| PythonAnywhere welcome page | Wrong source path / WSGI file | Recheck Part E, step 6, then Reload |
| `RuntimeError: SECRET_KEY must be set...` | `.env` missing or `APP_ENV=production` with default key | Recreate `.env` (Part D) |
| `502` / `504` error | App crashed on import | Read the error log; usually a missing package → `pip install -r requirements.txt` |
| Page loads unstyled | Static mapping missing | Add `/static/` → `app/static` in the Web tab |
| Login silently fails | Testing over `http://` in production | Use the `https://` URL |
| Database empty after upload | Uploaded to the wrong folder | Upload to `/home/USERNAME/QuizCraft/instance/quizcraft.db` |
| `attempt to write a readonly database` | Wrong path/permissions on `instance/` | `chmod u+w ~/QuizCraft/instance ~/QuizCraft/instance/quizcraft.db` |
| Reset email never arrives | Mail not configured, or SMTP blocked | Configure Gmail App Password (Part G); check the error log |
| `403`/`Connection refused` calling an external API | Free-account allowlist | AI is optional; request an allowlist addition only if you need it |
| Site stopped after ~3 months | Free web app expiry | Web tab → **Run until 3 months from today** |

---

## 16. What I still need from you

1. Confirm **PythonAnywhere free** (recommended) or tell me your preferred host.
2. Create the account and send me the **username only** (never the password).
3. Choose the Forgot Password option: **Gmail App Password** (recommended, free),
   Brevo HTTPS API (needs allowlist approval), or leave password reset unavailable
   until an email provider is configured.

Once those are done I will upload, configure, run the checks above and send you the final
public URL plus the update/management summary.
