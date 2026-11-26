"""Shared helpers for teacher-owned resources."""

from flask_login import current_user

from ..extensions import db
from ..models import Classroom, Quiz, generate_classroom_code


def unique_classroom_code(max_attempts: int = 25) -> str:
    """Generate a code that is not already used by another classroom."""
    for _ in range(max_attempts):
        code = generate_classroom_code()
        exists = (
            db.session.query(Classroom.id).filter(Classroom.code == code).first()
        )
        if exists is None:
            return code
    raise RuntimeError("Could not generate a unique classroom code.")


def teacher_classroom_or_404(classroom_id: int) -> Classroom:
    """Return a classroom only when it belongs to the logged-in teacher."""
    return Classroom.query.filter_by(
        id=classroom_id, teacher_id=current_user.id
    ).first_or_404()


def teacher_quiz_or_404(quiz_id: int) -> Quiz:
    """Return a quiz only when it belongs to the logged-in teacher."""
    return Quiz.query.filter_by(
        id=quiz_id, teacher_id=current_user.id
    ).first_or_404()
