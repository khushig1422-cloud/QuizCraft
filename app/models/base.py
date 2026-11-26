"""Shared model helpers."""

from datetime import datetime, timezone

from ..extensions import db


def utcnow():
    """Timezone-aware UTC timestamp used by every model."""
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Adds created_at / updated_at to a model."""

    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
