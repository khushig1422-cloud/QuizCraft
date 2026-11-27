"""End-to-end tests for Phase 3 authentication and permissions."""

import logging

import pytest

from app import create_app
from app.extensions import db
from app.models import AccountStatus, TeacherProfile, User, UserRole
from config import ProductionConfig

STUDENT = {
    "name": "Ava Student",
    "email": "ava@example.com",
    "password": "StudentPass123",
    "confirm_password": "StudentPass123",
}

TEACHER = {
    "name": "Tom Teacher",
    "email": "tom@example.com",
    "password": "TeacherPass123",
    "confirm_password": "TeacherPass123",
    "subject": "Science",
    "school": "Northside High",
}


def make_admin(app, email="admin@example.com", password="AdminPass123"):
    admin = User(
        name="Root Admin",
        email=email,
        role=UserRole.ADMIN,
        status=AccountStatus.ACTIVE,
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    return admin


def make_teacher(status=AccountStatus.PENDING, email="pending@example.com"):
    teacher = User(
        name="Pending Teacher",
        email=email,
        role=UserRole.TEACHER,
        status=status,
    )
    teacher.set_password("TeacherPass123")
    teacher.teacher_profile = TeacherProfile(
        subject="Science", school="Northside High"
    )
    db.session.add(teacher)
    db.session.commit()
    return teacher


def login(client, path, email, password="StudentPass123"):
    return client.post(
        path,
        data={"email": email, "password": password},
        follow_redirects=False,
    )


LOGIN_LOGGER = "app.auth.routes"
LOGIN_LOG_PREFIX = "login_outcome="


def assert_login_outcome(caplog, expected):
    records = [record for record in caplog.records if record.name == LOGIN_LOGGER]
    assert len(records) == 1
    record = records[0]
    assert hasattr(record, "login_outcome")
    assert record.login_outcome == expected
    assert record.getMessage() == f"{LOGIN_LOG_PREFIX}{expected}"


def assert_no_login_outcome(caplog):
    records = [record for record in caplog.records if record.name == LOGIN_LOGGER]
    assert records == []


class ProductionLoggingConfig(ProductionConfig):
    """Production-like config with no real credentials or DB connection."""

    SECRET_KEY = "pytest-only-secret-key"
    SQLALCHEMY_DATABASE_URI = "postgresql+psycopg://localhost/quizcraft_test"


class RecordingHandler(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.INFO)
        self.records = []

    def emit(self, record):
        self.records.append(record)


# ----------------------------------------------------------------------
# Application logging configuration
# ----------------------------------------------------------------------
def test_app_logger_level_uses_debug_flag(app):
    assert app.debug is True
    assert app.logger.level == logging.DEBUG


def test_production_app_logger_propagates_auth_routes_info():
    root = logging.getLogger()
    root_level_before = root.level

    application = create_app(ProductionLoggingConfig)
    assert application.debug is False
    assert application.logger.level == logging.INFO

    routes_logger = logging.getLogger(LOGIN_LOGGER)
    assert routes_logger.level == logging.NOTSET
    assert routes_logger.propagate is True
    assert routes_logger.getEffectiveLevel() == logging.INFO
    assert routes_logger.isEnabledFor(logging.INFO)

    handler = RecordingHandler()
    application.logger.addHandler(handler)
    try:
        routes_logger.info(f"{LOGIN_LOG_PREFIX}user_not_found")
    finally:
        application.logger.removeHandler(handler)

    assert len(handler.records) == 1
    assert handler.records[0].name == LOGIN_LOGGER
    assert handler.records[0].getMessage() == f"{LOGIN_LOG_PREFIX}user_not_found"
    assert root.level == root_level_before


# ----------------------------------------------------------------------
# Student flows
# ----------------------------------------------------------------------
def test_student_signup_logs_in_and_hashes_password(client, app):
    response = client.post("/signup/student", data=STUDENT, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/student/dashboard")

    user = User.query.filter_by(email=STUDENT["email"]).first()
    assert user is not None
    assert user.role == UserRole.STUDENT
    assert user.status == AccountStatus.ACTIVE
    assert user.password_hash != STUDENT["password"]
    assert user.check_password(STUDENT["password"])
    assert user.student_profile is not None

    dashboard = client.get("/student/dashboard")
    assert dashboard.status_code == 200
    assert b"Student dashboard" in dashboard.data


def test_student_email_must_be_unique(client, app):
    client.post("/signup/student", data=STUDENT)
    client.post("/logout")

    duplicate = dict(STUDENT)
    duplicate["email"] = "AVA@example.com"  # case-insensitive duplicate
    response = client.post("/signup/student", data=duplicate)
    assert response.status_code == 200
    assert b"An account with this email already exists." in response.data
    assert User.query.filter_by(role=UserRole.STUDENT).count() == 1


def test_student_cannot_open_teacher_or_admin_pages(client, app):
    client.post("/signup/student", data=STUDENT)
    assert client.get("/teacher/dashboard").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/admin/teachers").status_code == 403


def test_anonymous_visitor_is_redirected_to_login(client):
    response = client.get("/student/dashboard")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


# ----------------------------------------------------------------------
# Teacher flow and admin approval
# ----------------------------------------------------------------------
def test_teacher_signup_is_pending_and_cannot_log_in(client, app):
    response = client.post("/signup/teacher", data=TEACHER, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login/teacher")

    teacher = User.query.filter_by(email=TEACHER["email"]).first()
    assert teacher is not None
    assert teacher.role == UserRole.TEACHER
    assert teacher.status == AccountStatus.PENDING
    assert teacher.teacher_profile.subject == "Science"

    blocked = login(client, "/login/teacher", TEACHER["email"], TEACHER["password"])
    assert blocked.status_code == 200
    assert b"waiting for administrator approval" in blocked.data
    assert client.get("/teacher/dashboard").status_code == 302


def test_admin_approves_teacher_then_teacher_can_log_in(client, app):
    client.post("/signup/teacher", data=TEACHER)
    teacher = User.query.filter_by(email=TEACHER["email"]).first()
    make_admin(app)

    admin_login = login(client, "/login/admin", "admin@example.com", "AdminPass123")
    assert admin_login.status_code == 302
    assert admin_login.headers["Location"].endswith("/admin/dashboard")

    page = client.get("/admin/teachers")
    assert page.status_code == 200
    assert b"Tom Teacher" in page.data

    approve = client.post(f"/admin/teachers/{teacher.id}/approve")
    assert approve.status_code == 302

    db.session.refresh(teacher)
    assert teacher.status == AccountStatus.ACTIVE
    assert teacher.teacher_profile.approved_at is not None
    assert teacher.teacher_profile.approved_by.email == "admin@example.com"

    client.post("/logout")
    logged_in = login(client, "/login/teacher", TEACHER["email"], TEACHER["password"])
    assert logged_in.status_code == 302
    assert logged_in.headers["Location"].endswith("/teacher/dashboard")
    assert client.get("/teacher/dashboard").status_code == 200


def test_admin_can_reject_teacher_with_reason(client, app):
    teacher = make_teacher()
    make_admin(app)
    login(client, "/login/admin", "admin@example.com", "AdminPass123")

    response = client.post(
        f"/admin/teachers/{teacher.id}/reject",
        data={"reason": "Unable to verify school details."},
    )
    assert response.status_code == 302

    db.session.refresh(teacher)
    assert teacher.status == AccountStatus.REJECTED
    assert teacher.teacher_profile.approval_note == "Unable to verify school details."

    client.post("/logout")
    blocked = login(client, "/login/teacher", teacher.email, "TeacherPass123")
    assert blocked.status_code == 200
    assert b"was not approved" in blocked.data


def test_teacher_cannot_access_admin_pages(client, app):
    teacher = make_teacher(status=AccountStatus.ACTIVE)
    login(client, "/login/teacher", teacher.email, "TeacherPass123")
    assert client.get("/teacher/dashboard").status_code == 200
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/admin/teachers").status_code == 403
    assert client.get("/student/dashboard").status_code == 403


# ----------------------------------------------------------------------
# Admin flows
# ----------------------------------------------------------------------
def test_admin_login_and_dashboard(client, app):
    make_admin(app)
    response = login(client, "/login/admin", "admin@example.com", "AdminPass123")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/dashboard")

    page = client.get("/admin/dashboard")
    assert page.status_code == 200
    assert b"Platform overview" in page.data
    assert b"Registered students" in page.data


def test_student_cannot_use_admin_login(client, app):
    client.post("/signup/student", data=STUDENT)
    client.post("/logout")

    response = login(
        client, "/login/admin", STUDENT["email"], STUDENT["password"]
    )
    assert response.status_code == 200
    assert b"do not match this login page" in response.data
    assert client.get("/admin/dashboard").status_code == 302


def test_only_admin_can_approve_or_reject(client, app):
    teacher = make_teacher()
    client.post("/signup/student", data=STUDENT)

    response = client.post(f"/admin/teachers/{teacher.id}/approve")
    assert response.status_code == 403

    db.session.refresh(teacher)
    assert teacher.status == AccountStatus.PENDING


def test_no_public_admin_signup(client):
    assert client.get("/signup/admin").status_code == 404


# ----------------------------------------------------------------------
# Logout
# ----------------------------------------------------------------------
def test_logout_requires_post_and_clears_session(client, app):
    client.post("/signup/student", data=STUDENT)
    assert client.get("/student/dashboard").status_code == 200

    assert client.get("/logout").status_code == 405

    response = client.post("/logout")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    assert client.get("/student/dashboard").status_code == 302


def test_wrong_password_is_rejected(client, app):
    client.post("/signup/student", data=STUDENT)
    client.post("/logout")

    response = login(client, "/login/student", STUDENT["email"], "WrongPassword1")
    assert response.status_code == 200
    assert b"Invalid email or password" in response.data
    assert client.get("/student/dashboard").status_code == 302


# ----------------------------------------------------------------------
# Login diagnostics
# ----------------------------------------------------------------------
def test_login_diagnostic_user_not_found(client, caplog):
    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = login(
            client, "/login/student", "missing@example.com", "MissingPass123"
        )

    assert response.status_code == 200
    assert b"Invalid email or password" in response.data
    assert_login_outcome(caplog, "user_not_found")


def test_login_diagnostic_password_mismatch(client, caplog):
    client.post("/signup/student", data=STUDENT)
    client.post("/logout")

    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = login(client, "/login/student", STUDENT["email"], "WrongPassword1")

    assert response.status_code == 200
    assert b"Invalid email or password" in response.data
    assert_login_outcome(caplog, "password_mismatch")


def test_login_diagnostic_role_mismatch(client, caplog):
    client.post("/signup/student", data=STUDENT)
    client.post("/logout")

    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = login(
            client, "/login/admin", STUDENT["email"], STUDENT["password"]
        )

    assert response.status_code == 200
    assert b"do not match this login page" in response.data
    assert_login_outcome(caplog, "role_mismatch")


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (AccountStatus.PENDING, b"waiting for administrator approval"),
        (AccountStatus.REJECTED, b"was not approved"),
        (AccountStatus.INACTIVE, b"deactivated"),
    ],
)
def test_login_diagnostic_status_blocked(client, caplog, status, message):
    teacher = make_teacher(status=status)

    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = login(client, "/login/teacher", teacher.email, "TeacherPass123")

    assert response.status_code == 200
    assert message in response.data
    assert_login_outcome(caplog, "status_blocked")


def test_login_diagnostic_login_success(client, caplog):
    client.post("/signup/student", data=STUDENT)
    client.post("/logout")

    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = login(client, "/login/student", STUDENT["email"], STUDENT["password"])

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/student/dashboard")
    assert_login_outcome(caplog, "login_success")


def test_login_diagnostic_ignores_get_request(client, caplog):
    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = client.get("/login/student")

    assert response.status_code == 200
    assert_no_login_outcome(caplog)


@pytest.mark.parametrize(
    ("form_data", "error"),
    [
        (
            {"email": "not-an-email", "password": "MissingPass123"},
            b"Please enter a valid email address.",
        ),
        (
            {"email": "ava@example.com", "password": ""},
            b"Please enter your password.",
        ),
    ],
)
def test_login_diagnostic_ignores_invalid_form_submission(
    client, caplog, form_data, error
):
    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = client.post("/login/student", data=form_data)

    assert response.status_code == 200
    assert error in response.data
    assert_no_login_outcome(caplog)


def test_login_diagnostic_never_logs_sensitive_values(client, app, caplog):
    client.post("/signup/student", data=STUDENT)
    student = User.query.filter_by(email=STUDENT["email"]).first()
    client.post("/logout")

    # Login never handles reset tokens; a sentinel keeps the leakage check
    # meaningful without creating an unnecessary token.
    token_marker = "SENSITIVE_TOKEN_MARKER_9d3c"
    session_marker = "SENSITIVE_SESSION_MARKER_4f8a"
    with client.session_transaction() as flask_session:
        flask_session["diagnostic_marker"] = session_marker

    with caplog.at_level(logging.INFO, logger=LOGIN_LOGGER):
        response = login(client, "/login/student", STUDENT["email"], STUDENT["password"])

    assert response.status_code == 302
    assert_login_outcome(caplog, "login_success")

    sensitive_values = [
        STUDENT["email"],
        STUDENT["password"],
        student.password_hash,
        token_marker,
        session_marker,
    ]
    secret_key = str(app.config.get("SECRET_KEY", ""))
    if secret_key:
        sensitive_values.append(secret_key)

    for value in sensitive_values:
        assert value not in caplog.text


# ----------------------------------------------------------------------
# Admin creation command
# ----------------------------------------------------------------------
def test_create_admin_command(app):
    runner = app.test_cli_runner()
    result = runner.invoke(
        args=[
            "create-admin",
            "--name",
            "Command Admin",
            "--email",
            "command-admin@example.com",
            "--password",
            "CommandPass123",
        ]
    )
    assert result.exit_code == 0, result.output

    admin = User.query.filter_by(email="command-admin@example.com").first()
    assert admin is not None
    assert admin.role == UserRole.ADMIN
    assert admin.check_password("CommandPass123")

    duplicate = runner.invoke(
        args=[
            "create-admin",
            "--name",
            "Second Admin",
            "--email",
            "command-admin@example.com",
            "--password",
            "CommandPass123",
        ]
    )
    assert duplicate.exit_code != 0
    assert "already exists" in duplicate.output
