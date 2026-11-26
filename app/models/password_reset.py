"""Secure single-use password-reset tokens.

Only a SHA-256 hash of the token is stored. The raw token exists only in the
email link and is never written to the database or to logs by the application.
"""

from ..extensions import db
from .base import TimestampMixin


class PasswordResetToken(TimestampMixin, db.Model):
    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = db.Column(
        db.String(64), nullable=False, unique=True, index=True
    )
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used_at = db.Column(db.DateTime(timezone=True), nullable=True)
    requested_ip = db.Column(db.String(64), nullable=True)

    user = db.relationship("User", back_populates="password_reset_tokens")

    @property
    def is_used(self) -> bool:
        return self.used_at is not None

    def __repr__(self):
        return f"<PasswordResetToken user={self.user_id} used={self.is_used}>"
