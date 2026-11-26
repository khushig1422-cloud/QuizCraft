"""Create quizzes and add four-option multiple-choice questions."""

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..auth.decorators import role_required
from ..extensions import db
from ..models import Classroom, Question, QuestionOption, Quiz, UserRole
from . import bp
from .forms import OPTION_LABELS, QuestionForm, QuizForm
from .helpers import teacher_quiz_or_404


@bp.route("/quizzes")
@role_required(UserRole.TEACHER)
def quizzes():
    teacher_quizzes = (
        Quiz.query.filter_by(teacher_id=current_user.id)
        .order_by(Quiz.created_at.desc())
        .all()
    )
    return render_template("teacher/quizzes.html", quizzes=teacher_quizzes)


@bp.route("/quizzes/new", methods=["GET", "POST"])
@role_required(UserRole.TEACHER)
def quiz_new():
    classrooms = (
        Classroom.query.filter_by(teacher_id=current_user.id)
        .order_by(Classroom.name.asc())
        .all()
    )
    if not classrooms:
        flash(
            "Create a classroom first, then you can add a quiz to it.",
            "warning",
        )
        return redirect(url_for("teacher.classroom_new"))

    form = QuizForm()
    form.classroom_id.choices = [
        (classroom.id, f"{classroom.name} ({classroom.code})")
        for classroom in classrooms
    ]

    if request.method == "GET":
        requested_id = request.args.get("classroom_id", type=int)
        if requested_id in {classroom.id for classroom in classrooms}:
            form.classroom_id.data = requested_id

    if form.validate_on_submit():
        classroom = next(
            (
                item
                for item in classrooms
                if item.id == form.classroom_id.data
            ),
            None,
        )
        if classroom is None:
            abort(400)

        quiz = Quiz(
            teacher_id=current_user.id,
            classroom_id=classroom.id,
            title=form.title.data.strip(),
            description=(form.description.data or "").strip() or None,
            time_limit_minutes=form.time_limit_minutes.data or None,
        )
        db.session.add(quiz)
        db.session.commit()

        flash(
            f"Quiz created: {quiz.title}. Add your first question below.",
            "success",
        )
        return redirect(url_for("teacher.quiz_detail", quiz_id=quiz.id))

    return render_template("teacher/quiz_new.html", form=form)


@bp.route("/quizzes/<int:quiz_id>")
@role_required(UserRole.TEACHER)
def quiz_detail(quiz_id):
    quiz = teacher_quiz_or_404(quiz_id)
    return render_template(
        "teacher/quiz_detail.html",
        quiz=quiz,
        questions=quiz.questions,
    )


@bp.route("/quizzes/<int:quiz_id>/questions/new", methods=["GET", "POST"])
@role_required(UserRole.TEACHER)
def question_new(quiz_id):
    quiz = teacher_quiz_or_404(quiz_id)
    form = QuestionForm()

    if form.validate_on_submit():
        question = Question(
            quiz_id=quiz.id,
            prompt=form.prompt.data.strip(),
            explanation=(form.explanation.data or "").strip() or None,
            position=quiz.question_count + 1,
        )

        for position, label in enumerate(OPTION_LABELS, start=1):
            text = (getattr(form, f"option_{label}").data or "").strip()
            question.options.append(
                QuestionOption(
                    label=label.upper(),
                    text=text,
                    position=position,
                    is_correct=(label == form.correct_option.data),
                )
            )

        db.session.add(question)
        db.session.commit()

        flash(
            f"Question {question.position} saved to {quiz.title}.",
            "success",
        )
        return redirect(url_for("teacher.quiz_detail", quiz_id=quiz.id))

    return render_template(
        "teacher/question_new.html",
        quiz=quiz,
        form=form,
    )
