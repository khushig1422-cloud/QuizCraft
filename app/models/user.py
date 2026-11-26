"""User accounts and role profiles.

Password hashes are created with Werkzeug's secure hashing helpers.
Plain-text passwords are never stored anywhere.
"""

from flask_login import UserMixin
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from .base import TimestampMixin, utcnow


class UserRole:
    """Allowed account roles. Stored as short strings in the database."""

    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"

    ALL = (STUDENT, TEACHER, ADMIN)
    LABELS = {
        STUDENT: "Student",
        TEACHER: "Teacher",
        ADMIN: "Administrator",
    }


class AccountStatus:
    """Account lifecycle states."""

    ACTIVE = "active"
    PENDING = "pending"
    REJECTED = "rejected"
    INACTIVE = "inactive"

    ALL = (ACTIVE, PENDING, REJECTED, INACTIVE)
    LABELS = {
        ACTIVE: "Active",
        PENDING: "Pending approval",
        REJECTED: "Rejected",
        INACTIVE: "Deactivated",
    }


class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (
        db.Index("ix_users_role_status", "role", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.String(20), nullable=False, default=UserRole.STUDENT, index=True
    )
    status = db.Column(
        db.String(20), nullable=False, default=AccountStatus.ACTIVE, index=True
    )
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    # One-to-one role profiles
    student_profile = db.relationship(
        "StudentProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    teacher_profile = db.relationship(
        "TeacherProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        foreign_keys="TeacherProfile.user_id",
    )

    # Teachers this administrator has approved
    approved_teacher_profiles = db.relationship(
        "TeacherProfile",
        back_populates="approved_by",
        foreign_keys="TeacherProfile.approved_by_id",
    )

    # Teaching workspace
    classrooms = db.relationship(
        "Classroom",
        back_populates="teacher",
        cascade="all, delete-orphan",
        foreign_keys="Classroom.teacher_id",
    )
    quizzes = db.relationship(
        "Quiz",
        back_populates="teacher",
        cascade="all, delete-orphan",
        foreign_keys="Quiz.teacher_id",
    )

    # Classrooms this student has joined
    classroom_memberships = db.relationship(
        "ClassroomMember",
        back_populates="student",
        cascade="all, delete-orphan",
        foreign_keys="ClassroomMember.student_id",
    )

    # Quiz attempts made by this student
    quiz_attempts = db.relationship(
        "QuizAttempt",
        back_populates="student",
        cascade="all, delete-orphan",
        foreign_keys="QuizAttempt.student_id",
    )

    # Independent SkillForge practice attempts (kept separate from quizzes)
    skillforge_attempts = db.relationship(
        "SkillForgeAttempt",
        back_populates="student",
        cascade="all, delete-orphan",
        foreign_keys="SkillForgeAttempt.student_id",
    )

    # Password-reset tokens issued for this account
    password_reset_tokens = db.relationship(
        "PasswordResetToken",
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="PasswordResetToken.user_id",
    )

    # ------------------------------------------------------------------
    # Password handling
    # ------------------------------------------------------------------
    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    # ------------------------------------------------------------------
    # Normalisation & helpers
    # ------------------------------------------------------------------
    @validates("email")
    def _normalise_email(self, key, value):
        return (value or "").strip().lower()

    @property
    def is_active(self) -> bool:
        """Flask-Login uses this to allow/deny a session."""
        return self.status == AccountStatus.ACTIVE

    @property
    def is_student(self) -> bool:
        return self.role == UserRole.STUDENT

    @property
    def is_teacher(self) -> bool:
        return self.role == UserRole.TEACHER

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN

    @property
    def is_approved_teacher(self) -> bool:
        return self.is_teacher and self.status == AccountStatus.ACTIVE

    @property
    def role_label(self) -> str:
        return UserRole.LABELS.get(self.role, self.role.title())

    @property
    def status_label(self) -> str:
        return AccountStatus.LABELS.get(self.status, self.status.title())

    @property
    def initials(self) -> str:
        parts = [part for part in (self.name or "").split() if part]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role}/{self.status})>"


class StudentProfile(TimestampMixin, db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    grade_level = db.Column(db.String(60), nullable=True)
    school = db.Column(db.String(160), nullable=True)

    user = db.relationship("User", back_populates="student_profile")

    def __repr__(self) -> str:
        return f"<StudentProfile user_id={self.user_id}>"


class TeacherProfile(TimestampMixin, db.Model):
    __tablename__ = "teacher_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    subject = db.Column(db.String(120), nullable=True)
    school = db.Column(db.String(160), nullable=True)
    approval_note = db.Column(db.Text, nullable=True)
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    approved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    user = db.relationship(
        "User",
        back_populates="teacher_profile",
        foreign_keys=[user_id],
    )
    approved_by = db.relationship(
        "User",
        back_populates="approved_teacher_profiles",
        foreign_keys=[approved_by_id],
    )

    @property
    def approved_by_name(self) -> str:
        return self.approved_by.name if self.approved_by else "—"

    def __repr__(self) -> str:
        return f"<TeacherProfile user_id={self.user_id}>"
