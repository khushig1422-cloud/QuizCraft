"""Signup, login and logout routes."""

import logging
from urllib.parse import urlparse

from flask import (
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import (
    AccountStatus,
    StudentProfile,
    TeacherProfile,
    User,
    UserRole,
)
from ..models.base import utcnow
from . import bp
from .forms import (
    ForgotPasswordForm,
    LoginForm,
    ResetPasswordForm,
    StudentSignupForm,
    TeacherSignupForm,
)
from .password_reset import (
    consume_reset_token,
    create_reset_token,
    find_valid_token,
    send_reset_email,
)

logger = logging.getLogger(__name__)

DASHBOARD_ENDPOINTS = {
    UserRole.STUDENT: "student.dashboard",
    UserRole.TEACHER: "teacher.dashboard",
    UserRole.ADMIN: "admin.dashboard",
}

LOGIN_TEMPLATES = {
    UserRole.STUDENT: "auth/student_login.html",
    UserRole.TEACHER: "auth/teacher_login.html",
    UserRole.ADMIN: "auth/admin_login.html",
}


def _dashboard_url(role):
    endpoint = DASHBOARD_ENDPOINTS.get(role)
    return url_for(endpoint) if endpoint else url_for("public.home")


def _safe_next_url(target):
    """Only allow internal paths, never another website."""
    if not target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return None
    if not target.startswith("/") or target.startswith("//"):
        return None
    return target


# ----------------------------------------------------------------------
# Entry points that help people choose the right portal
# ----------------------------------------------------------------------
@bp.route("/login")
def login():
    if current_user.is_authenticated:
        return redirect(_dashboard_url(current_user.role))
    return render_template("auth/choose_login.html")


@bp.route("/signup")
def signup():
    if current_user.is_authenticated:
        return redirect(_dashboard_url(current_user.role))
    return render_template("auth/choose_signup.html")


# ----------------------------------------------------------------------
# Forgot / reset password (students and teachers)
# ----------------------------------------------------------------------
RESET_ROLES = {UserRole.STUDENT, UserRole.TEACHER}


def _reset_role(value):
    return value if value in RESET_ROLES else UserRole.STUDENT


def _reset_login_endpoint(user):
    if user.role == UserRole.TEACHER:
        return "auth.teacher_login"
    if user.role == UserRole.STUDENT:
        return "auth.student_login"
    return "auth.login"


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(_dashboard_url(current_user.role))

    role = _reset_role(request.args.get("role") or request.form.get("role"))
    form = ForgotPasswordForm()

    if form.validate_on_submit():
        email = (form.email.data or "").strip().lower()
        user = User.query.filter(
            func.lower(User.email) == email,
            User.role == role,
        ).first()

        if user is not None:
            raw_token, _token = create_reset_token(
                user, requested_ip=request.remote_addr
            )
            reset_url = url_for(
                "auth.reset_password", token=raw_token, _external=True
            )
            send_reset_email(user, reset_url)

        # The same message is shown whether or not the address is registered.
        flash(
            "If an account exists for that email address, a password reset "
            "link has been sent. Check your inbox and spam folder.",
            "info",
        )
        return redirect(url_for("auth.forgot_password", role=role))

    return render_template("auth/forgot_password.html", form=form, role=role)


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(_dashboard_url(current_user.role))

    reset_token = find_valid_token(token)
    if reset_token is None:
        return render_template(
            "auth/reset_password.html",
            form=None,
            invalid=True,
            role=UserRole.STUDENT,
        )

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user = reset_token.user
        consume_reset_token(reset_token, form.password.data)
        flash(
            "Your password has been reset. You can now log in with your new "
            "password.",
            "success",
        )
        return redirect(url_for(_reset_login_endpoint(user)))

    return render_template(
        "auth/reset_password.html",
        form=form,
        invalid=False,
        role=reset_token.user.role,
    )


# ----------------------------------------------------------------------
# Student signup & login
# ----------------------------------------------------------------------
@bp.route("/signup/student", methods=["GET", "POST"])
def student_signup():
    if current_user.is_authenticated:
        return redirect(_dashboard_url(current_user.role))

    form = StudentSignupForm()
    if form.validate_on_submit():
        user = User(
            name=form.name.data.strip(),
            email=form.email.data,
            role=UserRole.STUDENT,
            status=AccountStatus.ACTIVE,
        )
        user.set_password(form.password.data)
        user.student_profile = StudentProfile()

        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That email address is already registered.", "danger")
            return render_template("auth/student_signup.html", form=form)

        session.clear()
        login_user(user)
        user.last_login_at = utcnow()
        db.session.commit()

        flash(f"Welcome to QuizCraft, {user.name}! Your student account is ready.", "success")
        return redirect(url_for("student.dashboard"))

    return render_template("auth/student_signup.html", form=form)


@bp.route("/login/student", methods=["GET", "POST"])
def student_login():
    return _login(UserRole.STUDENT)


# ----------------------------------------------------------------------
# Teacher signup & login
# ----------------------------------------------------------------------
@bp.route("/signup/teacher", methods=["GET", "POST"])
def teacher_signup():
    if current_user.is_authenticated:
        return redirect(_dashboard_url(current_user.role))

    form = TeacherSignupForm()
    if form.validate_on_submit():
        user = User(
            name=form.name.data.strip(),
            email=form.email.data,
            role=UserRole.TEACHER,
            status=AccountStatus.PENDING,
        )
        user.set_password(form.password.data)
        user.teacher_profile = TeacherProfile(
            subject=(form.subject.data or "").strip() or None,
            school=(form.school.data or "").strip() or None,
        )

        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That email address is already registered.", "danger")
            return render_template("auth/teacher_signup.html", form=form)

        flash(
            "Your teacher application was received. An administrator must approve "
            "it before you can log in.",
            "success",
        )
        return redirect(url_for("auth.teacher_login"))

    return render_template("auth/teacher_signup.html", form=form)


@bp.route("/login/teacher", methods=["GET", "POST"])
def teacher_login():
    return _login(UserRole.TEACHER)


# ----------------------------------------------------------------------
# Admin login (no public admin signup exists)
# ----------------------------------------------------------------------
@bp.route("/login/admin", methods=["GET", "POST"])
def admin_login():
    return _login(UserRole.ADMIN)


# ----------------------------------------------------------------------
# Shared login logic
# ----------------------------------------------------------------------
def _log_login_outcome(outcome):
    """Record one category-only login outcome; never include user data."""
    logger.info("login_outcome=%s", outcome, extra={"login_outcome": outcome})


def _login(expected_role):
    if current_user.is_authenticated:
        return redirect(_dashboard_url(current_user.role))

    form = LoginForm()
    admin_exists = None
    if expected_role == UserRole.ADMIN:
        admin_exists = (
            db.session.query(User.id).filter(User.role == UserRole.ADMIN).first()
            is not None
        )

    if form.validate_on_submit():
        email = (form.email.data or "").strip().lower()
        user = User.query.filter(func.lower(User.email) == email).first()

        if user is None:
            _log_login_outcome("user_not_found")
            flash("Invalid email or password. Please try again.", "danger")
        elif not user.check_password(form.password.data):
            _log_login_outcome("password_mismatch")
            flash("Invalid email or password. Please try again.", "danger")
        elif user.role != expected_role:
            _log_login_outcome("role_mismatch")
            flash(
                "Those credentials do not match this login page. "
                "Please choose the correct account type.",
                "danger",
            )
        elif user.status == AccountStatus.PENDING:
            _log_login_outcome("status_blocked")
            flash(
                "Your teacher account is still waiting for administrator approval. "
                "You will be able to log in once it is approved.",
                "warning",
            )
        elif user.status == AccountStatus.REJECTED:
            _log_login_outcome("status_blocked")
            flash(
                "Your teacher registration was not approved. "
                "Please contact the platform administrator for help.",
                "danger",
            )
        elif user.status != AccountStatus.ACTIVE:
            _log_login_outcome("status_blocked")
            flash("This account has been deactivated. Please contact support.", "danger")
        else:
            # Start a clean session to avoid session-fixation issues.
            session.clear()
            login_user(user, remember=form.remember.data)
            user.last_login_at = utcnow()
            db.session.commit()
            _log_login_outcome("login_success")

            flash(f"Welcome back, {user.name}!", "success")
            next_url = _safe_next_url(request.args.get("next"))
            if next_url:
                return redirect(next_url)
            return redirect(_dashboard_url(user.role))

    return render_template(
        LOGIN_TEMPLATES[expected_role],
        form=form,
        admin_exists=admin_exists,
    )


# ----------------------------------------------------------------------
# Logout (POST only, protected by CSRF)
# ----------------------------------------------------------------------
@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been logged out securely.", "success")
    return redirect(url_for("public.home"))
