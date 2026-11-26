"""SkillForge independent practice models.

SkillForge data is deliberately kept separate from classroom quizzes:
practice attempts and answers live in their own tables and never join the
teacher-facing quiz tables.
"""

import json

from ..extensions import db
from .base import TimestampMixin, utcnow


class SkillForgeQuestion(TimestampMixin, db.Model):
    """One multiple-choice question in the SkillForge practice bank."""

    __tablename__ = "skillforge_questions"
    __table_args__ = (
        db.UniqueConstraint("fingerprint", name="uq_skillforge_questions_fingerprint"),
        db.Index(
            "ix_skillforge_questions_lookup",
            "subject_slug",
            "level_slug",
            "is_active",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    subject_slug = db.Column(db.String(60), nullable=False, index=True)
    subject_name = db.Column(db.String(120), nullable=False)
    level_slug = db.Column(db.String(60), nullable=False, index=True)
    level_name = db.Column(db.String(120), nullable=False)
    topic = db.Column(db.String(120), nullable=True, index=True)
    prompt = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(500), nullable=False)
    option_b = db.Column(db.String(500), nullable=False)
    option_c = db.Column(db.String(500), nullable=False)
    option_d = db.Column(db.String(500), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(20), nullable=False, default="sample", index=True)
    fingerprint = db.Column(db.String(64), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    @property
    def option_items(self):
        return [
            ("A", self.option_a),
            ("B", self.option_b),
            ("C", self.option_c),
            ("D", self.option_d),
        ]

    def option_text(self, letter):
        return dict(self.option_items).get((letter or "").upper(), "")

    @property
    def correct_text(self):
        return self.option_text(self.correct_option)

    @property
    def is_sample(self):
        return self.source == "sample"

    def __repr__(self):
        return (
            f"<SkillForgeQuestion {self.id} {self.subject_slug}/{self.level_slug}>"
        )


class SkillForgeAttempt(TimestampMixin, db.Model):
    """One completed SkillForge practice session."""

    __tablename__ = "skillforge_attempts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_slug = db.Column(db.String(60), nullable=False, index=True)
    subject_name = db.Column(db.String(120), nullable=False)
    level_slug = db.Column(db.String(60), nullable=False, index=True)
    level_name = db.Column(db.String(120), nullable=False)
    topic = db.Column(db.String(120), nullable=True)
    mode = db.Column(db.String(20), nullable=False, default="practice", index=True)
    score = db.Column(db.Integer, nullable=False, default=0)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    completed_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow
    )

    student = db.relationship("User", back_populates="skillforge_attempts")
    answers = db.relationship(
        "SkillForgeAnswer",
        back_populates="attempt",
        cascade="all, delete-orphan",
        order_by="SkillForgeAnswer.id",
    )

    @property
    def percentage(self) -> int:
        if not self.total_questions:
            return 0
        return round(self.score * 100 / self.total_questions)

    @property
    def correct_label(self) -> str:
        return f"{self.score} / {self.total_questions}"

    @property
    def is_daily(self) -> bool:
        return self.mode == "daily"

    def __repr__(self):
        return (
            f"<SkillForgeAttempt {self.id} {self.subject_slug}/"
            f"{self.level_slug} {self.score}/{self.total_questions}>"
        )


class SkillForgeAnswer(TimestampMixin, db.Model):
    """A student's selected answer with a snapshot of the question."""

    __tablename__ = "skillforge_answers"
    __table_args__ = (
        db.UniqueConstraint(
            "attempt_id", "question_id", name="uq_skillforge_answers_question"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer,
        db.ForeignKey("skillforge_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("skillforge_questions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    question_prompt = db.Column(db.Text, nullable=False)
    options_snapshot = db.Column(db.Text, nullable=False)
    selected_option = db.Column(db.String(1), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)

    attempt = db.relationship("SkillForgeAttempt", back_populates="answers")
    question = db.relationship("SkillForgeQuestion")

    @property
    def option_items(self):
        try:
            options = json.loads(self.options_snapshot)
        except (TypeError, ValueError):
            options = []
        return [(letter, options.get(letter, "")) for letter in "ABCD"]

    @property
    def selected_text(self):
        return dict(self.option_items).get(self.selected_option, "")

    @property
    def correct_text(self):
        return dict(self.option_items).get(self.correct_option, "")

    def __repr__(self):
        return f"<SkillForgeAnswer attempt={self.attempt_id} correct={self.is_correct}>"
