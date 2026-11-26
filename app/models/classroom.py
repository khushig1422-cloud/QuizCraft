"""Classrooms owned by teachers.

A classroom has a unique joining code. Students can open the invitation
link and join with their student account.
"""

import secrets

from ..extensions import db
from .base import TimestampMixin

# Avoid characters that people often confuse (0/O, 1/I).
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8


def generate_classroom_code(length: int = CODE_LENGTH) -> str:
    """Return a random, human-friendly classroom code."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


class Classroom(TimestampMixin, db.Model):
    __tablename__ = "classrooms"
    __table_args__ = (
        db.UniqueConstraint("code", name="uq_classrooms_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(120), nullable=True)
    grade_level = db.Column(db.String(60), nullable=True)
    description = db.Column(db.Text, nullable=True)
    code = db.Column(db.String(12), nullable=False, unique=True, index=True)

    teacher = db.relationship("User", back_populates="classrooms")
    quizzes = db.relationship(
        "Quiz",
        back_populates="classroom",
        cascade="all, delete-orphan",
    )
    members = db.relationship(
        "ClassroomMember",
        back_populates="classroom",
        cascade="all, delete-orphan",
    )

    @property
    def quiz_count(self) -> int:
        return len(self.quizzes)

    @property
    def student_count(self) -> int:
        return len(self.members)

    def __repr__(self) -> str:
        return f"<Classroom {self.code} {self.name!r}>"


class ClassroomMember(TimestampMixin, db.Model):
    """Links a student account to a classroom they joined."""

    __tablename__ = "classroom_members"
    __table_args__ = (
        db.UniqueConstraint(
            "classroom_id", "student_id", name="uq_classroom_members_pair"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(
        db.Integer,
        db.ForeignKey("classrooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    classroom = db.relationship("Classroom", back_populates="members")
    student = db.relationship("User", back_populates="classroom_memberships")

    def __repr__(self) -> str:
        return f"<ClassroomMember classroom={self.classroom_id} student={self.student_id}>"
