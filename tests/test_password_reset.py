"""Forgot-password and reset-link tests (temporary in-memory database)."""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from app.auth.password_reset import create_reset_token, hash_token
from app.extensions import db
from app.models import (
    AccountStatus,
    PasswordResetToken,
    User,
    UserRole,
)

OLD_PASSWORD = "StudentPass123"
NEW_PASSWORD = "BrandNewPass123"
TEACHER_PASSWORD = "TeacherPass123"


def make_user(name, email, role, password):
    user = User(name=name, email=email, role=role, status=AccountStatus.ACTIVE)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def make_student(email="student@example.com", name="Ava Student"):
    return make_user(name, email, UserRole.STUDENT, OLD_PASSWORD)


def make_teacher(email="teacher@example.com", name="Tom Teacher"):
    return make_user(name, email, UserRole.TEACHER, TEACHER_PASSWORD)


def capture_reset_link(monkeypatch):
    captured = {}

    def fake_send(user, reset_url):
        captured["user"] = user
        captured["url"] = reset_url
        return False

    monkeypatch.setattr("app.auth.routes.send_reset_email", fake_send)
    return captured


def request_reset(client, role, email):
    return client.post(
        f"/forgot-password?role={role}",
        data={"email": email, "role": role},
        follow_redirects=False,
    )


def reset_path_from(url):
    return urlparse(url).path


# ----------------------------------------------------------------------
# Login links and generic responses
# ----------------------------------------------------------------------
def test_login_pages_show_forgot_password_links(client, app):
    student_page = client.get("/login/student")
    assert student_page.status_code == 200
    assert b"Forgot password?" in student_page.data
    assert b"/forgot-password?role=student" in student_page.data

    teacher_page = client.get("/login/teacher")
    assert teacher_page.status_code == 200
    assert b"Forgot password?" in teacher_page.data
    assert b"/forgot-password?role=teacher" in teacher_page.data


def test_forgot_page_renders_for_both_roles(client, app):
    student = client.get("/forgot-password?role=student")
    assert student.status_code == 200
    assert b"Student account recovery" in student.data
    assert b'name="email"' in student.data

    teacher = client.get("/forgot-password?role=teacher")
    assert teacher.status_code == 200
    assert b"Teacher account recovery" in teacher.data


def test_unknown_email_creates_no_token_and_shows_generic_message(client, app):
    response = request_reset(client, "student", "nobody@example.com")
    assert response.status_code == 302

    page = client.get(response.headers["Location"])
    assert page.status_code == 200
    assert b"If an account exists for that email address" in page.data
    assert PasswordResetToken.query.count() == 0


def test_known_and_unknown_emails_receive_the_same_message(client, app, monkeypatch):
    make_student()
    captured = capture_reset_link(monkeypatch)

    known = client.post(
        "/forgot-password?role=student",
        data={"email": "student@example.com", "role": "student"},
        follow_redirects=True,
    )
    unknown = client.post(
        "/forgot-password?role=student",
        data={"email": "nobody@example.com", "role": "student"},
        follow_redirects=True,
    )

    expected = b"If an account exists for that email address"
    assert expected in known.data
    assert expected in unknown.data
    assert "url" in captured
    assert PasswordResetToken.query.count() == 1


def test_missing_email_provider_does_not_log_reset_url_or_token(
    app, monkeypatch, caplog
):
    from app.auth.password_reset import send_reset_email

    monkeypatch.setitem(app.config, "EMAIL_API_PROVIDER", "")
    monkeypatch.setitem(app.config, "EMAIL_API_KEY", "")
    monkeypatch.setitem(app.config, "MAIL_SERVER", "")

    raw_token = "should-never-appear-in-logs"
    reset_url = f"https://example.test/reset-password/{raw_token}"
    user = make_student()

    with caplog.at_level("WARNING"):
        result = send_reset_email(user, reset_url)

    assert result is False
    assert raw_token not in caplog.text
    assert reset_url not in caplog.text
    assert "password reset request was not delivered" in caplog.text


def test_email_is_scoped_to_the_selected_role(client, app, monkeypatch):
    make_teacher()
    captured = capture_reset_link(monkeypatch)

    # A teacher email entered on the student recovery form gets no token.
    request_reset(client, "student", "teacher@example.com")
    assert PasswordResetToken.query.count() == 0
    assert "url" not in captured


# ----------------------------------------------------------------------
# Complete reset flow
# ----------------------------------------------------------------------
def test_student_can_reset_password_and_log_in(client, app, monkeypatch):
    student = make_student()
    captured = capture_reset_link(monkeypatch)

    response = request_reset(client, "student", student.email)
    assert response.status_code == 302

    reset_path = reset_path_from(captured["url"])
    page = client.get(reset_path)
    assert page.status_code == 200
    assert b"Set a new password" in page.data
    assert b'name="password"' in page.data

    token_row = PasswordResetToken.query.one()
    raw_token = reset_path.rsplit("/", 1)[-1]
    assert token_row.token_hash == hash_token(raw_token)
    assert token_row.token_hash != raw_token
    assert len(token_row.token_hash) == 64

    saved = client.post(
        reset_path,
        data={"password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD},
        follow_redirects=False,
    )
    assert saved.status_code == 302
    assert saved.headers["Location"].endswith("/login/student")

    db.session.refresh(student)
    assert student.password_hash != NEW_PASSWORD
    assert student.check_password(NEW_PASSWORD)
    assert not student.check_password(OLD_PASSWORD)
    assert PasswordResetToken.query.one().is_used

    client.post("/logout")
    login = client.post(
        "/login/student",
        data={"email": student.email, "password": NEW_PASSWORD},
        follow_redirects=False,
    )
    assert login.status_code == 302
    assert login.headers["Location"].endswith("/student/dashboard")


def test_teacher_can_reset_password(client, app, monkeypatch):
    teacher = make_teacher()
    captured = capture_reset_link(monkeypatch)

    request_reset(client, "teacher", teacher.email)
    reset_path = reset_path_from(captured["url"])

    saved = client.post(
        reset_path,
        data={"password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD},
        follow_redirects=False,
    )
    assert saved.status_code == 302
    assert saved.headers["Location"].endswith("/login/teacher")

    db.session.refresh(teacher)
    assert teacher.check_password(NEW_PASSWORD)

    login = client.post(
        "/login/teacher",
        data={"email": teacher.email, "password": NEW_PASSWORD},
        follow_redirects=False,
    )
    assert login.status_code == 302
    assert login.headers["Location"].endswith("/teacher/dashboard")


# ----------------------------------------------------------------------
# Invalid, expired and reused links
# ----------------------------------------------------------------------
def test_invalid_reset_link_shows_friendly_page(client, app):
    response = client.get("/reset-password/not-a-real-token")
    assert response.status_code == 200
    assert b"Invalid or expired link" in response.data
    assert b"Request a new reset link" in response.data


def test_expired_reset_link_is_rejected(client, app):
    student = make_student()
    raw_token, token = create_reset_token(student)
    token.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.session.commit()

    response = client.get(f"/reset-password/{raw_token}")
    assert response.status_code == 200
    assert b"Invalid or expired link" in response.data

    blocked = client.post(
        f"/reset-password/{raw_token}",
        data={"password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD},
    )
    assert blocked.status_code == 200
    assert b"Invalid or expired link" in blocked.data

    db.session.refresh(student)
    assert student.check_password(OLD_PASSWORD)


def test_reset_link_cannot_be_reused(client, app, monkeypatch):
    student = make_student()
    captured = capture_reset_link(monkeypatch)
    request_reset(client, "student", student.email)
    reset_path = reset_path_from(captured["url"])

    first = client.post(
        reset_path,
        data={"password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD},
        follow_redirects=False,
    )
    assert first.status_code == 302

    second = client.get(reset_path)
    assert second.status_code == 200
    assert b"Invalid or expired link" in second.data

    second_post = client.post(
        reset_path,
        data={"password": "AnotherPass123", "confirm_password": "AnotherPass123"},
    )
    assert second_post.status_code == 200
    assert b"Invalid or expired link" in second_post.data

    db.session.refresh(student)
    assert student.check_password(NEW_PASSWORD)
    assert not student.check_password("AnotherPass123")


def test_new_password_is_validated_before_consuming_token(client, app, monkeypatch):
    student = make_student()
    captured = capture_reset_link(monkeypatch)
    request_reset(client, "student", student.email)
    reset_path = reset_path_from(captured["url"])

    mismatch = client.post(
        reset_path,
        data={"password": NEW_PASSWORD, "confirm_password": "DifferentPass123"},
    )
    assert mismatch.status_code == 200
    assert b"The two passwords do not match." in mismatch.data
    assert PasswordResetToken.query.one().is_used is False

    short = client.post(
        reset_path,
        data={"password": "short", "confirm_password": "short"},
    )
    assert short.status_code == 200
    assert b"Use at least 8 characters." in short.data
    assert PasswordResetToken.query.one().is_used is False

    db.session.refresh(student)
    assert student.check_password(OLD_PASSWORD)


def test_requesting_a_new_link_invalidates_the_previous_one(client, app, monkeypatch):
    student = make_student()
    captured = capture_reset_link(monkeypatch)

    request_reset(client, "student", student.email)
    first_path = reset_path_from(captured["url"])
    request_reset(client, "student", student.email)
    second_path = reset_path_from(captured["url"])

    assert first_path != second_path
    assert PasswordResetToken.query.filter_by(used_at=None).count() == 1

    old_page = client.get(first_path)
    assert old_page.status_code == 200
    assert b"Invalid or expired link" in old_page.data

    new_page = client.get(second_path)
    assert new_page.status_code == 200
    assert b"Set a new password" in new_page.data


def test_logged_in_user_is_redirected_from_recovery_pages(client, app, monkeypatch):
    student = make_student()
    captured = capture_reset_link(monkeypatch)
    client.post(
        "/login/student",
        data={"email": student.email, "password": OLD_PASSWORD},
    )

    forgot = client.get("/forgot-password?role=student", follow_redirects=False)
    assert forgot.status_code == 302
    assert forgot.headers["Location"].endswith("/student/dashboard")

    raw_token, _token = create_reset_token(student)
    reset = client.get(f"/reset-password/{raw_token}", follow_redirects=False)
    assert reset.status_code == 302
    assert reset.headers["Location"].endswith("/student/dashboard")
