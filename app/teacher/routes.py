"""Teacher dashboard routes."""

from flask import abort, render_template
from flask_login import current_user
from sqlalchemy import func

from ..auth.decorators import role_required
from ..extensions import db
from ..models import (
    Classroom,
    ClassroomMember,
    Question,
    Quiz,
    UserRole,
)
from . import bp


@bp.route("/dashboard")
@role_required(UserRole.TEACHER)
def dashboard():
    if not current_user.is_approved_teacher:
        abort(403)

    classrooms = (
        Classroom.query.filter_by(teacher_id=current_user.id)
        .order_by(Classroom.created_at.desc())
        .all()
    )
    quizzes = (
        Quiz.query.filter_by(teacher_id=current_user.id)
        .order_by(Quiz.created_at.desc())
        .all()
    )

    question_count = (
        Question.query.join(Quiz)
        .filter(Quiz.teacher_id == current_user.id)
        .count()
    )
    student_count = (
        db.session.query(func.count(func.distinct(ClassroomMember.student_id)))
        .join(Classroom, ClassroomMember.classroom_id == Classroom.id)
        .filter(Classroom.teacher_id == current_user.id)
        .scalar()
        or 0
    )

    return render_template(
        "teacher/dashboard.html",
        user=current_user,
        classrooms=classrooms,
        quizzes=quizzes,
        classroom_count=len(classrooms),
        quiz_count=len(quizzes),
        question_count=question_count,
        student_count=student_count,
        recent_classrooms=classrooms[:3],
        recent_quizzes=quizzes[:3],
    )
