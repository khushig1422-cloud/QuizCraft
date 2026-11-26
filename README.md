# QuizCraft

A modern, professional online quiz and classroom management platform built with
**Python, Flask, SQLAlchemy and SQLite**. It has three separate roles —
**Student, Teacher and Admin** — each with its own dashboard and permissions.

> **Current status: Phase 6 complete plus SkillForge and password recovery.**
> Students and teachers can sign up, all three roles have secure logins, teachers
> require administrator approval, and role-based access is enforced on the server.
> Approved teachers create classrooms, invitation codes, quizzes and four-option
> multiple-choice questions. Students join classrooms, take quizzes, review every
> scored attempt, climb the accuracy leaderboard and update their own profile.
> Every student can also use **SkillForge**, an independent-practice area for
> Physics, Chemistry, Mathematics and programming (DSA, Python, C++, Java) that
> works with or without a classroom. Student and teacher logins now include a
> secure **Forgot Password** flow with hashed, single-use, expiring reset links.
> Teacher analytics and reports are next.

---

## 1. What works right now

| Area | Status |
|---|---|
| Flask application factory | ✅ |
| Configuration from `.env` (no hardcoded secrets) | ✅ |
| SQLAlchemy + SQLite connection | ✅ |
| Flask-Login, Flask-WTF/CSRF, Flask-Migrate installed | ✅ |
| Responsive dark-purple design | ✅ |
| Home, About, Features, Contact pages | ✅ |
| Contact form with server-side validation + CSRF | ✅ |
| Friendly 400 / 403 / 404 / 405 / 500 pages | ✅ |
| Student signup + login (hashed passwords) | ✅ |
| Teacher signup with pending-approval workflow | ✅ |
| Separate student / teacher / administrator logins | ✅ |
| Admin-only teacher approval and rejection | ✅ |
| Role-based access enforced on the server | ✅ |
| Secure POST-only logout with CSRF protection | ✅ |
| Secure `create-admin` terminal command | ✅ |
| Automated public and authentication tests | ✅ |
| Student / Teacher / Admin dashboards | ✅ |
| Teacher creates classrooms with unique joining codes | ✅ |
| Public invitation pages and student joining | ✅ |
| Teacher creates quizzes inside their own classrooms | ✅ |
| Four-option MCQ questions with one correct answer | ✅ |
| Teacher ownership checks on every classroom/quiz/question | ✅ |
| Student dashboard with live stats and working action cards | ✅ |
| Students join classrooms by code from the dashboard | ✅ |
| Students browse quizzes from their joined classrooms | ✅ |
| Quiz taking with required answers, scoring and saved attempts | ✅ |
| Answer review for every submitted attempt | ✅ |
| Student quiz history and result pages | ✅ |
| Student leaderboard ranked by accuracy | ✅ |
| Student profile editing and password change | ✅ |
| SkillForge independent practice (no classroom required) | ✅ |
| Physics, Chemistry and Mathematics levels + topic filters | ✅ |
| DSA, Python, C++ and Java practice levels | ✅ |
| Automatic scoring, explanations and saved SkillForge history | ✅ |
| Daily practice, streaks, subject and level performance | ✅ |
| Separate storage from classroom quizzes and leaderboards | ✅ |
| Labelled sample question bank (525 questions, 15 per subject/level) | ✅ |
| 15-question practice sessions with progress and question navigation | ✅ |
| AI batch generation + daily-refresh `skillforge-refresh` command | ✅ (provider key required) |
| Forgot Password for students and teachers | ✅ |
| Hashed, single-use, expiring reset tokens | ✅ |
| Email delivery via environment-variable SMTP settings | ✅ (optional) |
| Teacher analytics, reports and exports | ⏳ Phase 7 |

---

## 2. Requirements

- Windows, macOS or Linux
- Python 3.11 or newer (this project was built with **Python 3.14.6**)
- A modern browser (Chrome, Edge, Firefox, Safari)
- VS Code (recommended)

---

## 3. First-time setup

Open a terminal in the project folder and run these commands **one at a time**.

### Step 1 — Create the virtual environment

```powershell
python -m venv .venv
```

A virtual environment is a private copy of Python for this project. Packages
installed inside it never affect the rest of your computer.

### Step 2 — Activate it

```powershell
.\.venv\Scripts\Activate.ps1
```

Your prompt should now start with `(.venv)`.

If PowerShell blocks the script with an execution-policy error, run this once
(this only affects your own Windows account):

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### Step 3 — Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 4 — Create your secrets file

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace the `SECRET_KEY` value with a long random string.
Generate one with:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Never share or commit `.env`.

### Step 5 — Create the database tables

The project ships with Flask-Migrate migrations. Apply them with:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
```

If you prefer a quick setup without migrations, this creates any missing tables
without deleting existing data:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py init-db
```

### Step 6 — Create the first administrator

There is **no public admin signup**. Create the administrator from the terminal:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py create-admin
```

You will be prompted for a name, email and password (minimum 8 characters). The
password is hidden while you type and is stored only as a secure hash.

### Step 7 — Run the website

```powershell
python run.py
```

Open **http://127.0.0.1:5000** in your browser.

Press `Ctrl + C` in the terminal to stop the server.

---

## 4. Everyday commands

| Task | Command |
|---|---|
| Activate the environment | `.\.venv\Scripts\Activate.ps1` |
| Run the website | `python run.py` |
| Run the tests | `python -m pytest -q` |
| Apply database migrations | `.\.venv\Scripts\python.exe -m flask --app run.py db upgrade` |
| Create an admin account | `.\.venv\Scripts\python.exe -m flask --app run.py create-admin` |
| Seed SkillForge sample questions | `.\.venv\Scripts\python.exe -m flask --app run.py skillforge-seed` |
| Generate fresh AI questions (needs a key) | `.\.venv\Scripts\python.exe -m flask --app run.py skillforge-refresh` |
| Create missing tables (fallback) | `.\.venv\Scripts\python.exe -m flask --app run.py init-db` |
| Install a new package | `python -m pip install package-name` |
| Update `requirements.txt` | `python -m pip freeze > requirements.txt` |

> Without activating the environment you can always use the full path:
> `.\.venv\Scripts\python.exe run.py`

---

## 5. Project structure

```
QuizCraft/
├── .venv/                     # private Python environment (not committed)
├── .env                       # real secrets (not committed)
├── .env.example               # template for .env
├── .gitignore
├── config.py                  # development / testing / production settings
├── requirements.txt
├── run.py                     # starts the development server
├── instance/
│   └── quizcraft.db           # SQLite database (created automatically)
├── app/
│   ├── __init__.py            # create_app() — the application factory
│   ├── extensions.py          # db, login_manager, csrf, migrate
│   ├── commands.py            # create-admin, init-db CLI commands
│   ├── models/
│   │   ├── base.py            # timestamps and shared helpers
│   │   ├── user.py            # User, StudentProfile, TeacherProfile
│   │   ├── classroom.py       # Classroom, ClassroomMember, code generator
│   │   ├── quiz.py            # Quiz, Question, QuestionOption, QuizAttempt, QuizAnswer
│   │   ├── skillforge.py      # SkillForgeQuestion, SkillForgeAttempt, SkillForgeAnswer
│   │   └── password_reset.py  # PasswordResetToken (hashed reset links)
│   ├── auth/
│   │   ├── routes.py          # signup, login, logout, forgot/reset password
│   │   ├── forms.py           # validation for auth and reset forms
│   │   ├── password_reset.py  # token hashing, expiry, SMTP/log delivery
│   │   └── decorators.py      # role_required server-side guard
│   ├── skillforge/
│   │   ├── catalog.py         # data-driven areas, subjects, levels and topics
│   │   ├── sample_data.py     # 70 labelled sample MCQs (2 per level)
│   │   ├── service.py         # seeding, selection, scoring, history, streaks
│   │   ├── ai.py              # OpenAI-compatible provider + refresh validation
│   │   └── routes.py          # practice, daily, history, result, progress
│   ├── student/
│   │   ├── routes.py          # dashboard, join, quizzes, attempts, history, leaderboard, profile
│   │   ├── forms.py           # join-classroom and profile validation
│   │   └── helpers.py         # ownership-safe student queries
│   ├── teacher/
│   │   ├── routes.py          # /teacher/dashboard statistics
│   │   ├── classrooms.py      # classroom list/create/detail
│   │   ├── quizzes.py         # quiz list/create/detail + questions
│   │   ├── forms.py           # classroom, quiz and question forms
│   │   └── helpers.py         # unique codes + ownership-safe lookups
│   ├── admin/routes.py        # admin dashboard + teacher approval
│   ├── public/
│   │   ├── __init__.py
│   │   ├── routes.py          # /, /about, /features, /contact, /join/<code>
│   │   └── forms.py           # contact form + validation
│   ├── templates/
│   │   ├── base.html          # shared layout: navbar, footer, flash messages
│   │   ├── auth/              # login, signup, forgot/reset password pages
│   │   ├── student/           # dashboard, join, quizzes, attempts, history, leaderboard, profile
│   │   ├── skillforge/        # practice, daily, history, result, progress pages
│   │   ├── teacher/           # dashboard, classrooms, quizzes, questions
│   │   ├── admin/             # admin dashboard + teacher management
│   │   ├── public/            # home, about, features, contact, invitation
│   │   └── errors/            # 400, 403, 404, 405, 500
│   └── static/
│       ├── css/style.css      # full dark-purple responsive theme
│       ├── js/main.js         # menu, effects, reveal animations, copy links
│       └── images/favicon.svg
├── migrations/                # Alembic database migrations
└── tests/
    ├── conftest.py
    ├── test_public.py
    ├── test_auth.py
    ├── test_teacher_features.py
    ├── test_student_features.py
    ├── test_skillforge.py
    └── test_password_reset.py
```

Upcoming folders (created as each phase begins): `services/`, `utils/`.

---

## 6. How the app is put together

1. `run.py` calls `create_app()` from `app/__init__.py`.
2. `create_app()` loads a config class from `config.py` (which reads `.env`).
3. It attaches the extensions from `extensions.py`.
4. It registers blueprints: `public`, `auth`, `student`, `skillforge`, `teacher`, `admin`.
5. It registers the `create-admin`, `init-db`, `skillforge-seed` and `skillforge-refresh` terminal commands.
6. It registers friendly error pages and template globals.
6. Flask serves HTML templates from `app/templates` and assets from `app/static`.

Permissions and grading will always be enforced **inside Flask**, never only in
JavaScript.

---

## 7. Security already in place

- Secrets kept in `.env`, excluded from Git.
- Passwords hashed with Werkzeug's salted hashing; plain-text passwords are never stored.
- Every form uses a CSRF token; requests without one are rejected with 400.
- Server-side validation for all submitted data, including case-insensitive email uniqueness.
- HttpOnly, SameSite session cookies.
- Secure cookies automatically enabled in production config.
- Role checks run inside Flask via the reusable `role_required` decorator.
- Pending and rejected teachers are blocked at login **and** on every teacher route.
- Logout is POST-only with CSRF, and the session is cleared on login and logout.
- Administrator accounts can only be created with the `create-admin` terminal command.
- After login, only safe internal `next` URLs are followed.
- SkillForge practice attempts live in their own tables and never appear in
  classroom quiz history or the classroom leaderboard.
- SkillForge submissions are re-checked against the database; answer keys are
  never trusted from the browser.
- Password reset tokens are random, stored only as SHA-256 hashes, expire after
  a configurable time, work once, and invalidate any earlier unused link.
- Forgot-password responses are identical for registered and unknown emails, so
  the page never reveals whether an account exists.
- Reset links are never rendered in the browser or written to logs; if email is
  not configured, delivery fails safely.
- AI provider keys and SMTP credentials are read from environment variables and
  are never hardcoded or committed.

---

## 8. Testing the authentication flows

Start the server, then follow these steps in a browser.

### Student

1. Open `http://127.0.0.1:5000/signup/student`.
2. Enter a name, email and password (at least 8 characters).
3. You are logged in automatically and taken to the **Student Dashboard**.
4. Try opening `/teacher/dashboard` or `/admin/dashboard`. You should see a
   friendly **403 Access denied** page.
5. Use the **Log out** button in the navbar.

### Teacher

1. Open `http://127.0.0.1:5000/signup/teacher` and submit an application.
2. The account is created with **Pending approval** status.
3. Try to log in at `/login/teacher`. Login is blocked with a clear pending message.
4. Log in as the administrator (see below) and open **Teachers**.
5. Click **Approve** on the pending application.
6. Log out, then log in as the teacher at `/login/teacher`. The **Teacher
   Dashboard** opens. Teacher accounts cannot open student or admin pages.

Rejected applications receive the same clear blocking message at login.

### Teacher workspace: classrooms, quizzes and questions

1. Log in as an approved teacher and open the **Teacher Dashboard**.
2. Click **Create classroom**. Enter a name (subject, grade and description are
   optional) and save. A unique 8-character joining code is generated for you.
3. The classroom page shows the code and a ready-to-share invitation link such as
   `/join/ABCD2345`. Use **Copy link** to copy it.
4. Open the link in a private window as a **student** account to see the invite
   page. Click **Join** and the classroom appears on the student dashboard.
5. Back as the teacher, click **Create quiz**, choose the classroom, and save.
6. On the quiz page click **Add question**. Fill the question, all four options
   (A–D), and choose the correct answer. The saved question is shown with the
   correct option highlighted.
7. Every teacher page filters data by your teacher account. Opening another
   teacher's classroom or quiz returns a **404**, and students receive **403** on
   teacher routes.

### Student workspace: quizzes, history, leaderboard and profile

1. Log in as a student. The **Student Dashboard** shows live counts, joined
   classrooms, recent quizzes and recent results from SQLite.
2. Click each action card and check the destination:
   - **Join classroom** → `/student/join`
   - **View quizzes** / **Start quiz** → `/student/quizzes`
   - **Quiz history** → `/student/history`
   - **Leaderboard** → `/student/leaderboard`
   - **Profile** → `/student/profile`
3. On **Join classroom**, enter a code shared by a teacher and submit. The
   classroom appears on the dashboard (joining the same classroom twice is
   rejected with a clear message).
4. On **Your quizzes**, open a quiz and click **Start quiz**. Choose one answer
   for every question, then click **Submit quiz**. The result page shows the
   score, percentage and an answer review.
5. Open **Quiz history** to see every attempt, then click **View result** to
   reopen an attempt. Students can only open their own attempts.
6. Open **Leaderboard** to see students ranked by accuracy, then by correct
   answers.
7. Open **Profile**, change your school or grade and click **Save profile**.
   Changing a password requires the current password.

### SkillForge independent practice

1. Log in as **any** student — joined classrooms are **not** required. The
   Student Dashboard always shows two hubs: **My Classrooms** and
   **SkillForge Practice**.
2. Click **Open SkillForge** (or the **SkillForge** tab).
3. Choose a subject:
   - Physics / Chemistry — Class 10, Class 11, Class 12, Level Up
   - Mathematics — Class 10, Class 11, Class 12, Maths 2, Discrete
     Mathematics, Maths 3, Basic Mathematics (no Level Up)
   - DSA / Python / C++ / Java — Basic, Average, Hard, Level Up, Problem Solving
4. Pick a level. You can optionally filter by a topic. Every session contains
   **15 questions** (never fewer than **10**); a topic with too few matching
   questions is topped up from the same subject and level only, and the page
   explains that. Use **Previous**, **Next question** or the numbered jump
   buttons to move through the set; the page shows progress such as
   **Question 1 of 15**, tracks how many you have answered, and submits all 15
   answers for scoring.
5. The result page shows your score, the correct answer and an explanation for
   every question. The attempt is saved under **SkillForge → History**.
6. Open **Progress** for subject-wise accuracy, level breakdown and your daily
   streak. **Daily practice** builds a mixed set from the whole bank.
7. Confirm separation: submit a SkillForge attempt, then open **Quiz history**
   and **Leaderboard** — the classroom numbers do not change.

#### Sample questions vs AI generation

SkillForge ships with **525 clearly labelled sample questions** — 15 for every
one of the 35 subject/level pairs — so every practice session is complete
without any external service. These are intentionally labelled `sample`; they
are not presented as AI output. Existing AI-created questions are never deleted,
and the additive seed only adds missing sample rows.

To generate new questions with an OpenAI-compatible provider, add these values
to `.env` (or your server environment) and restart:

```dotenv
SKILLFORGE_AI_PROVIDER=openai
SKILLFORGE_AI_API_KEY=your-provider-key
SKILLFORGE_AI_MODEL=gpt-4o-mini
# Optional for another OpenAI-compatible endpoint:
# SKILLFORGE_AI_BASE_URL=https://api.openai.com/v1
```

Then run:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py skillforge-refresh
# Optional: limit the refresh to one subject/level and request 15 questions
.\.venv\Scripts\python.exe -m flask --app run.py skillforge-refresh --subject python --level basic --count 15
```

The default batch is **15 questions per subject/level pair**. A generated batch
is validated as a whole before anything is stored: every question needs four
distinct options, an answer key from A–D, and a non-empty explanation. If the
provider returns fewer than 15 valid unique questions, the entire batch is
rejected rather than saved partially. Prompts are fingerprinted so duplicates
are skipped. A pair that already received AI questions today is skipped on later
runs; pass `--force` to refresh it again. If no provider is configured, the
command explains exactly which variables are missing and keeps the sample bank
intact — it never pretends that AI generation happened.
`SKILLFORGE_DAILY_REFRESH_ENABLED=1` is available for a scheduler that calls the
same command daily.

### Forgot password (students and teachers)

1. Open `/login/student` or `/login/teacher` and click **Forgot password?**
   below the password field.
2. Enter the account email. The same confirmation message is shown for known
   and unknown addresses.
3. With email configured, the reset link is emailed. Without email configuration,
   no link is shown or logged; configure an email provider before relying on
   password reset.
4. Open the link, choose a new password twice and save. The link expires after
   `PASSWORD_RESET_TOKEN_TTL_MINUTES` (default 60), works only once, and
   invalidates older unused links.
5. Log in with the new password. Passwords are still stored with the existing
   Werkzeug salted hashing.

Optional email configuration (all values from the environment). On Render, use the
HTTPS API because SMTP ports are blocked. Locally, SMTP still works:

```dotenv
PASSWORD_RESET_TOKEN_TTL_MINUTES=60

# Render / HTTPS email API (recommended for public hosting)
EMAIL_API_PROVIDER=resend
EMAIL_API_KEY=your-api-key
MAIL_DEFAULT_SENDER=no-reply@your-verified-domain
EMAIL_API_URL=https://api.resend.com/emails
EMAIL_API_TIMEOUT_SECONDS=30

# Or, for local development / hosts that allow SMTP:
# MAIL_SERVER=smtp.example.com
# MAIL_PORT=587
# MAIL_USERNAME=your-smtp-username
# MAIL_PASSWORD=your-smtp-password
# MAIL_USE_TLS=1
# MAIL_USE_SSL=0
```

See **[RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md)** for the complete Render + Neon
setup and the exact environment variables.

### Administrator

1. Create the account once from the project terminal:

   ```powershell
   .\.venv\Scripts\python.exe -m flask --app run.py create-admin
   ```

2. Log in at `http://127.0.0.1:5000/login/admin`.
3. The admin dashboard shows user counts and pending teacher applications.
4. Open **Teachers** to approve or reject applications. A rejection reason is
   optional and is shown to the administrator later.
5. Only an administrator can open `/admin/...` routes.

### Automated tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

All 92 public, authentication, teacher-workspace, student-workspace, SkillForge
and password-reset tests should pass. The suite covers full 15-question sessions
for Physics Class 11, Chemistry Class 12, Discrete Mathematics, Python Basic and
DSA Problem Solving, plus scoring, saved history, subject/level isolation,
topic top-up, and all-or-nothing AI batch validation. It uses an in-memory
database and never touches `instance/quizcraft.db`.

---

## 9. Troubleshooting

**`Activate.ps1 cannot be loaded`**
Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once.

**`ModuleNotFoundError: No module named 'flask'`**
The virtual environment is not active. Run `.\.venv\Scripts\Activate.ps1`, or use
`.\.venv\Scripts\python.exe run.py`.

**`Address already in use` / port 5000 busy**
Another process is using the port. Stop the other server, or change the port in
`run.py`.

**Database file looks empty**
Run `.\.venv\Scripts\python.exe -m flask --app run.py db upgrade` to create the
tables, then `create-admin` to add your first administrator.

**SkillForge shows no questions**
Run `.\.venv\Scripts\python.exe -m flask --app run.py skillforge-seed` to insert
the labelled sample bank. Opening SkillForge also seeds it automatically.

**SkillForge shows fewer than 15 questions**
SkillForge tops up missing sample rows automatically before building a session.
If a level still has fewer than 10 active questions, the page refuses to start an
incomplete session and asks you to choose another level. Re-run
`skillforge-seed` and make sure no questions were manually deactivated.

**`skillforge-refresh` says AI is not configured**
That is expected until `SKILLFORGE_AI_PROVIDER`, `SKILLFORGE_AI_API_KEY` and
`SKILLFORGE_AI_MODEL` are set. The built-in sample bank remains available in the
meantime; no questions are fabricated.

**No reset email arrives**
Set the `EMAIL_API_*` variables on Render or `MAIL_*` variables for local/SMTP use,
then restart. Without a provider, reset requests fail safely and no link is logged.

**OneDrive locks or syncs slowly**
Pause OneDrive syncing while the development server is running. SQLite and
OneDrive can occasionally conflict over open files.

---

## 10. Roadmap

| Phase | Focus |
|---|---|
| 1 | Environment and dependencies — **done** |
| 2 | Flask foundation, theme and public pages — **done** |
| 3 | Authentication, roles, teacher approval — **done** |
| 4 | Student, teacher and admin dashboards — **done** |
| 5 | Classrooms, joining codes and invitation links — **done** |
| 6 | Question bank, quiz builder, attempts and answer review — **done** |
| 6b | SkillForge independent practice and password recovery — **done** |
| 7 | Teacher analytics, reports and exports |
| 8 | Achievements and daily challenge; student profiles — **profiles done** |
| 9 | Automated tests and security review |
| 10 | UI polish, documentation and deployment prep |

---

## 11. License

This project is for educational use. Add a license before publishing it publicly.

---

## 12. Deployment

QuizCraft supports two production paths:

- **[RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md)** — Render Web Service + Neon PostgreSQL,
  including the safe SQLite-to-PostgreSQL data migration and HTTPS email API setup.
- **[DEPLOYMENT.md](DEPLOYMENT.md)** — PythonAnywhere free plan with persistent SQLite,
  including WSGI/static configuration, Gmail SMTP, HTTPS and mobile testing.

Choose one path. Do not upload the local SQLite database to Render; migrate a verified
copy into Neon using `scripts/migrate_sqlite_to_postgres.py`.

Production entry point and checks:

```powershell
# Local test suite
.\.venv\Scripts\python.exe -m pytest -q

# Consistent SQLite backup (writes instance\backups\)
.\.venv\Scripts\python.exe scripts\backup_database.py

# Verify a deployed site (read-only GET requests)
.\.venv\Scripts\python.exe scripts\smoke_test_site.py https://YOUR-SITE
```

Production behaviour: `APP_ENV=production` refuses to start with a default `SECRET_KEY`,
uses HTTPS-only cookies, trusts one proxy hop (`ProxyFix`) for correct `https://` links,
adds baseline security headers, and exposes `/healthz` for a database health check. The
database location can be overridden with `DATABASE_URL`; the default is the persistent
file `instance/quizcraft.db`.
