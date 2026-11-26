"""SkillForge independent practice tests (temporary in-memory database)."""

import re

from app.extensions import db
from app.models import (
    AccountStatus,
    Classroom,
    ClassroomMember,
    SkillForgeAnswer,
    SkillForgeAttempt,
    SkillForgeQuestion,
    User,
    UserRole,
)
from app.skillforge.ai import refresh_question_bank
from app.skillforge.catalog import all_subjects, subject_level_pairs
from app.skillforge.service import (
    MIN_SESSION_SIZE,
    SESSION_SIZE,
    ensure_question_bank,
)

STUDENT_PASSWORD = "StudentPass123"
TEACHER_PASSWORD = "TeacherPass123"


def make_user(name, email, role, password):
    user = User(name=name, email=email, role=role, status=AccountStatus.ACTIVE)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def make_student(email="student@example.com", name="Ava Student"):
    return make_user(name, email, UserRole.STUDENT, STUDENT_PASSWORD)


def make_teacher(email="teacher@example.com", name="Tom Teacher"):
    return make_user(name, email, UserRole.TEACHER, TEACHER_PASSWORD)


def login_student(client, email="student@example.com", password=STUDENT_PASSWORD):
    return client.post(
        "/login/student",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def make_classroom(teacher, code="SCIENCE8"):
    classroom = Classroom(
        teacher_id=teacher.id,
        name="Science 8B",
        subject="Science",
        grade_level="Grade 8",
        description="A friendly science class.",
        code=code,
    )
    db.session.add(classroom)
    db.session.commit()
    return classroom


def pair_questions(subject_slug, level_slug):
    ensure_question_bank()
    return (
        SkillForgeQuestion.query.filter_by(
            subject_slug=subject_slug,
            level_slug=level_slug,
            is_active=True,
        )
        .order_by(SkillForgeQuestion.id)
        .all()
    )


def practice_payload(questions, all_correct=True):
    data = {
        "question_ids": ",".join(str(question.id) for question in questions),
    }
    for index, question in enumerate(questions):
        if all_correct:
            data[f"answer_{question.id}"] = question.correct_option
        else:
            data[f"answer_{question.id}"] = "A" if question.correct_option != "A" else "B"
    return data


# ----------------------------------------------------------------------
# Catalog / access
# ----------------------------------------------------------------------
def test_catalog_contains_every_required_subject_and_level():
    subjects = {subject["slug"]: subject for subject in all_subjects()}

    for slug in ("physics", "chemistry", "mathematics", "dsa", "python", "cpp", "java"):
        assert slug in subjects

    for slug in ("physics", "chemistry"):
        level_slugs = [level["slug"] for level in subjects[slug]["levels"]]
        assert level_slugs == ["class-10", "class-11", "class-12", "level-up"]

    maths_levels = [level["slug"] for level in subjects["mathematics"]["levels"]]
    assert "level-up" not in maths_levels
    assert maths_levels[:3] == ["class-10", "class-11", "class-12"]
    assert {"maths-2", "discrete-mathematics", "maths-3", "basic-mathematics"} <= set(
        maths_levels
    )

    for slug in ("dsa", "python", "cpp", "java"):
        assert [level["slug"] for level in subjects[slug]["levels"]] == [
            "basic",
            "average",
            "hard",
            "level-up",
            "problem-solving",
        ]

    # Every catalog pair has built-in questions so the feature is usable.
    assert len(subject_level_pairs()) == 35


def test_independent_student_can_use_skillforge_without_a_classroom(client, app):
    make_student()
    login_student(client)

    page = client.get("/skillforge/")
    assert page.status_code == 200
    assert b"SkillForge practice" in page.data
    assert b"Physics" in page.data
    assert b"Programming / Computer Science" in page.data
    assert b"Join classroom" in page.data  # classroom option remains visible

    # Opening SkillForge seeds the labelled sample bank: 15 per pair × 35 pairs.
    assert SkillForgeQuestion.query.filter_by(source="sample").count() == 525


def test_classroom_student_also_has_skillforge(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher)
    db.session.add(ClassroomMember(classroom_id=classroom.id, student_id=student.id))
    db.session.commit()

    login_student(client)
    assert client.get("/skillforge/").status_code == 200
    assert client.get("/skillforge/subject/physics").status_code == 200


def test_teacher_and_anonymous_cannot_use_skillforge(client, app):
    make_teacher()
    client.post(
        "/login/teacher",
        data={"email": "teacher@example.com", "password": TEACHER_PASSWORD},
    )
    assert client.get("/skillforge/").status_code == 403
    client.post("/logout")

    response = client.get("/skillforge/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


# ----------------------------------------------------------------------
# Subject and level selection
# ----------------------------------------------------------------------
def test_subject_page_shows_required_levels(client, app):
    make_student()
    login_student(client)

    physics = client.get("/skillforge/subject/physics")
    assert physics.status_code == 200
    for label in (b"Class 10", b"Class 11", b"Class 12", b"Level Up"):
        assert label in physics.data

    maths = client.get("/skillforge/subject/mathematics")
    assert maths.status_code == 200
    assert b"Maths 2" in maths.data
    assert b"Discrete Mathematics" in maths.data
    assert b"Basic Mathematics" in maths.data
    assert b"Level Up" not in maths.data

    python = client.get("/skillforge/subject/python")
    assert python.status_code == 200
    for label in (b"Basic", b"Average", b"Hard", b"Level Up", b"Problem Solving"):
        assert label in python.data

    assert client.get("/skillforge/subject/not-a-subject").status_code == 404


def test_unknown_level_returns_404(client, app):
    make_student()
    login_student(client)
    assert client.get("/skillforge/practice/physics/maths-2").status_code == 404


# ----------------------------------------------------------------------
# Practice attempts and scoring
# ----------------------------------------------------------------------
def test_practice_scores_and_saves_separately(client, app):
    student = make_student()
    login_student(client)

    page = client.get("/skillforge/practice/physics/class-10")
    assert page.status_code == 200
    assert b"Submit practice" in page.data

    questions = pair_questions("physics", "class-10")
    assert len(questions) == 15

    response = client.post(
        "/skillforge/practice/physics/class-10",
        data=practice_payload(questions, all_correct=True),
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "/skillforge/attempts/" in response.headers["Location"]

    attempt = SkillForgeAttempt.query.filter_by(student_id=student.id).one()
    assert attempt.subject_slug == "physics"
    assert attempt.mode == "practice"
    assert attempt.score == 15
    assert attempt.total_questions == 15
    assert attempt.percentage == 100
    assert len(attempt.answers) == 15
    assert all(answer.is_correct for answer in attempt.answers)
    assert SkillForgeAnswer.query.count() == 15

    # Nothing leaked into the classroom quiz tables.
    from app.models import QuizAttempt

    assert QuizAttempt.query.count() == 0

    result = client.get(response.headers["Location"])
    assert result.status_code == 200
    assert b"100%" in result.data
    assert b"Explanation" in result.data
    assert b"Correct answer" in result.data


def test_wrong_answers_are_scored_and_explained(client, app):
    student = make_student()
    login_student(client)
    questions = pair_questions("chemistry", "class-10")

    response = client.post(
        "/skillforge/practice/chemistry/class-10",
        data=practice_payload(questions, all_correct=False),
        follow_redirects=True,
    )
    assert response.status_code == 200
    attempt = SkillForgeAttempt.query.filter_by(student_id=student.id).one()
    assert attempt.score == 0
    assert b"0%" in response.data
    assert b"Explanation" in response.data


def test_practice_requires_every_answer(client, app):
    make_student()
    login_student(client)
    questions = pair_questions("python", "basic")

    partial = practice_payload(questions)
    partial.pop(f"answer_{questions[0].id}")
    response = client.post(
        "/skillforge/practice/python/basic",
        data=partial,
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert b"Please choose an answer for every question." in response.data
    assert SkillForgeAttempt.query.count() == 0


def test_practice_rejects_tampered_question_ids(client, app):
    make_student()
    login_student(client)

    other = pair_questions("physics", "class-12")
    data = {
        "question_ids": ",".join(str(question.id) for question in other),
    }
    for question in other:
        data[f"answer_{question.id}"] = question.correct_option

    response = client.post(
        "/skillforge/practice/physics/class-10",
        data=data,
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"expired or was changed" in response.data
    assert SkillForgeAttempt.query.count() == 0


def test_daily_practice_is_saved_as_daily_mode(client, app):
    student = make_student()
    login_student(client)

    page = client.get("/skillforge/daily")
    assert page.status_code == 200
    assert b"Daily Practice" in page.data

    questions = (
        SkillForgeQuestion.query.filter_by(is_active=True)
        .order_by(SkillForgeQuestion.id)
        .limit(15)
        .all()
    )
    response = client.post(
        "/skillforge/daily",
        data=practice_payload(questions),
        follow_redirects=False,
    )
    assert response.status_code == 302

    attempt = SkillForgeAttempt.query.filter_by(student_id=student.id).one()
    assert attempt.mode == "daily"
    assert attempt.is_daily
    assert attempt.score == len(questions)


# ----------------------------------------------------------------------
# History, progress and ownership
# ----------------------------------------------------------------------
def test_history_and_result_are_private_to_the_student(client, app):
    first = make_student()
    second = make_student(email="second@example.com", name="Ben Student")
    login_student(client)

    questions = pair_questions("java", "basic")
    client.post(
        "/skillforge/practice/java/basic",
        data=practice_payload(questions),
        follow_redirects=False,
    )
    attempt = SkillForgeAttempt.query.filter_by(student_id=first.id).one()

    history = client.get("/skillforge/history")
    assert history.status_code == 200
    assert f"/skillforge/attempts/{attempt.id}".encode() in history.data
    assert b"No practice history yet" not in history.data

    client.post("/logout")
    login_student(client, email=second.email)
    other_history = client.get("/skillforge/history")
    assert f"/skillforge/attempts/{attempt.id}".encode() not in other_history.data
    assert client.get(f"/skillforge/attempts/{attempt.id}").status_code == 404


def test_progress_page_shows_subject_performance(client, app):
    make_student()
    login_student(client)

    questions = pair_questions("dsa", "basic")
    client.post(
        "/skillforge/practice/dsa/basic",
        data=practice_payload(questions),
        follow_redirects=False,
    )

    page = client.get("/skillforge/progress")
    assert page.status_code == 200
    assert b"Subject-wise performance" in page.data
    assert b"DSA" in page.data
    assert b"Level breakdown" in page.data
    assert b"100%" in page.data


def test_skillforge_results_do_not_mix_with_classroom_results(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher)
    db.session.add(ClassroomMember(classroom_id=classroom.id, student_id=student.id))
    db.session.commit()

    login_student(client)
    questions = pair_questions("physics", "class-10")
    client.post(
        "/skillforge/practice/physics/class-10",
        data=practice_payload(questions),
        follow_redirects=False,
    )

    # Classroom history is still empty and SkillForge history has the attempt.
    classroom_history = client.get("/student/history")
    assert b"No quiz attempts" in classroom_history.data or b"Your quiz history" in classroom_history.data
    assert b"Physics" not in classroom_history.data
    assert b"/skillforge/attempts/" not in classroom_history.data

    skillforge_history = client.get("/skillforge/history")
    assert b"Physics" in skillforge_history.data

    # The classroom leaderboard ignores SkillForge practice entirely.
    leaderboard = client.get("/student/leaderboard")
    assert b"No rankings yet" in leaderboard.data


# ----------------------------------------------------------------------
# Full-size sessions (the reported bug: only 1–2 questions appeared)
# ----------------------------------------------------------------------
REQUIRED_SESSIONS = [
    ("physics", "class-11", "Physics", "Class 11"),
    ("chemistry", "class-12", "Chemistry", "Class 12"),
    ("mathematics", "discrete-mathematics", "Mathematics", "Discrete Mathematics"),
    ("python", "basic", "Python", "Basic"),
    ("dsa", "problem-solving", "DSA", "Problem Solving"),
]


def session_question_ids(page):
    match = re.search(rb'name="question_ids" value="([\d,]+)"', page.data)
    assert match is not None, "practice page did not contain a question session"
    return [int(value) for value in match.group(1).split(b",")]


def test_every_pair_has_a_full_question_bank(app):
    ensure_question_bank()

    assert len(subject_level_pairs()) == 35
    for subject, level in subject_level_pairs():
        count = SkillForgeQuestion.query.filter_by(
            subject_slug=subject["slug"],
            level_slug=level["slug"],
            is_active=True,
        ).count()
        assert count >= SESSION_SIZE, f"{subject['slug']}/{level['slug']} has {count}"

    assert SkillForgeQuestion.query.filter_by(source="sample").count() == 525


def test_required_pairs_serve_complete_fifteen_question_sessions(client, app):
    student = make_student()
    login_student(client)
    recorded = []

    for subject_slug, level_slug, subject_name, level_name in REQUIRED_SESSIONS:
        page = client.get(
            f"/skillforge/practice/{subject_slug}/{level_slug}"
        )
        assert page.status_code == 200
        assert b"Question 1 of 15" in page.data
        assert b"of 15 answered" in page.data

        ids = session_question_ids(page)
        assert len(ids) == 15
        questions = SkillForgeQuestion.query.filter(
            SkillForgeQuestion.id.in_(ids)
        ).all()
        assert len(questions) == 15
        assert all(
            question.subject_slug == subject_slug
            and question.level_slug == level_slug
            for question in questions
        )

        response = client.post(
            f"/skillforge/practice/{subject_slug}/{level_slug}",
            data=practice_payload(questions, all_correct=True),
            follow_redirects=False,
        )
        assert response.status_code == 302

        attempt = (
            SkillForgeAttempt.query.filter_by(student_id=student.id)
            .order_by(SkillForgeAttempt.id.desc())
            .first()
        )
        assert attempt.subject_slug == subject_slug
        assert attempt.level_slug == level_slug
        assert attempt.total_questions == 15
        assert attempt.score == 15
        assert len(attempt.answers) == 15
        recorded.append((attempt, subject_name, level_name))

    history = client.get("/skillforge/history")
    assert history.status_code == 200
    for attempt, subject_name, level_name in recorded:
        assert f"/skillforge/attempts/{attempt.id}".encode() in history.data
        assert subject_name.encode() in history.data
        assert level_name.encode() in history.data

    progress = client.get("/skillforge/progress")
    assert progress.status_code == 200
    for _, subject_name, _ in recorded:
        assert subject_name.encode() in progress.data


def test_incomplete_pair_never_starts_a_tiny_session(client, app):
    make_student()
    login_student(client)
    ensure_question_bank()

    questions = (
        SkillForgeQuestion.query.filter_by(
            subject_slug="python",
            level_slug="average",
            is_active=True,
        )
        .order_by(SkillForgeQuestion.id)
        .all()
    )
    for question in questions[MIN_SESSION_SIZE - 2 :]:
        question.is_active = False
    db.session.commit()

    page = client.get("/skillforge/practice/python/average")
    assert page.status_code == 200
    assert b"Not enough questions to start" in page.data
    assert b'name="question_ids"' not in page.data
    assert SkillForgeAttempt.query.count() == 0


def test_incomplete_submitted_session_is_rejected(client, app):
    student = make_student()
    login_student(client)
    questions = pair_questions("physics", "class-11")[:5]

    response = client.post(
        "/skillforge/practice/physics/class-11",
        data=practice_payload(questions),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"needs at least 10 questions" in response.data or b"needs at least" in response.data
    assert SkillForgeAttempt.query.count() == 0


def test_topic_focus_is_topped_up_only_within_the_same_subject_and_level(client, app):
    make_student()
    login_student(client)

    page = client.get("/skillforge/practice/physics/class-11?topic=Force")
    assert page.status_code == 200
    assert b"Topic focus: Force" in page.data
    assert b"Subject and level never change" in page.data

    ids = session_question_ids(page)
    assert len(ids) == 15
    questions = SkillForgeQuestion.query.filter(
        SkillForgeQuestion.id.in_(ids)
    ).all()
    assert all(
        question.subject_slug == "physics"
        and question.level_slug == "class-11"
        for question in questions
    )
    assert any(question.topic == "Force" for question in questions)
    assert sum(1 for question in questions if question.topic == "Force") < 15


# ----------------------------------------------------------------------
# AI batch contract (fake provider, no network)
# ----------------------------------------------------------------------
class FakeProvider:
    name = "fake"

    def __init__(self, items):
        self.items = items
        self.calls = 0

    def generate(self, subject, level, topic, count):
        self.calls += 1
        return [dict(item) for item in self.items[:count]]


def generated_items(count, prefix="Generated"):
    return [
        {
            "topic": "Motion",
            "prompt": f"{prefix} physics question number {index} with a unique prompt?",
            "options": ["First answer", "Second answer", "Third answer", "Fourth answer"],
            "correct": "A",
            "explanation": "A sufficiently detailed explanation for the generated answer.",
        }
        for index in range(1, count + 1)
    ]


def pair_count(subject_slug, level_slug):
    return SkillForgeQuestion.query.filter_by(
        subject_slug=subject_slug,
        level_slug=level_slug,
        is_active=True,
    ).count()


def test_ai_batch_smaller_than_fifteen_is_rejected_entirely(app):
    ensure_question_bank()
    before = pair_count("physics", "class-10")
    provider = FakeProvider(generated_items(14))

    report = refresh_question_bank(
        subject_slug="physics",
        level_slug="class-10",
        count=15,
        provider=provider,
    )

    assert report["created"] == 0
    assert report["rejected"] == 14
    assert pair_count("physics", "class-10") == before
    assert provider.calls == 1
    assert any("15 required" in message for message in report["errors"])


def test_ai_batch_with_duplicate_prompts_is_rejected(app):
    ensure_question_bank()
    before = pair_count("physics", "class-10")
    items = generated_items(15)
    items[-1]["prompt"] = items[0]["prompt"]
    provider = FakeProvider(items)

    report = refresh_question_bank(
        subject_slug="physics",
        level_slug="class-10",
        count=15,
        provider=provider,
    )

    assert report["created"] == 0
    assert pair_count("physics", "class-10") == before


def test_ai_refresh_stores_fifteen_and_skips_the_same_day(app):
    ensure_question_bank()
    before = pair_count("physics", "class-10")
    provider = FakeProvider(generated_items(15))

    first = refresh_question_bank(
        subject_slug="physics",
        level_slug="class-10",
        count=15,
        provider=provider,
    )
    assert first["created"] == 15
    assert first["duplicates"] == 0
    assert pair_count("physics", "class-10") == before + 15
    assert (
        SkillForgeQuestion.query.filter_by(
            subject_slug="physics", level_slug="class-10", source="ai"
        ).count()
        == 15
    )

    second = refresh_question_bank(
        subject_slug="physics",
        level_slug="class-10",
        count=15,
        provider=provider,
    )
    assert second["created"] == 0
    assert second["skipped"] == 1
    assert provider.calls == 1

    forced_provider = FakeProvider(generated_items(15, prefix="Forced"))
    forced = refresh_question_bank(
        subject_slug="physics",
        level_slug="class-10",
        count=15,
        provider=forced_provider,
        force=True,
    )
    assert forced["created"] == 15
    assert pair_count("physics", "class-10") == before + 30
