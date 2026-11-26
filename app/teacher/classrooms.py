"""Create and view classrooms owned by the logged-in teacher."""

from flask import flash, redirect, render_template, url_for
from flask_login import current_user

from ..auth.decorators import role_required
from ..extensions import db
from ..models import Classroom, Quiz, UserRole
from . import bp
from .forms import ClassroomForm
from .helpers import teacher_classroom_or_404, unique_classroom_code


@bp.route("/classrooms")
@role_required(UserRole.TEACHER)
def classrooms():
    teacher_classrooms = (
        Classroom.query.filter_by(teacher_id=current_user.id)
        .order_by(Classroom.created_at.desc())
        .all()
    )
    return render_template(
        "teacher/classrooms.html",
        classrooms=teacher_classrooms,
    )


@bp.route("/classrooms/new", methods=["GET", "POST"])
@role_required(UserRole.TEACHER)
def classroom_new():
    form = ClassroomForm()
    if form.validate_on_submit():
        classroom = Classroom(
            teacher_id=current_user.id,
            name=form.name.data.strip(),
            subject=(form.subject.data or "").strip() or None,
            grade_level=(form.grade_level.data or "").strip() or None,
            description=(form.description.data or "").strip() or None,
            code=unique_classroom_code(),
        )
        db.session.add(classroom)
        db.session.commit()

        flash(
            f"Classroom created: {classroom.name}. Share code {classroom.code} "
            "with your students.",
            "success",
        )
        return redirect(
            url_for("teacher.classroom_detail", classroom_id=classroom.id)
        )

    return render_template("teacher/classroom_new.html", form=form)


@bp.route("/classrooms/<int:classroom_id>")
@role_required(UserRole.TEACHER)
def classroom_detail(classroom_id):
    classroom = teacher_classroom_or_404(classroom_id)
    classroom_quizzes = (
        Quiz.query.filter_by(
            classroom_id=classroom.id, teacher_id=current_user.id
        )
        .order_by(Quiz.created_at.desc())
        .all()
    )
    return render_template(
        "teacher/classroom_detail.html",
        classroom=classroom,
        quizzes=classroom_quizzes,
    )
