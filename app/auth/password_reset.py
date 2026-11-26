"""Secure password-reset tokens and email delivery.

Only a SHA-256 hash of each token is stored. The raw token exists only in the
email link. Tokens are single-use and expire after a configurable number of
minutes. Email credentials come from environment variables via ``config.py``.
"""

import hashlib
import json
import secrets
import smtplib
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from flask import current_app

from ..extensions import db
from ..models import PasswordResetToken
from ..models.base import utcnow

TOKEN_BYTES = 32


def hash_token(raw_token):
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def _as_utc(value):
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def create_reset_token(user, requested_ip=None):
    """Invalidate previous unused tokens and issue a fresh single-use token."""
    now = utcnow()
    raw_token = secrets.token_urlsafe(TOKEN_BYTES)
    ttl_minutes = int(current_app.config.get("PASSWORD_RESET_TOKEN_TTL_MINUTES", 60))

    PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update(
        {"used_at": now}
    )

    token = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=ttl_minutes),
        requested_ip=(requested_ip or "")[:64] or None,
    )
    db.session.add(token)
    db.session.commit()
    return raw_token, token


def find_valid_token(raw_token):
    """Return a token only when it exists, is unused and has not expired."""
    if not raw_token:
        return None

    token = PasswordResetToken.query.filter_by(
        token_hash=hash_token(raw_token)
    ).first()
    if token is None or token.is_used:
        return None

    expires_at = _as_utc(token.expires_at)
    if expires_at is None or expires_at <= datetime.now(timezone.utc):
        return None
    return token


def consume_reset_token(token, new_password):
    """Mark the token used and store the new password hash."""
    token.used_at = utcnow()
    token.user.set_password(new_password)
    db.session.commit()
    return token


def _reset_email_content(user, reset_url):
    subject = "Reset your QuizCraft password"
    body = (
        "Hello {name},\n\n"
        "We received a request to reset the password for your QuizCraft "
        "account.\n\n"
        "Open this link to choose a new password:\n"
        "{url}\n\n"
        "This link can be used once and expires automatically. If you did not "
        "request a reset, you can ignore this email — your password has not "
        "changed.\n\n"
        "QuizCraft".format(name=user.name, url=reset_url)
    )
    return subject, body


def _https_api_configured():
    config = current_app.config
    return bool(config.get("EMAIL_API_PROVIDER") and config.get("EMAIL_API_KEY"))


def _smtp_configured():
    return bool(current_app.config.get("MAIL_SERVER"))


def _send_via_https_api(user, reset_url):
    """Send through an HTTPS email API. Never log credentials or response bodies."""
    config = current_app.config
    provider = (config.get("EMAIL_API_PROVIDER") or "").strip().lower()
    api_key = config.get("EMAIL_API_KEY") or ""

    if provider != "resend":
        current_app.logger.error(
            "Unsupported EMAIL_API_PROVIDER value. Use 'resend'."
        )
        return False
    if not api_key:
        current_app.logger.error("HTTPS email API key is not configured.")
        return False

    sender = config.get("MAIL_DEFAULT_SENDER") or "no-reply@quizcraft.local"
    endpoint = config.get("EMAIL_API_URL") or "https://api.resend.com/emails"
    timeout = int(config.get("EMAIL_API_TIMEOUT_SECONDS", 30))
    subject, body = _reset_email_content(user, reset_url)

    payload = {
        "from": sender,
        "to": [user.email],
        "subject": subject,
        "text": body,
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "QuizCraft-Email/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", None) or response.getcode()
            if 200 <= int(status) < 300:
                return True
            current_app.logger.error(
                "HTTPS email API returned HTTP %s", status
            )
    except urllib.error.HTTPError as exc:
        current_app.logger.error(
            "HTTPS email API returned HTTP %s", exc.code
        )
    except urllib.error.URLError as exc:
        reason = type(exc.reason).__name__ if exc.reason else "URLError"
        current_app.logger.error(
            "HTTPS email API connection failed (%s)", reason
        )
    except (OSError, ValueError) as exc:
        current_app.logger.error(
            "HTTPS email API failed (%s)", type(exc).__name__
        )
    return False


def _send_via_smtp(user, reset_url):
    config = current_app.config
    sender = config.get("MAIL_DEFAULT_SENDER") or "no-reply@quizcraft.local"
    subject, body = _reset_email_content(user, reset_url)

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = user.email
    message.set_content(body)

    try:
        if config.get("MAIL_USE_SSL"):
            smtp = smtplib.SMTP_SSL(
                config["MAIL_SERVER"],
                int(config.get("MAIL_PORT", 465)),
                timeout=30,
            )
        else:
            smtp = smtplib.SMTP(
                config["MAIL_SERVER"],
                int(config.get("MAIL_PORT", 587)),
                timeout=30,
            )

        with smtp:
            if config.get("MAIL_USE_TLS") and not config.get("MAIL_USE_SSL"):
                smtp.starttls()
            username = config.get("MAIL_USERNAME")
            if username:
                smtp.login(username, config.get("MAIL_PASSWORD") or "")
            smtp.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        current_app.logger.error(
            "Could not send password reset email to %s (%s)",
            user.email,
            type(exc).__name__,
        )
        return False


def send_reset_email(user, reset_url):
    """Send the reset link through HTTPS API or SMTP.

    Returns ``True`` when a provider accepted the message. If no provider is
    configured, returns ``False`` and logs only a generic warning. The reset
    URL and token are never written to application logs or shown in the browser.
    """
    if _https_api_configured() and _send_via_https_api(user, reset_url):
        return True

    if _smtp_configured() and _send_via_smtp(user, reset_url):
        return True

    if not _https_api_configured() and not _smtp_configured():
        current_app.logger.warning(
            "Email is not configured; password reset request was not delivered. "
            "Configure an HTTPS email provider or SMTP to enable delivery."
        )
    return False
