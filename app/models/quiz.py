"""Quizzes and multiple-choice questions.

Each question always has exactly four options (A-D) and one correct
answer. Teachers can only reach quizzes they own; access checks live in
the teacher routes.
"""

from ..extensions import db
from .base import TimestampMixin, utcnow


class Quiz(TimestampMixin, db.Model):
    __tablename__ = "quizzes"

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    classroom_id = db.Column(
        db.Integer,
        db.ForeignKey("classrooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=True)
    time_limit_minutes = db.Column(db.Integer, nullable=True)
    is_published = db.Column(db.Boolean, nullable=False, default=False)

    teacher = db.relationship("User", back_populates="quizzes")
    classroom = db.relationship("Classroom", back_populates="quizzes")
    questions = db.relationship(
        "Question",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="Question.position",
    )
    attempts = db.relationship(
        "QuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan",
    )

    @property
    def question_count(self) -> int:
        return len(self.questions)

    def __repr__(self) -> str:
        return f"<Quiz {self.id} {self.title!r}>"


class Question(TimestampMixin, db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    prompt = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=True)
    position = db.Column(db.Integer, nullable=False, default=1)

    quiz = db.relationship("Quiz", back_populates="questions")
    options = db.relationship(
        "QuestionOption",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionOption.position",
    )

    @property
    def correct_option(self):
        return next((option for option in self.options if option.is_correct), None)

    @property
    def correct_label(self) -> str:
        option = self.correct_option
        return option.label if option else "—"

    def __repr__(self) -> str:
        return f"<Question {self.id} quiz={self.quiz_id}>"


class QuestionOption(TimestampMixin, db.Model):
    __tablename__ = "question_options"
    __table_args__ = (
        db.UniqueConstraint(
            "question_id", "label", name="uq_question_options_label"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label = db.Column(db.String(1), nullable=False)
    text = db.Column(db.String(500), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    position = db.Column(db.Integer, nullable=False, default=1)

    question = db.relationship("Question", back_populates="options")

    def __repr__(self) -> str:
        return f"<QuestionOption {self.label} correct={self.is_correct}>"


class QuizAttempt(TimestampMixin, db.Model):
    """One completed attempt at a quiz by a student."""

    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    score = db.Column(db.Integer, nullable=False, default=0)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    completed_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow
    )

    quiz = db.relationship("Quiz", back_populates="attempts")
    student = db.relationship("User", back_populates="quiz_attempts")
    answers = db.relationship(
        "QuizAnswer",
        back_populates="attempt",
        cascade="all, delete-orphan",
        order_by="QuizAnswer.id",
    )

    @property
    def percentage(self) -> int:
        if not self.total_questions:
            return 0
        return round(self.score * 100 / self.total_questions)

    @property
    def correct_label(self) -> str:
        return f"{self.score} / {self.total_questions}"

    def __repr__(self) -> str:
        return (
            f"<QuizAttempt {self.id} quiz={self.quiz_id} "
            f"student={self.student_id} score={self.score}/{self.total_questions}>"
        )


class QuizAnswer(TimestampMixin, db.Model):
    """The option a student selected for one question in an attempt."""

    __tablename__ = "quiz_answers"
    __table_args__ = (
        db.UniqueConstraint(
            "attempt_id", "question_id", name="uq_quiz_answers_question"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    selected_option_id = db.Column(
        db.Integer,
        db.ForeignKey("question_options.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_correct = db.Column(db.Boolean, nullable=False, default=False)

    attempt = db.relationship("QuizAttempt", back_populates="answers")
    question = db.relationship("Question")
    selected_option = db.relationship("QuestionOption")

    def __repr__(self) -> str:
        return f"<QuizAnswer attempt={self.attempt_id} correct={self.is_correct}>"
