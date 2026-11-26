r"""Custom Flask CLI commands.

Usage (from the project folder):

    .\.venv\Scripts\python.exe -m flask --app run.py create-admin
    .\.venv\Scripts\python.exe -m flask --app run.py init-db
"""

import click
from email_validator import EmailNotValidError, validate_email
from flask.cli import with_appcontext
from sqlalchemy import func

from .extensions import db
from .models import AccountStatus, TeacherProfile, User, UserRole


def register_commands(app):
    @app.cli.command("create-admin")
    @click.option("--name", prompt="Full name")
    @click.option("--email", prompt="Email address")
    @click.option(
        "--password",
        prompt="Password (min 8 characters)",
        hide_input=True,
        confirmation_prompt=True,
    )
    @with_appcontext
    def create_admin(name, email, password):
        """Securely create the first administrator account."""
        name = (name or "").strip()
        if len(name) < 2:
            raise click.ClickException("Please provide a name of at least 2 characters.")

        try:
            email = validate_email(email, check_deliverability=False).normalized.lower()
        except EmailNotValidError as exc:
            raise click.ClickException(f"Invalid email address: {exc}") from exc

        if len(password) < 8:
            raise click.ClickException("The password must be at least 8 characters long.")

        existing = User.query.filter(func.lower(User.email) == email).first()
        if existing:
            raise click.ClickException(
                f"An account with {email} already exists ({existing.role})."
            )

        admin = User(
            name=name,
            email=email,
            role=UserRole.ADMIN,
            status=AccountStatus.ACTIVE,
        )
        admin.set_password(password)

        db.session.add(admin)
        db.session.commit()

        click.secho(f"Administrator created: {admin.email}", fg="green")
        click.echo("Log in at /login/admin")

    @app.cli.command("init-db")
    @with_appcontext
    def init_db():
        """Create any missing tables without deleting existing data."""
        db.create_all()
        click.secho("Database tables are ready.", fg="green")

    @app.cli.command("skillforge-seed")
    @with_appcontext
    def skillforge_seed():
        """Insert the built-in labelled SkillForge sample questions."""
        from .skillforge.service import seed_sample_questions

        result = seed_sample_questions()
        click.secho(
            "SkillForge sample bank ready: "
            f"{result['created']} added, {result['skipped']} already present.",
            fg="green",
        )

    @app.cli.command("skillforge-refresh")
    @click.option(
        "--subject",
        help="Only refresh one subject slug (for example physics or python).",
    )
    @click.option(
        "--level",
        help="Only refresh one level slug for the chosen subject.",
    )
    @click.option(
        "--count",
        default=15,
        show_default=True,
        type=click.IntRange(1, 30),
        help="Questions requested per subject/level pair (default 15).",
    )
    @click.option(
        "--force",
        is_flag=True,
        help="Refresh even if this pair already received AI questions today.",
    )
    @with_appcontext
    def skillforge_refresh(subject, level, count, force):
        """Generate fresh AI questions, or explain the required configuration.

        Safe to schedule daily: a pair is skipped when it already received AI
        questions today, existing prompts are fingerprinted so duplicates are
        never inserted, and a batch smaller than --count is rejected entirely.
        If the provider is not configured (or is temporarily unavailable), the
        labelled sample bank is kept intact.
        """
        from .skillforge.ai import AIProviderError, refresh_question_bank
        from .skillforge.service import seed_sample_questions

        try:
            report = refresh_question_bank(
                subject_slug=subject,
                level_slug=level,
                count=count,
                force=force,
            )
        except AIProviderError as exc:
            click.secho(str(exc), fg="yellow")
            seeded = seed_sample_questions()
            click.echo(
                "The built-in sample bank remains available: "
                f"{seeded['created']} added, {seeded['skipped']} already present."
            )
            click.echo(
                "Required .env values for AI generation: "
                "SKILLFORGE_AI_PROVIDER, SKILLFORGE_AI_API_KEY, "
                "SKILLFORGE_AI_MODEL (optional: SKILLFORGE_AI_BASE_URL)."
            )
            return

        click.secho(
            "SkillForge refresh complete: "
            f"{report['created']} generated, {report['duplicates']} duplicates "
            f"skipped, {report['rejected']} rejected, "
            f"{report['skipped']} pair(s) already refreshed today.",
            fg="green",
        )
        for message in report["errors"]:
            click.secho(f"  ! {message}", fg="yellow")
