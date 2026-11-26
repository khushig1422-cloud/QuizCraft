"""SkillForge student routes: independent practice, history and progress."""

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..auth.decorators import role_required
from ..models import SkillForgeQuestion, UserRole
from . import bp
from .catalog import (
    get_area_for_subject,
    get_level,
    get_subject,
    subject_areas,
    all_subjects,
)
from .service import (
    MIN_SESSION_SIZE,
    SESSION_SIZE,
    available_topics,
    create_attempt,
    ensure_pair_question_bank,
    ensure_question_bank,
    get_daily_questions,
    level_performance,
    overall_stats,
    question_counts,
    select_practice_questions,
    student_attempt_or_404,
    student_attempts,
    subject_performance,
)

DEFAULT_PRACTICE_QUESTIONS = SESSION_SIZE
MIN_PRACTICE_QUESTIONS = MIN_SESSION_SIZE
MAX_PRACTICE_QUESTIONS = 50


def _session_meta(questions, info=None):
    """Template metadata so the session size is always visible."""
    info = dict(info or {})
    info.setdefault("available", len(questions))
    info.setdefault("requested", SESSION_SIZE)
    info.setdefault("topic_focus", 0)
    info.setdefault("topic_supplemented", False)
    info.setdefault("from_recent_attempt", 0)
    info["count"] = len(questions)
    info["complete"] = len(questions) >= MIN_PRACTICE_QUESTIONS
    return info


def _parse_question_ids(raw_value):
    ids = []
    for chunk in (raw_value or "").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            value = int(chunk)
        except ValueError:
            return []
        if value not in ids:
            ids.append(value)
    if not ids or len(ids) > MAX_PRACTICE_QUESTIONS:
        return []
    return ids


def _questions_by_ids(ids, subject_slug=None, level_slug=None):
    """Rebuild the question set from the database, never from form text."""
    if not ids:
        return None

    query = SkillForgeQuestion.query.filter(
        SkillForgeQuestion.id.in_(ids),
        SkillForgeQuestion.is_active.is_(True),
    )
    if subject_slug is not None:
        query = query.filter(SkillForgeQuestion.subject_slug == subject_slug)
    if level_slug is not None:
        query = query.filter(SkillForgeQuestion.level_slug == level_slug)

    found = {question.id: question for question in query.all()}
    if len(found) != len(ids):
        return None
    return [found[question_id] for question_id in ids]


def _selected_answers(questions):
    selected = {}
    missing = []
    for question in questions:
        value = (request.form.get(f"answer_{question.id}") or "").strip().upper()
        selected[question.id] = value
        if value not in ("A", "B", "C", "D"):
            missing.append(question.id)
    return selected, missing


@bp.route("/")
@role_required(UserRole.STUDENT)
def index():
    ensure_question_bank()
    subject_counts = {}
    for subject in all_subjects():
        per_level = question_counts(subject["slug"])
        subject_counts[subject["slug"]] = {
            "total": sum(per_level.values()),
            "levels": per_level,
        }

    attempts = student_attempts(current_user.id)
    return render_template(
        "skillforge/index.html",
        areas=subject_areas(),
        subject_counts=subject_counts,
        stats=overall_stats(current_user.id),
        recent_attempts=attempts[:3],
    )


@bp.route("/subject/<subject_slug>")
@role_required(UserRole.STUDENT)
def subject(subject_slug):
    subject_row = get_subject(subject_slug)
    if subject_row is None:
        abort(404)

    ensure_question_bank()
    counts = question_counts(subject_slug)
    topics = {
        level["slug"]: available_topics(subject_slug, level["slug"])
        for level in subject_row["levels"]
    }
    performance = {
        item["subject_slug"]: item
        for item in subject_performance(current_user.id)
    }
    return render_template(
        "skillforge/subject.html",
        subject=subject_row,
        area=get_area_for_subject(subject_slug),
        counts=counts,
        topics=topics,
        performance=performance.get(subject_slug),
    )


@bp.route("/practice/<subject_slug>/<level_slug>", methods=["GET", "POST"])
@role_required(UserRole.STUDENT)
def practice(subject_slug, level_slug):
    subject_row = get_subject(subject_slug)
    if subject_row is None:
        abort(404)
    level_row = get_level(subject_row, level_slug)
    if level_row is None:
        abort(404)

    topic = (request.args.get("topic") or request.form.get("topic") or "").strip() or None
    ensure_pair_question_bank(subject_slug, level_slug)

    if request.method == "POST":
        ids = _parse_question_ids(request.form.get("question_ids"))
        questions = _questions_by_ids(ids, subject_slug, level_slug)
        if questions is None:
            flash(
                "That practice session expired or was changed. Please start again.",
                "warning",
            )
            return redirect(
                url_for(
                    "skillforge.practice",
                    subject_slug=subject_slug,
                    level_slug=level_slug,
                    topic=topic,
                )
            )
        if len(questions) < MIN_PRACTICE_QUESTIONS:
            flash(
                f"That session contained only {len(questions)} questions. "
                f"SkillForge needs at least {MIN_PRACTICE_QUESTIONS} per session, "
                "so a fresh full session was prepared.",
                "warning",
            )
            return redirect(
                url_for(
                    "skillforge.practice",
                    subject_slug=subject_slug,
                    level_slug=level_slug,
                    topic=topic,
                )
            )

        selected, missing = _selected_answers(questions)
        if missing:
            flash("Please choose an answer for every question.", "danger")
        else:
            attempt = create_attempt(
                student_id=current_user.id,
                questions=questions,
                selected=selected,
                subject_slug=subject_slug,
                subject_name=subject_row["name"],
                level_slug=level_slug,
                level_name=level_row["name"],
                topic=topic,
                mode="practice",
            )
            flash(
                f"Practice saved. You scored {attempt.score} out of "
                f"{attempt.total_questions}.",
                "success",
            )
            return redirect(
                url_for("skillforge.attempt_result", attempt_id=attempt.id)
            )

        first_unanswered = next(
            (
                index
                for index, question in enumerate(questions)
                if not selected.get(question.id)
            ),
            0,
        )
        return render_template(
            "skillforge/practice.html",
            subject=subject_row,
            level=level_row,
            questions=questions,
            selected=selected,
            topic=topic,
            topics=available_topics(subject_slug, level_slug),
            mode="practice",
            session_info=_session_meta(questions),
            first_unanswered=first_unanswered,
        )

    questions, info = select_practice_questions(
        current_user.id,
        subject_slug,
        level_slug,
        topic=topic,
        size=DEFAULT_PRACTICE_QUESTIONS,
    )
    if topic and info["topic_focus"] == 0:
        flash("No questions matched that topic, so the full level was loaded.", "info")
        topic = None
        questions, info = select_practice_questions(
            current_user.id,
            subject_slug,
            level_slug,
            topic=None,
            size=DEFAULT_PRACTICE_QUESTIONS,
        )

    session = _session_meta(questions, info)
    error_message = None
    if not session["complete"]:
        error_message = (
            f"Only {len(questions)} question(s) are available for this level. "
            f"A session needs at least {MIN_PRACTICE_QUESTIONS}. "
            "No incomplete session has been started."
        )

    return render_template(
        "skillforge/practice.html",
        subject=subject_row,
        level=level_row,
        questions=questions if session["complete"] else [],
        selected={},
        topic=topic,
        topics=available_topics(subject_slug, level_slug),
        mode="practice",
        session_info=session,
        first_unanswered=0,
        error_message=error_message,
    )


@bp.route("/daily", methods=["GET", "POST"])
@role_required(UserRole.STUDENT)
def daily():
    ensure_question_bank()

    if request.method == "POST":
        ids = _parse_question_ids(request.form.get("question_ids"))
        questions = _questions_by_ids(ids)
        if questions is None:
            flash(
                "That daily practice session expired. Please start a new one.",
                "warning",
            )
            return redirect(url_for("skillforge.daily"))
        if len(questions) < MIN_PRACTICE_QUESTIONS:
            flash(
                f"That daily session contained only {len(questions)} questions. "
                f"A daily session needs at least {MIN_PRACTICE_QUESTIONS}; "
                "a fresh one was prepared.",
                "warning",
            )
            return redirect(url_for("skillforge.daily"))

        selected, missing = _selected_answers(questions)
        if missing:
            flash("Please choose an answer for every question.", "danger")
        else:
            attempt = create_attempt(
                student_id=current_user.id,
                questions=questions,
                selected=selected,
                subject_slug="daily",
                subject_name="Daily Practice",
                level_slug="mixed",
                level_name="Mixed subjects",
                mode="daily",
            )
            flash(
                f"Daily practice saved. You scored {attempt.score} out of "
                f"{attempt.total_questions}.",
                "success",
            )
            return redirect(
                url_for("skillforge.attempt_result", attempt_id=attempt.id)
            )

        first_unanswered = next(
            (
                index
                for index, question in enumerate(questions)
                if not selected.get(question.id)
            ),
            0,
        )
        return render_template(
            "skillforge/practice.html",
            subject={"name": "Daily Practice", "slug": "daily"},
            level={"name": "Mixed subjects", "slug": "mixed"},
            area={"name": "SkillForge"},
            questions=questions,
            selected=selected,
            topic=None,
            topics=[],
            mode="daily",
            session_info=_session_meta(questions),
            first_unanswered=first_unanswered,
        )

    questions = get_daily_questions(limit=DEFAULT_PRACTICE_QUESTIONS)
    session = _session_meta(questions)
    error_message = None
    if not session["complete"]:
        error_message = (
            f"Only {len(questions)} daily question(s) are available. "
            f"A session needs at least {MIN_PRACTICE_QUESTIONS}. "
            "No incomplete session has been started."
        )
    return render_template(
        "skillforge/practice.html",
        subject={"name": "Daily Practice", "slug": "daily"},
        level={"name": "Mixed subjects", "slug": "mixed"},
        area={"name": "SkillForge"},
        questions=questions if session["complete"] else [],
        selected={},
        topic=None,
        topics=[],
        mode="daily",
        session_info=session,
        first_unanswered=0,
        error_message=error_message,
    )


@bp.route("/history")
@role_required(UserRole.STUDENT)
def history():
    attempts = student_attempts(current_user.id)
    return render_template(
        "skillforge/history.html",
        attempts=attempts,
        stats=overall_stats(current_user.id),
    )


@bp.route("/attempts/<int:attempt_id>")
@role_required(UserRole.STUDENT)
def attempt_result(attempt_id):
    attempt = student_attempt_or_404(current_user.id, attempt_id)
    return render_template("skillforge/attempt_result.html", attempt=attempt)


@bp.route("/progress")
@role_required(UserRole.STUDENT)
def progress():
    attempts = student_attempts(current_user.id)
    return render_template(
        "skillforge/progress.html",
        attempts=attempts[:8],
        stats=overall_stats(current_user.id),
        subjects=subject_performance(current_user.id),
        levels=level_performance(current_user.id),
    )
