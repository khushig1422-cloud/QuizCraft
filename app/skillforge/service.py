"""SkillForge practice, progress and sample-bank services."""

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import func

from ..extensions import db
from ..models import SkillForgeAnswer, SkillForgeAttempt, SkillForgeQuestion
from .catalog import all_subjects, get_level, get_subject, subject_level_pairs
from .sample_data import SAMPLE_QUESTIONS

# A practice session must always be substantial. Fifteen is the default shown
# to students; ten is the hard minimum accepted from a submitted session.
SESSION_SIZE = 15
MIN_SESSION_SIZE = 10


def _normalise_prompt(prompt):
    return " ".join((prompt or "").split()).strip().lower()


def question_fingerprint(subject_slug, level_slug, prompt):
    value = f"{subject_slug}|{level_slug}|{_normalise_prompt(prompt)}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc(value):
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _utc_date(value):
    value = _utc(value)
    return value.date() if value else None


def seed_sample_questions():
    """Insert missing built-in questions. Safe to run repeatedly."""
    created = 0
    skipped = 0

    for key, items in SAMPLE_QUESTIONS.items():
        subject_slug, level_slug = key.split("/", 1)
        subject = get_subject(subject_slug)
        level = get_level(subject, level_slug)
        if not subject or not level:
            raise ValueError(f"Unknown catalog pair in sample data: {key}")

        for topic, prompt, options, correct, explanation in items:
            if len(options) != 4 or correct not in "ABCD":
                raise ValueError(f"Invalid sample question for {key}: {prompt}")
            fingerprint = question_fingerprint(subject_slug, level_slug, prompt)
            existing = SkillForgeQuestion.query.filter_by(
                fingerprint=fingerprint
            ).first()
            if existing is not None:
                skipped += 1
                continue
            db.session.add(
                SkillForgeQuestion(
                    subject_slug=subject_slug,
                    subject_name=subject["name"],
                    level_slug=level_slug,
                    level_name=level["name"],
                    topic=topic,
                    prompt=prompt.strip(),
                    option_a=options[0],
                    option_b=options[1],
                    option_c=options[2],
                    option_d=options[3],
                    correct_option=correct,
                    explanation=explanation.strip(),
                    source="sample",
                    fingerprint=fingerprint,
                    is_active=True,
                )
            )
            created += 1

    db.session.commit()
    return {"created": created, "skipped": skipped}


def get_questions(subject_slug, level_slug, topic=None, limit=SESSION_SIZE):
    query = SkillForgeQuestion.query.filter_by(
        subject_slug=subject_slug,
        level_slug=level_slug,
        is_active=True,
    )
    if topic:
        query = query.filter(SkillForgeQuestion.topic == topic)
    return query.order_by(func.random()).limit(limit).all()


def recent_question_ids(student_id, subject_slug, level_slug):
    """Question ids from the student's latest attempt for this exact pair."""
    attempt = (
        SkillForgeAttempt.query.filter_by(
            student_id=student_id,
            subject_slug=subject_slug,
            level_slug=level_slug,
            mode="practice",
        )
        .order_by(SkillForgeAttempt.completed_at.desc())
        .first()
    )
    if attempt is None:
        return set()
    return {
        answer.question_id
        for answer in attempt.answers
        if answer.question_id is not None
    }


def _shuffled_with_recent_last(pool, recent_ids):
    """Random order, but unseen questions come before recently seen ones."""
    unseen = [question for question in pool if question.id not in recent_ids]
    seen = [question for question in pool if question.id in recent_ids]
    random.shuffle(unseen)
    random.shuffle(seen)
    return unseen + seen


def select_practice_questions(
    student_id,
    subject_slug,
    level_slug,
    topic=None,
    size=SESSION_SIZE,
):
    """Build one session strictly from the chosen subject and level.

    Topic questions are preferred. If a topic does not have enough questions
    for a full session, the remainder is topped up from the same subject and
    level only, and ``topic_supplemented`` tells the UI to explain that
    transparently. Questions from the student's latest attempt for the same
    pair are used last so repeated sessions feel fresh when the bank is large
    enough.
    """
    bank = (
        SkillForgeQuestion.query.filter_by(
            subject_slug=subject_slug,
            level_slug=level_slug,
            is_active=True,
        )
        .order_by(SkillForgeQuestion.id)
        .all()
    )
    recent_ids = recent_question_ids(student_id, subject_slug, level_slug)

    chosen = []
    topic_focus = 0
    if topic:
        topic_pool = [question for question in bank if question.topic == topic]
        chosen = _shuffled_with_recent_last(topic_pool, recent_ids)[:size]
        topic_focus = len(chosen)

    if len(chosen) < size:
        used_ids = {question.id for question in chosen}
        remainder = [
            question for question in bank if question.id not in used_ids
        ]
        chosen.extend(
            _shuffled_with_recent_last(remainder, recent_ids)[
                : size - len(chosen)
            ]
        )

    random.shuffle(chosen)
    return chosen, {
        "available": len(bank),
        "requested": size,
        "topic_focus": topic_focus,
        "topic_supplemented": bool(topic and topic_focus < size),
        "from_recent_attempt": sum(
            1 for question in chosen if question.id in recent_ids
        ),
    }


def get_daily_questions(limit=SESSION_SIZE):
    return (
        SkillForgeQuestion.query.filter_by(is_active=True)
        .order_by(func.random())
        .limit(limit)
        .all()
    )


def question_counts(subject_slug):
    rows = (
        db.session.query(
            SkillForgeQuestion.level_slug,
            func.count(SkillForgeQuestion.id),
        )
        .filter(
            SkillForgeQuestion.subject_slug == subject_slug,
            SkillForgeQuestion.is_active.is_(True),
        )
        .group_by(SkillForgeQuestion.level_slug)
        .all()
    )
    return {level_slug: count for level_slug, count in rows}


def available_topics(subject_slug, level_slug):
    rows = (
        db.session.query(SkillForgeQuestion.topic)
        .filter(
            SkillForgeQuestion.subject_slug == subject_slug,
            SkillForgeQuestion.level_slug == level_slug,
            SkillForgeQuestion.is_active.is_(True),
            SkillForgeQuestion.topic.isnot(None),
        )
        .distinct()
        .order_by(SkillForgeQuestion.topic)
        .all()
    )
    return [row[0] for row in rows if row[0]]


def create_attempt(
    student_id,
    questions,
    selected,
    subject_slug,
    subject_name,
    level_slug,
    level_name,
    topic=None,
    mode="practice",
):
    attempt = SkillForgeAttempt(
        student_id=student_id,
        subject_slug=subject_slug,
        subject_name=subject_name,
        level_slug=level_slug,
        level_name=level_name,
        topic=topic,
        mode=mode,
        total_questions=len(questions),
    )

    score = 0
    for question in questions:
        chosen = selected.get(question.id, "").upper()
        is_correct = chosen == question.correct_option
        if is_correct:
            score += 1
        attempt.answers.append(
            SkillForgeAnswer(
                question_id=question.id,
                question_prompt=question.prompt,
                options_snapshot=json.dumps(
                    {letter: text for letter, text in question.option_items}
                ),
                selected_option=chosen,
                correct_option=question.correct_option,
                explanation=question.explanation,
                is_correct=is_correct,
            )
        )

    attempt.score = score
    db.session.add(attempt)
    db.session.commit()
    return attempt


def student_attempts(student_id):
    return (
        SkillForgeAttempt.query.filter_by(student_id=student_id)
        .order_by(SkillForgeAttempt.completed_at.desc())
        .all()
    )


def student_attempt_or_404(student_id, attempt_id):
    return SkillForgeAttempt.query.filter_by(
        id=attempt_id, student_id=student_id
    ).first_or_404()


def overall_stats(student_id):
    attempts = student_attempts(student_id)
    percentages = [attempt.percentage for attempt in attempts]
    return {
        "attempts": len(attempts),
        "average": round(sum(percentages) / len(percentages)) if percentages else None,
        "best": max(percentages) if percentages else None,
        "streak": practice_streak(student_id),
        "questions_answered": sum(attempt.total_questions for attempt in attempts),
        "correct_answers": sum(attempt.score for attempt in attempts),
    }


def practice_streak(student_id):
    """Consecutive days with at least one practice attempt."""
    rows = (
        db.session.query(SkillForgeAttempt.completed_at)
        .filter(SkillForgeAttempt.student_id == student_id)
        .order_by(SkillForgeAttempt.completed_at.desc())
        .all()
    )
    practice_dates = {_utc_date(row[0]) for row in rows}
    practice_dates.discard(None)
    if not practice_dates:
        return 0

    today = datetime.now(timezone.utc).date()
    cursor = today if today in practice_dates else today - timedelta(days=1)
    if cursor not in practice_dates:
        return 0

    streak = 0
    while cursor in practice_dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def subject_performance(student_id):
    """Subject-wise attempts and accuracy for one student only."""
    rows = (
        db.session.query(
            SkillForgeAttempt.subject_slug,
            SkillForgeAttempt.subject_name,
            func.count(SkillForgeAttempt.id),
            func.coalesce(func.sum(SkillForgeAttempt.score), 0),
            func.coalesce(func.sum(SkillForgeAttempt.total_questions), 0),
        )
        .filter(
            SkillForgeAttempt.student_id == student_id,
            SkillForgeAttempt.mode == "practice",
        )
        .group_by(
            SkillForgeAttempt.subject_slug,
            SkillForgeAttempt.subject_name,
        )
        .all()
    )
    values = {
        subject_slug: {
            "subject_slug": subject_slug,
            "subject_name": subject_name,
            "attempts": attempts,
            "correct": int(correct),
            "total": int(total),
            "accuracy": round(correct * 100 / total) if total else 0,
        }
        for subject_slug, subject_name, attempts, correct, total in rows
    }

    ordered = []
    for subject in all_subjects():
        item = values.get(subject["slug"])
        if item:
            ordered.append(item)
    return ordered


def total_active_questions():
    return SkillForgeQuestion.query.filter_by(is_active=True).count()


def _pairs_below_minimum(minimum=SESSION_SIZE):
    rows = (
        db.session.query(
            SkillForgeQuestion.subject_slug,
            SkillForgeQuestion.level_slug,
            func.count(SkillForgeQuestion.id),
        )
        .filter(SkillForgeQuestion.is_active.is_(True))
        .group_by(
            SkillForgeQuestion.subject_slug,
            SkillForgeQuestion.level_slug,
        )
        .all()
    )
    counts = {
        (subject_slug, level_slug): count
        for subject_slug, level_slug, count in rows
    }
    return [
        (subject, level)
        for subject, level in subject_level_pairs()
        if counts.get((subject["slug"], level["slug"]), 0) < minimum
    ]


def ensure_question_bank(minimum=SESSION_SIZE):
    """Seed every catalog pair up to a full session where samples are missing.

    This is idempotent and additive: existing questions (including AI-created
    ones) are left untouched.
    """
    missing = _pairs_below_minimum(minimum)
    if not missing:
        return {"created": 0, "skipped": 0}

    current_app.logger.info(
        "SkillForge: %s subject/level pair(s) are below %s questions; "
        "ensuring the labelled sample bank is complete.",
        len(missing),
        minimum,
    )
    return seed_sample_questions()


def _try_ai_topup(subject_slug, level_slug, minimum):
    """Best-effort AI top-up. Never breaks a page when no provider is set."""
    try:
        from .ai import generate_for_pair

        return generate_for_pair(
            subject_slug, level_slug, count=minimum, only_if_short=True
        )
    except Exception as exc:  # pragma: no cover - defensive for live providers
        current_app.logger.warning(
            "SkillForge AI top-up for %s/%s failed: %s",
            subject_slug,
            level_slug,
            exc,
        )
        return None


def ensure_pair_question_bank(subject_slug, level_slug, minimum=SESSION_SIZE):
    """Guarantee enough questions for one exact subject/level pair.

    Sample questions are added first. If the pair is still short and an AI
    provider is configured, one generation attempt is made. The caller can
    inspect the returned count to avoid silently starting an incomplete set.
    """
    current = question_count_for_pair(subject_slug, level_slug)
    if current >= minimum:
        return {"created": 0, "skipped": 0, "ai": None, "count": current}

    seeded = seed_sample_questions()
    current = question_count_for_pair(subject_slug, level_slug)
    ai_report = None
    if current < minimum:
        ai_report = _try_ai_topup(subject_slug, level_slug, minimum)
        current = question_count_for_pair(subject_slug, level_slug)

    return {
        "created": seeded["created"],
        "skipped": seeded["skipped"],
        "ai": ai_report,
        "count": current,
    }


def random_topic_for(subject_slug, level_slug):
    topics = available_topics(subject_slug, level_slug)
    return random.choice(topics) if topics else None


def validate_question_payload(payload):
    """Validate one generated question before it enters the bank."""
    if not isinstance(payload, dict):
        return None
    prompt = (payload.get("prompt") or "").strip()
    options = payload.get("options") or []
    correct = (payload.get("correct") or "").strip().upper()
    explanation = (payload.get("explanation") or "").strip()
    topic = (payload.get("topic") or "").strip() or None
    if not isinstance(options, list) or len(options) != 4:
        return None
    cleaned_options = [str(option).strip() for option in options]
    if len(prompt) < 12 or any(not option for option in cleaned_options):
        return None
    if len(set(cleaned_options)) != 4:
        return None
    if correct not in ("A", "B", "C", "D"):
        return None
    if len(explanation) < 12:
        return None
    return {
        "topic": topic,
        "prompt": prompt,
        "options": cleaned_options,
        "correct": correct,
        "explanation": explanation,
    }


def question_count_for_pair(subject_slug, level_slug):
    return SkillForgeQuestion.query.filter_by(
        subject_slug=subject_slug,
        level_slug=level_slug,
        is_active=True,
    ).count()


def catalog_pairs():
    return subject_level_pairs()


def recent_attempts(student_id, limit=3):
    return student_attempts(student_id)[:limit]


def level_performance(student_id):
    """Per-level accuracy for the progress page."""
    rows = (
        db.session.query(
            SkillForgeAttempt.subject_slug,
            SkillForgeAttempt.subject_name,
            SkillForgeAttempt.level_slug,
            SkillForgeAttempt.level_name,
            func.count(SkillForgeAttempt.id),
            func.coalesce(func.sum(SkillForgeAttempt.score), 0),
            func.coalesce(func.sum(SkillForgeAttempt.total_questions), 0),
        )
        .filter(SkillForgeAttempt.student_id == student_id)
        .group_by(
            SkillForgeAttempt.subject_slug,
            SkillForgeAttempt.subject_name,
            SkillForgeAttempt.level_slug,
            SkillForgeAttempt.level_name,
        )
        .all()
    )

    values = {}
    for subject_slug, subject_name, level_slug, level_name, attempts, correct, total in rows:
        values[(subject_slug, level_slug)] = {
            "subject_slug": subject_slug,
            "subject_name": subject_name,
            "level_slug": level_slug,
            "level_name": level_name,
            "attempts": attempts,
            "correct": int(correct),
            "total": int(total),
            "accuracy": round(correct * 100 / total) if total else 0,
        }

    ordered = []
    for subject in all_subjects():
        for level in subject["levels"]:
            item = values.get((subject["slug"], level["slug"]))
            if item:
                ordered.append(item)
    return ordered


def _build_question(subject, level, payload, source, fingerprint):
    return SkillForgeQuestion(
        subject_slug=subject["slug"],
        subject_name=subject["name"],
        level_slug=level["slug"],
        level_name=level["name"],
        topic=payload.get("topic"),
        prompt=payload["prompt"],
        option_a=payload["options"][0],
        option_b=payload["options"][1],
        option_c=payload["options"][2],
        option_d=payload["options"][3],
        correct_option=payload["correct"],
        explanation=payload["explanation"],
        source=source,
        fingerprint=fingerprint,
        is_active=True,
    )


def insert_generated_question(subject, level, payload, source="ai"):
    """Insert one validated generated question, skipping duplicates."""
    fingerprint = question_fingerprint(
        subject["slug"], level["slug"], payload["prompt"]
    )
    existing = SkillForgeQuestion.query.filter_by(fingerprint=fingerprint).first()
    if existing is not None:
        return None

    question = _build_question(subject, level, payload, source, fingerprint)
    db.session.add(question)
    db.session.commit()
    return question


def insert_generated_batch(subject, level, payloads, source="ai"):
    """Validate-once batch insert: duplicates never create partial rows.

    The AI layer validates and de-duplicates a complete batch before calling
    this function. Any fingerprint already present in the database is skipped,
    and the batch is committed in a single transaction.
    """
    created = 0
    duplicates = 0
    seen = set()

    for payload in payloads:
        fingerprint = question_fingerprint(
            subject["slug"], level["slug"], payload["prompt"]
        )
        if fingerprint in seen:
            duplicates += 1
            continue
        seen.add(fingerprint)
        existing = SkillForgeQuestion.query.filter_by(
            fingerprint=fingerprint
        ).first()
        if existing is not None:
            duplicates += 1
            continue
        db.session.add(
            _build_question(subject, level, payload, source, fingerprint)
        )
        created += 1

    if created:
        db.session.commit()
    return {"created": created, "duplicates": duplicates}
