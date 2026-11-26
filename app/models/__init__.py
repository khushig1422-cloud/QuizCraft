"""Import every model so Flask-Migrate and SQLAlchemy see all tables."""

from .classroom import (  # noqa: F401
    Classroom,
    ClassroomMember,
    generate_classroom_code,
)
from .password_reset import PasswordResetToken  # noqa: F401
from .quiz import (  # noqa: F401
    Question,
    QuestionOption,
    Quiz,
    QuizAnswer,
    QuizAttempt,
)
from .skillforge import (  # noqa: F401
    SkillForgeAnswer,
    SkillForgeAttempt,
    SkillForgeQuestion,
)
from .user import (  # noqa: F401
    AccountStatus,
    StudentProfile,
    TeacherProfile,
    User,
    UserRole,
)

__all__ = [
    "User",
    "StudentProfile",
    "TeacherProfile",
    "UserRole",
    "AccountStatus",
    "Classroom",
    "ClassroomMember",
    "Quiz",
    "Question",
    "QuestionOption",
    "QuizAttempt",
    "QuizAnswer",
    "SkillForgeQuestion",
    "SkillForgeAttempt",
    "SkillForgeAnswer",
    "PasswordResetToken",
    "generate_classroom_code",
]
