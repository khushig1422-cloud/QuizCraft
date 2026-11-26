"""End-to-end tests for the student dashboard, quizzes and profile."""

from app.extensions import db
from app.models import (
    AccountStatus,
    Classroom,
    ClassroomMember,
    Question,
    QuestionOption,
    Quiz,
    QuizAttempt,
    StudentProfile,
    User,
    UserRole,
)

TEACHER_PASSWORD = "TeacherPass123"
STUDENT_PASSWORD = "StudentPass123"


# ----------------------------------------------------------------------
# Fixtures and helpers
# ----------------------------------------------------------------------
def make_user(name, email, role, password=TEACHER_PASSWORD):
    user = User(
        name=name,
        email=email,
        role=role,
        status=AccountStatus.ACTIVE,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def make_teacher(email="teacher@example.com", name="Tom Teacher"):
    return make_user(name, email, UserRole.TEACHER)


def make_student(email="student@example.com", name="Ava Student"):
    return make_user(name, email, UserRole.STUDENT, STUDENT_PASSWORD)


def login_student(client, email="student@example.com", password=STUDENT_PASSWORD):
    client.post("/logout")
    return client.post(
        "/login/student",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def login_teacher(client, email="teacher@example.com"):
    client.post("/logout")
    return client.post(
        "/login/teacher",
        data={"email": email, "password": TEACHER_PASSWORD},
        follow_redirects=False,
    )


def make_classroom(teacher, name="Science 8B", code="SCIENCE8"):
    classroom = Classroom(
        teacher_id=teacher.id,
        name=name,
        subject="Science",
        grade_level="Grade 8",
        description="A friendly science class.",
        code=code,
    )
    db.session.add(classroom)
    db.session.commit()
    return classroom


def join_classroom(classroom, student):
    membership = ClassroomMember(
        classroom_id=classroom.id,
        student_id=student.id,
    )
    db.session.add(membership)
    db.session.commit()
    return membership


def make_quiz(teacher, classroom, title="Cells and their parts"):
    quiz = Quiz(
        teacher_id=teacher.id,
        classroom_id=classroom.id,
        title=title,
        description="A short quiz about cells.",
        time_limit_minutes=20,
    )
    db.session.add(quiz)
    db.session.commit()
    return quiz


def add_question(quiz, prompt, options, correct_label="A", position=1):
    question = Question(quiz_id=quiz.id, prompt=prompt, position=position)
    db.session.add(question)
    db.session.flush()

    for index, text in enumerate(options):
        label = "ABCD"[index]
        db.session.add(
            QuestionOption(
                question_id=question.id,
                label=label,
                text=text,
                is_correct=label == correct_label,
                position=index + 1,
            )
        )
    db.session.commit()
    return question


def make_two_question_quiz(teacher, classroom):
    quiz = make_quiz(teacher, classroom)
    first = add_question(
        quiz,
        "Which part controls the cell?",
        ["Nucleus", "Cell wall", "Cytoplasm", "Membrane"],
        correct_label="A",
        position=1,
    )
    second = add_question(
        quiz,
        "Which part gives the cell its shape?",
        ["Nucleus", "Cell wall", "Cytoplasm", "Membrane"],
        correct_label="B",
        position=2,
    )
    return quiz, first, second


def option_for(question, label):
    return next(option for option in question.options if option.label == label)


# ----------------------------------------------------------------------
# Dashboard
# ----------------------------------------------------------------------
def test_dashboard_has_working_action_links_and_real_stats(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher)
    join_classroom(classroom, student)
    quiz, _, _ = make_two_question_quiz(teacher, classroom)

    login_student(client)
    page = client.get("/student/dashboard")
    assert page.status_code == 200

    # All six student actions are present and point to real routes.
    for label in (
        b"Join classroom",
        b"View quizzes",
        b"Start quiz",
        b"Quiz history",
        b"Leaderboard",
        b"Profile",
    ):
        assert label in page.data

    for path in (
        b"/student/join",
        b"/student/quizzes",
        b"/student/history",
        b"/student/leaderboard",
        b"/student/profile",
    ):
        assert path in page.data

    assert b"Science 8B" in page.data
    assert quiz.title.encode() in page.data
    assert f"/student/quizzes/{quiz.id}/take".encode() in page.data

    # Real values, not the old hard-coded placeholders.
    assert b"Available quizzes" in page.data
    assert b"Quizzes attempted" in page.data
    assert b"Attempts completed" in page.data
    assert b"Average score" in page.data


def test_dashboard_handles_no_classrooms(client, app):
    make_student()
    login_student(client)

    page = client.get("/student/dashboard")
    assert page.status_code == 200
    assert b"No classrooms yet" in page.data
    assert b"No quizzes available" in page.data
    assert b"No results yet" in page.data


# ----------------------------------------------------------------------
# Joining classrooms
# ----------------------------------------------------------------------
def test_join_classroom_form_accepts_code(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher, code="ABC23456")

    login_student(client)
    response = client.post(
        "/student/join",
        data={"code": "abc23456"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/student/dashboard")
    assert ClassroomMember.query.filter_by(
        classroom_id=classroom.id, student_id=student.id
    ).count() == 1

    # Joining again is harmless and shows a message.
    again = client.post(
        "/student/join",
        data={"code": "ABC23456"},
        follow_redirects=True,
    )
    assert again.status_code == 200
    assert b"You have already joined" in again.data
    assert ClassroomMember.query.count() == 1


def test_join_classroom_form_rejects_unknown_code(client, app):
    make_student()
    login_student(client)

    response = client.post(
        "/student/join",
        data={"code": "NOPE1234"},
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert b"No classroom was found with that code" in response.data
    assert ClassroomMember.query.count() == 0


def test_join_page_renders_for_students(client, app):
    make_student()
    login_student(client)

    page = client.get("/student/join")
    assert page.status_code == 200
    assert b"Join a classroom" in page.data
    assert b'name="code"' in page.data
    assert b'name="csrf_token"' in page.data


# ----------------------------------------------------------------------
# Quiz browsing and taking
# ----------------------------------------------------------------------
def test_student_only_sees_quizzes_from_joined_classrooms(client, app):
    teacher = make_teacher()
    student = make_student()
    joined = make_classroom(teacher, name="Joined class", code="JOINED01")
    other = make_classroom(teacher, name="Other class", code="OTHER001")
    join_classroom(joined, student)

    visible = make_quiz(teacher, joined, title="Visible quiz")
    hidden = make_quiz(teacher, other, title="Hidden quiz")

    login_student(client)
    page = client.get("/student/quizzes")
    assert page.status_code == 200
    assert visible.title.encode() in page.data
    assert hidden.title.encode() not in page.data

    # Journals (quizzes) from other classrooms cannot be opened directly.
    assert client.get(f"/student/quizzes/{visible.id}").status_code == 200
    assert client.get(f"/student/quizzes/{hidden.id}").status_code == 404
    assert client.get(f"/student/quizzes/{hidden.id}/take").status_code == 404


def test_quiz_list_filters_by_classroom(client, app):
    teacher = make_teacher()
    student = make_student()
    first = make_classroom(teacher, name="First class", code="FIRST001")
    second = make_classroom(teacher, name="Second class", code="SECOND01")
    join_classroom(first, student)
    join_classroom(second, student)
    quiz_a = make_quiz(teacher, first, title="First quiz")
    quiz_b = make_quiz(teacher, second, title="Second quiz")

    login_student(client)
    page = client.get(f"/student/quizzes?classroom_id={first.id}")
    assert page.status_code == 200
    assert quiz_a.title.encode() in page.data
    assert quiz_b.title.encode() not in page.data
    assert b"is-active" in page.data


def test_student_can_take_quiz_and_score_is_saved(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher)
    join_classroom(classroom, student)
    quiz, first, second = make_two_question_quiz(teacher, classroom)

    login_student(client)

    take_page = client.get(f"/student/quizzes/{quiz.id}/take")
    assert take_page.status_code == 200
    assert b"Which part controls the cell?" in take_page.data
    assert b"Submit quiz" in take_page.data
    assert b"name=\"csrf_token\"" in take_page.data

    response = client.post(
        f"/student/quizzes/{quiz.id}/take",
        data={
            f"question_{first.id}": str(option_for(first, "A").id),
            f"question_{second.id}": str(option_for(second, "B").id),
        },
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "/student/attempts/" in response.headers["Location"]

    attempt = QuizAttempt.query.filter_by(student_id=student.id).one()
    assert attempt.score == 2
    assert attempt.total_questions == 2
    assert attempt.percentage == 100
    assert len(attempt.answers) == 2
    assert all(answer.is_correct for answer in attempt.answers)

    result = client.get(response.headers["Location"])
    assert result.status_code == 200
    assert b"2" in result.data
    assert b"100%" in result.data
    assert b"Correct" in result.data
    assert b"Your answer" in result.data


def test_quiz_submission_requires_every_answer(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher)
    join_classroom(classroom, student)
    quiz, first, _ = make_two_question_quiz(teacher, classroom)

    login_student(client)
    response = client.post(
        f"/student/quizzes/{quiz.id}/take",
        data={f"question_{first.id}": str(option_for(first, "A").id)},
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert b"Please choose an answer for every question." in response.data
    assert b"Choose an answer" in response.data
    assert QuizAttempt.query.count() == 0


def test_quiz_rejects_option_from_another_question(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher)
    join_classroom(classroom, student)
    quiz, first, second = make_two_question_quiz(teacher, classroom)

    login_student(client)
    response = client.post(
        f"/student/quizzes/{quiz.id}/take",
        data={
            f"question_{first.id}": str(option_for(second, "A").id),
            f"question_{second.id}": str(option_for(second, "B").id),
        },
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert b"Please choose an answer for every question." in response.data
    assert QuizAttempt.query.count() == 0


def test_quiz_without_questions_redirects_to_quiz_list(client, app):
    teacher = make_teacher()
    student = make_student()
    classroom = make_classroom(teacher)
    join_classroom(classroom, student)
    quiz = make_quiz(teacher, classroom)

    login_student(client)
    response = client.get(f"/student/quizzes/{quiz.id}/take", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/student/quizzes")


# ----------------------------------------------------------------------
# History, results and leaderboard
# ----------------------------------------------------------------------
def _submit_attempt(client, quiz, first, second, first_label="A", second_label="B"):
    return client.post(
        f"/student/quizzes/{quiz.id}/take",
        data={
            f"question_{first.id}": str(option_for(first, first_label).id),
            f"question_{second.id}": str(option_for(second, second_label).id),
        },
        follow_redirects=False,
    )


def test_history_lists_only_the_current_students_attempts(client, app):
    teacher = make_teacher()
    student = make_student()
    other_student = make_student(email="other@example.com", name="Other Student")
    classroom = make_classroom(teacher)
    join_classroom(classroom, student)
    join_classroom(classroom, other_student)
    quiz, first, second = make_two_question_quiz(teacher, classroom)

    login_student(client)
    _submit_attempt(client, quiz, first, second)
    mine = QuizAttempt.query.filter_by(student_id=student.id).one()

    login_student(client, email=other_student.email)
    _submit_attempt(client, quiz, first, second, first_label="B", second_label="A")
    theirs = QuizAttempt.query.filter_by(student_id=other_student.id).one()

    page = client.get("/student/history")
    assert page.status_code == 200
    assert b"Your quiz history" in page.data
    assert f"/student/attempts/{theirs.id}".encode() in page.data
    assert f"/student/attempts/{mine.id}".encode() not in page.data

    # A student cannot open another student's result.
    assert client.get(f"/student/attempts/{mine.id}").status_code == 404
    assert client.get(f"/student/attempts/{theirs.id}").status_code == 200


def test_leaderboard_ranks_by_accuracy_then_correct_answers(client, app):
    teacher = make_teacher()
    first_student = make_student(email="first@example.com", name="Ava First")
    second_student = make_student(email="second@example.com", name="Ben Second")
    third_student = make_student(email="third@example.com", name="Cara Third")

    classroom = make_classroom(teacher)
    for student in (first_student, second_student, third_student):
        join_classroom(classroom, student)

    quiz, first, second = make_two_question_quiz(teacher, classroom)

    login_student(client, email=first_student.email)
    _submit_attempt(client, quiz, first, second)  # 2/2 = 100%

    login_student(client, email=second_student.email)
    _submit_attempt(client, quiz, first, second, first_label="B", second_label="A")  # 0/2

    login_student(client, email=third_student.email)
    # 1/2 = 50% (answer one right, one wrong)
    _submit_attempt(client, quiz, first, second, second_label="A")

    page = client.get("/student/leaderboard")
    assert page.status_code == 200

    # Ignore the welcome flash above the table and only compare table rows.
    table_start = page.data.index(b"leaderboard-table")
    first_position = page.data.index(first_student.name.encode(), table_start)
    third_position = page.data.index(third_student.name.encode(), table_start)
    second_position = page.data.index(second_student.name.encode(), table_start)
    assert first_position < third_position < second_position
    assert b"You" in page.data[table_start:]


def test_leaderboard_empty_state(client, app):
    make_student()
    login_student(client)
    page = client.get("/student/leaderboard")
    assert page.status_code == 200
    assert b"No rankings yet" in page.data


# ----------------------------------------------------------------------
# Profile
# ----------------------------------------------------------------------
def test_profile_page_shows_current_details(client, app):
    student = make_student()
    student.student_profile = StudentProfile(school="Greenwood High", grade_level="8")
    db.session.commit()

    login_student(client)
    page = client.get("/student/profile")
    assert page.status_code == 200
    assert b"Your profile" in page.data
    assert b"Greenwood High" in page.data
    assert b'name="school"' in page.data
    assert b'name="current_password"' in page.data


def test_profile_updates_name_school_and_grade(client, app):
    student = make_student()
    login_student(client)

    response = client.post(
        "/student/profile",
        data={
            "name": "Ava Updated",
            "school": "Greenwood High",
            "grade_level": "Grade 9",
            "current_password": "",
            "new_password": "",
            "confirm_password": "",
        },
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/student/profile")

    db.session.refresh(student)
    assert student.name == "Ava Updated"
    assert student.student_profile.school == "Greenwood High"
    assert student.student_profile.grade_level == "Grade 9"


def test_profile_password_change_requires_current_password(client, app):
    student = make_student()
    login_student(client)

    rejected = client.post(
        "/student/profile",
        data={
            "name": student.name,
            "school": "",
            "grade_level": "",
            "current_password": "WrongPassword1",
            "new_password": "BrandNewPass123",
            "confirm_password": "BrandNewPass123",
        },
    )
    assert rejected.status_code == 200
    assert b"Your current password is not correct." in rejected.data

    db.session.refresh(student)
    assert student.check_password(STUDENT_PASSWORD)
    assert not student.check_password("BrandNewPass123")

    accepted = client.post(
        "/student/profile",
        data={
            "name": student.name,
            "school": "",
            "grade_level": "",
            "current_password": STUDENT_PASSWORD,
            "new_password": "BrandNewPass123",
            "confirm_password": "BrandNewPass123",
        },
        follow_redirects=False,
    )
    assert accepted.status_code == 302

    db.session.refresh(student)
    assert student.check_password("BrandNewPass123")

    # The new password can be used for a fresh login.
    response = login_student(client, password="BrandNewPass123")
    assert response.status_code == 302


# ----------------------------------------------------------------------
# Role and ownership protection
# ----------------------------------------------------------------------
def test_teacher_cannot_use_student_pages(client, app):
    make_teacher()
    teacher = User.query.filter_by(role=UserRole.TEACHER).one()
    classroom = make_classroom(teacher)

    login_teacher(client)
    assert client.get("/student/dashboard").status_code == 403
    assert client.get("/student/quizzes").status_code == 403
    assert client.get("/student/history").status_code == 403
    assert client.get("/student/leaderboard").status_code == 403
    assert client.get("/student/profile").status_code == 403
    assert client.get("/student/join").status_code == 403
    assert client.post(f"/student/join/{classroom.code}").status_code == 403


def test_anonymous_visitor_is_redirected_from_student_pages(client):
    for path in (
        "/student/dashboard",
        "/student/quizzes",
        "/student/history",
        "/student/leaderboard",
        "/student/profile",
        "/student/join",
    ):
        response = client.get(path)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]
