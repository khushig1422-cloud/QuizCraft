"""Student dashboard, classroom joining, quizzes, history and profile."""

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func

from ..auth.decorators import role_required
from ..extensions import db
from ..models import (
    Classroom,
    ClassroomMember,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    StudentProfile,
    User,
    UserRole,
)
from . import bp
from .forms import JoinClassroomForm, ProfileForm
from .helpers import (
    available_quizzes,
    joined_classrooms as get_joined_classrooms,
    student_attempt_or_404,
    student_quiz_or_404,
)
from ..skillforge.service import (
    ensure_question_bank,
    overall_stats as skillforge_stats,
    student_attempts as skillforge_attempts,
)


@bp.route("/dashboard")
@role_required(UserRole.STUDENT)
def dashboard():
    classrooms = get_joined_classrooms()
    quizzes = available_quizzes()
    attempts = (
        QuizAttempt.query.filter_by(student_id=current_user.id)
        .order_by(QuizAttempt.completed_at.desc())
        .all()
    )

    percentages = [attempt.percentage for attempt in attempts]
    attempted_count = len({attempt.quiz_id for attempt in attempts})
    available_quiz_count = len(quizzes)

    recent_attempts = attempts[:3]
    recent_quizzes = [quiz for quiz in quizzes if quiz.question_count][:3]

    # SkillForge is independent from classrooms. Its attempts are stored in
    # separate tables, so these numbers never mix with classroom quiz results.
    ensure_question_bank()
    sf_stats = skillforge_stats(current_user.id)
    sf_recent = skillforge_attempts(current_user.id)[:3]

    return render_template(
        "student/dashboard.html",
        user=current_user,
        joined_classrooms=classrooms,
        available_quiz_count=available_quiz_count,
        attempted_count=attempted_count,
        completed_count=len(attempts),
        average_score=round(sum(percentages) / len(percentages)) if percentages else None,
        highest_score=max(percentages) if percentages else None,
        recent_attempts=recent_attempts,
        recent_quizzes=recent_quizzes,
        skillforge_stats=sf_stats,
        skillforge_recent=sf_recent,
    )


# ----------------------------------------------------------------------
# Join a classroom
# ----------------------------------------------------------------------
@bp.route("/join", methods=["GET", "POST"])
@role_required(UserRole.STUDENT)
def join():
    """Join a classroom by typing its code on the dashboard form."""
    form = JoinClassroomForm()

    if form.validate_on_submit():
        code = form.code.data.strip().upper()
        classroom = Classroom.query.filter_by(code=code).first()

        if classroom is None:
            form.code.errors.append(
                "No classroom was found with that code. Check it with your teacher."
            )
        else:
            existing = ClassroomMember.query.filter_by(
                classroom_id=classroom.id, student_id=current_user.id
            ).first()

            if existing is not None:
                flash(f"You have already joined {classroom.name}.", "info")
            else:
                db.session.add(
                    ClassroomMember(
                        classroom_id=classroom.id,
                        student_id=current_user.id,
                    )
                )
                db.session.commit()
                flash(f"You joined {classroom.name}.", "success")

            return redirect(url_for("student.dashboard"))

    return render_template("student/join.html", form=form)


@bp.route("/join/<string:code>", methods=["POST"])
@role_required(UserRole.STUDENT)
def join_classroom(code):
    """Join a classroom from the public invitation page."""
    classroom = Classroom.query.filter_by(code=code.strip().upper()).first_or_404()

    existing = ClassroomMember.query.filter_by(
        classroom_id=classroom.id, student_id=current_user.id
    ).first()

    if existing is not None:
        flash(f"You have already joined {classroom.name}.", "info")
    else:
        db.session.add(
            ClassroomMember(
                classroom_id=classroom.id,
                student_id=current_user.id,
            )
        )
        db.session.commit()
        flash(f"You joined {classroom.name}.", "success")

    return redirect(url_for("student.dashboard"))


# ----------------------------------------------------------------------
# Browse and take quizzes
# ----------------------------------------------------------------------
@bp.route("/quizzes")
@role_required(UserRole.STUDENT)
def quizzes():
    classroom_id = request.args.get("classroom_id", type=int)
    classroom_list = get_joined_classrooms()
    quiz_list = available_quizzes(classroom_id=classroom_id)

    selected_classroom = next(
        (room for room in classroom_list if room.id == classroom_id), None
    )

    return render_template(
        "student/quizzes.html",
        quizzes=quiz_list,
        classrooms=classroom_list,
        selected_classroom=selected_classroom,
    )


@bp.route("/quizzes/<int:quiz_id>")
@role_required(UserRole.STUDENT)
def quiz_detail(quiz_id):
    quiz = student_quiz_or_404(quiz_id)
    attempts = (
        QuizAttempt.query.filter_by(
            quiz_id=quiz.id, student_id=current_user.id
        )
        .order_by(QuizAttempt.completed_at.desc())
        .all()
    )
    return render_template(
        "student/quiz_detail.html",
        quiz=quiz,
        attempts=attempts,
        best_score=max((attempt.percentage for attempt in attempts), default=None),
    )


@bp.route("/quizzes/<int:quiz_id>/take", methods=["GET", "POST"])
@role_required(UserRole.STUDENT)
def quiz_take(quiz_id):
    quiz = student_quiz_or_404(quiz_id)

    if not quiz.questions:
        flash("This quiz does not have any questions yet.", "warning")
        return redirect(url_for("student.quizzes"))

    selected = {}
    error_questions = set()

    if request.method == "POST":
        for question in quiz.questions:
            option_id = request.form.get(f"question_{question.id}", type=int)
            selected[question.id] = option_id

            if option_id is None:
                error_questions.add(question.id)
            elif not any(option.id == option_id for option in question.options):
                error_questions.add(question.id)

        if error_questions:
            flash("Please choose an answer for every question.", "danger")
        else:
            attempt = QuizAttempt(
                quiz_id=quiz.id,
                student_id=current_user.id,
                total_questions=len(quiz.questions),
            )

            score = 0
            for question in quiz.questions:
                option = next(
                    option
                    for option in question.options
                    if option.id == selected[question.id]
                )
                is_correct = bool(option.is_correct)
                if is_correct:
                    score += 1

                attempt.answers.append(
                    QuizAnswer(
                        question_id=question.id,
                        selected_option_id=option.id,
                        is_correct=is_correct,
                    )
                )

            attempt.score = score
            db.session.add(attempt)
            db.session.commit()

            flash(
                f"Quiz submitted. You scored {score} out of {attempt.total_questions}.",
                "success",
            )
            return redirect(
                url_for("student.attempt_result", attempt_id=attempt.id)
            )

    return render_template(
        "student/quiz_take.html",
        quiz=quiz,
        selected=selected,
        error_questions=error_questions,
    )


# ----------------------------------------------------------------------
# Attempt history and results
# ----------------------------------------------------------------------
@bp.route("/history")
@role_required(UserRole.STUDENT)
def history():
    attempts = (
        QuizAttempt.query.filter_by(student_id=current_user.id)
        .order_by(QuizAttempt.completed_at.desc())
        .all()
    )
    percentages = [attempt.percentage for attempt in attempts]

    return render_template(
        "student/history.html",
        attempts=attempts,
        average_score=round(sum(percentages) / len(percentages)) if percentages else None,
        highest_score=max(percentages) if percentages else None,
    )


@bp.route("/attempts/<int:attempt_id>")
@role_required(UserRole.STUDENT)
def attempt_result(attempt_id):
    attempt = student_attempt_or_404(attempt_id)
    return render_template("student/attempt_result.html", attempt=attempt)


# ----------------------------------------------------------------------
# Leaderboard
# ----------------------------------------------------------------------
@bp.route("/leaderboard")
@role_required(UserRole.STUDENT)
def leaderboard():
    rows = (
        db.session.query(
            User,
            func.count(QuizAttempt.id).label("attempts"),
            func.coalesce(func.sum(QuizAttempt.score), 0).label("correct"),
            func.coalesce(func.sum(QuizAttempt.total_questions), 0).label("total"),
        )
        .join(QuizAttempt, QuizAttempt.student_id == User.id)
        .filter(User.role == UserRole.STUDENT)
        .group_by(User.id)
        .all()
    )

    entries = []
    for student, attempts, correct, total in rows:
        entries.append(
            {
                "student": student,
                "attempts": attempts,
                "correct": int(correct),
                "total": int(total),
                "accuracy": round(correct * 100 / total) if total else 0,
            }
        )

    entries.sort(
        key=lambda entry: (
            -entry["accuracy"],
            -entry["correct"],
            entry["student"].name.lower(),
        )
    )
    for position, entry in enumerate(entries, start=1):
        entry["rank"] = position

    return render_template("student/leaderboard.html", entries=entries)


# ----------------------------------------------------------------------
# Profile
# ----------------------------------------------------------------------
@bp.route("/profile", methods=["GET", "POST"])
@role_required(UserRole.STUDENT)
def profile():
    form = ProfileForm()
    profile_row = current_user.student_profile

    if request.method == "GET":
        form.name.data = current_user.name
        if profile_row is not None:
            form.school.data = profile_row.school
            form.grade_level.data = profile_row.grade_level

    if form.validate_on_submit():
        current_user.name = form.name.data.strip()

        if profile_row is None:
            profile_row = StudentProfile(user_id=current_user.id)
            db.session.add(profile_row)

        profile_row.school = (form.school.data or "").strip() or None
        profile_row.grade_level = (form.grade_level.data or "").strip() or None

        if form.new_password.data:
            current_user.set_password(form.new_password.data)

        db.session.commit()
        flash("Your profile has been updated.", "success")
        return redirect(url_for("student.profile"))

    attempt_count = QuizAttempt.query.filter_by(student_id=current_user.id).count()

    return render_template(
        "student/profile.html",
        user=current_user,
        form=form,
        attempt_count=attempt_count,
        joined_classrooms=get_joined_classrooms(),
    )
