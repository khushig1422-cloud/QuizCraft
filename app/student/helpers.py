"""Shared, ownership-safe lookups for student data."""

from flask_login import current_user

from ..models import Classroom, ClassroomMember, Quiz, QuizAttempt


def joined_classrooms(classroom_id=None):
    """Classrooms the logged-in student has joined."""
    query = (
        Classroom.query.join(ClassroomMember)
        .filter(ClassroomMember.student_id == current_user.id)
        .order_by(ClassroomMember.created_at.desc())
    )
    if classroom_id is not None:
        query = query.filter(Classroom.id == classroom_id)
    return query.all()


def available_quizzes(classroom_id=None):
    """Quizzes inside classrooms the logged-in student has joined."""
    query = (
        Quiz.query.join(
            ClassroomMember, ClassroomMember.classroom_id == Quiz.classroom_id
        )
        .filter(ClassroomMember.student_id == current_user.id)
        .order_by(Quiz.created_at.desc())
    )
    if classroom_id is not None:
        query = query.filter(Quiz.classroom_id == classroom_id)
    return query.all()


def student_quiz_or_404(quiz_id):
    """Return a quiz only when it belongs to one of the student's classrooms."""
    return (
        Quiz.query.join(
            ClassroomMember, ClassroomMember.classroom_id == Quiz.classroom_id
        )
        .filter(
            Quiz.id == quiz_id,
            ClassroomMember.student_id == current_user.id,
        )
        .first_or_404()
    )


def student_attempt_or_404(attempt_id):
    """Return an attempt only when it belongs to the logged-in student."""
    return QuizAttempt.query.filter_by(
        id=attempt_id, student_id=current_user.id
    ).first_or_404()
