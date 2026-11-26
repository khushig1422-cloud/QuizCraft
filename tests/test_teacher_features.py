"""End-to-end tests for teacher classrooms, quizzes and questions."""

from app.extensions import db
from app.models import (
    AccountStatus,
    Classroom,
    ClassroomMember,
    Question,
    QuestionOption,
    Quiz,
    User,
    UserRole,
    generate_classroom_code,
)
from app.teacher.helpers import unique_classroom_code

TEACHER_PASSWORD = "TeacherPass123"
STUDENT_PASSWORD = "StudentPass123"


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


def login_teacher(client, email="teacher@example.com"):
    # Always start from a clean session so tests can switch accounts.
    client.post("/logout")
    return client.post(
        "/login/teacher",
        data={"email": email, "password": TEACHER_PASSWORD},
        follow_redirects=False,
    )


def login_student(client, email="student@example.com"):
    client.post("/logout")
    return client.post(
        "/login/student",
        data={"email": email, "password": STUDENT_PASSWORD},
        follow_redirects=False,
    )


def create_classroom(client, name="Science 8B", subject="Science", grade="Grade 8"):
    return client.post(
        "/teacher/classrooms/new",
        data={
            "name": name,
            "subject": subject,
            "grade_level": grade,
            "description": "A friendly science class.",
        },
        follow_redirects=False,
    )


def create_quiz(client, classroom_id, title="Cells and their parts"):
    return client.post(
        "/teacher/quizzes/new",
        data={
            "title": title,
            "classroom_id": str(classroom_id),
            "description": "A short quiz about cells.",
            "time_limit_minutes": "20",
        },
        follow_redirects=False,
    )


def create_question(client, quiz_id, prompt="Which part controls the cell?"):
    return client.post(
        f"/teacher/quizzes/{quiz_id}/questions/new",
        data={
            "prompt": prompt,
            "option_a": "Nucleus",
            "option_b": "Cell wall",
            "option_c": "Cytoplasm",
            "option_d": "Membrane",
            "correct_option": "a",
            "explanation": "The nucleus contains the cell's DNA.",
        },
        follow_redirects=False,
    )


# ----------------------------------------------------------------------
# Classroom creation
# ----------------------------------------------------------------------
def test_classroom_code_generator_is_safe_and_unique(app):
    codes = {generate_classroom_code() for _ in range(50)}
    assert len(codes) == 50
    for code in codes:
        assert len(code) == 8
        assert code.isupper() or code.isdigit()
        assert not set(code) & set("01IO")

    # An existing code is never handed out again.
    teacher = make_teacher()
    existing = Classroom(teacher_id=teacher.id, name="Existing", code="AAAAAAAA")
    db.session.add(existing)
    db.session.commit()

    generated = unique_classroom_code()
    assert generated != "AAAAAAAA"


def test_teacher_creates_classroom_with_unique_code(client, app):
    teacher = make_teacher()
    login_teacher(client)

    response = create_classroom(client)
    assert response.status_code == 302
    assert "/teacher/classrooms/" in response.headers["Location"]

    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()
    assert classroom.name == "Science 8B"
    assert classroom.subject == "Science"
    assert classroom.grade_level == "Grade 8"
    assert len(classroom.code) == 8
    assert classroom.code.isalnum()

    detail = client.get(response.headers["Location"])
    assert detail.status_code == 200
    assert b"Science 8B" in detail.data
    assert classroom.code.encode() in detail.data
    assert f"/join/{classroom.code}".encode() in detail.data


def test_classroom_codes_are_unique_across_teachers(client, app):
    first = make_teacher(email="first@example.com", name="First Teacher")
    second = make_teacher(email="second@example.com", name="Second Teacher")

    login_teacher(client, first.email)
    code = unique_classroom_code()
    db.session.add(Classroom(teacher_id=first.id, name="One", code=code))
    db.session.commit()

    login_teacher(client, second.email)
    response = create_classroom(client, name="Two")
    assert response.status_code == 302

    second_classroom = Classroom.query.filter_by(teacher_id=second.id).one()
    assert second_classroom.code != code


def test_duplicate_classroom_code_is_prevented(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client, name="First")
    create_classroom(client, name="Second")

    codes = [room.code for room in Classroom.query.all()]
    assert len(codes) == 2
    assert len(set(codes)) == 2
    assert all(room.teacher_id == teacher.id for room in Classroom.query.all())


def test_classroom_validation_rejects_short_name(client, app):
    make_teacher()
    login_teacher(client)

    response = client.post(
        "/teacher/classrooms/new",
        data={"name": "x", "subject": "", "grade_level": "", "description": ""},
    )
    assert response.status_code == 200
    assert b"Use 2-120 characters." in response.data
    assert Classroom.query.count() == 0


# ----------------------------------------------------------------------
# Quiz creation
# ----------------------------------------------------------------------
def test_quiz_requires_a_classroom_first(client, app):
    make_teacher()
    login_teacher(client)

    response = client.get("/teacher/quizzes/new", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/teacher/classrooms/new")
    assert Quiz.query.count() == 0


def test_teacher_creates_quiz_in_own_classroom(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()

    response = create_quiz(client, classroom.id)
    assert response.status_code == 302
    assert "/teacher/quizzes/" in response.headers["Location"]

    quiz = Quiz.query.filter_by(teacher_id=teacher.id).one()
    assert quiz.title == "Cells and their parts"
    assert quiz.classroom_id == classroom.id
    assert quiz.time_limit_minutes == 20

    page = client.get(response.headers["Location"])
    assert page.status_code == 200
    assert b"Cells and their parts" in page.data


def test_quiz_cannot_use_another_teachers_classroom(client, app):
    owner = make_teacher(email="owner@example.com", name="Owner Teacher")
    other = make_teacher(email="other@example.com", name="Other Teacher")

    login_teacher(client, owner.email)
    create_classroom(client)
    owner_classroom = Classroom.query.filter_by(teacher_id=owner.id).one()

    login_teacher(client, other.email)
    create_classroom(client, name="Other classroom")

    # The owner's classroom is not one of the other teacher's choices.
    response = create_quiz(client, owner_classroom.id)
    assert response.status_code == 200
    assert b"Not a valid choice" in response.data
    assert Quiz.query.count() == 0


# ----------------------------------------------------------------------
# Question creation
# ----------------------------------------------------------------------
def test_teacher_adds_four_option_question_with_one_correct_answer(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()
    create_quiz(client, classroom.id)
    quiz = Quiz.query.filter_by(teacher_id=teacher.id).one()

    response = create_question(client, quiz.id)
    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/teacher/quizzes/{quiz.id}")

    question = Question.query.filter_by(quiz_id=quiz.id).one()
    assert question.prompt == "Which part controls the cell?"
    assert question.position == 1
    assert len(question.options) == 4
    assert [option.label for option in question.options] == ["A", "B", "C", "D"]
    assert [option.position for option in question.options] == [1, 2, 3, 4]
    assert sum(1 for option in question.options if option.is_correct) == 1
    assert question.correct_option.text == "Nucleus"
    assert question.correct_label == "A"
    assert question.explanation.startswith("The nucleus")

    page = client.get(response.headers["Location"])
    assert page.status_code == 200
    assert b"Nucleus" in page.data
    assert b"Correct: A" in page.data


def test_question_positions_increment_for_each_question(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()
    create_quiz(client, classroom.id)
    quiz = Quiz.query.filter_by(teacher_id=teacher.id).one()

    create_question(client, quiz.id, prompt="First question here?")
    create_question(client, quiz.id, prompt="Second question here?")

    positions = [
        question.position
        for question in Question.query.filter_by(quiz_id=quiz.id)
        .order_by(Question.position)
        .all()
    ]
    assert positions == [1, 2]


def test_question_rejects_duplicate_options(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()
    create_quiz(client, classroom.id)
    quiz = Quiz.query.filter_by(teacher_id=teacher.id).one()

    response = client.post(
        f"/teacher/quizzes/{quiz.id}/questions/new",
        data={
            "prompt": "Pick the right answer please.",
            "option_a": "Same",
            "option_b": "Same",
            "option_c": "Different",
            "option_d": "Another",
            "correct_option": "a",
            "explanation": "",
        },
    )
    assert response.status_code == 200
    assert b"Each of the four options must be different." in response.data
    assert Question.query.count() == 0
    assert QuestionOption.query.count() == 0


# ----------------------------------------------------------------------
# Ownership and role protection
# ----------------------------------------------------------------------
def test_teacher_cannot_open_another_teachers_resources(client, app):
    owner = make_teacher(email="owner@example.com", name="Owner Teacher")
    other = make_teacher(email="other@example.com", name="Other Teacher")

    login_teacher(client, owner.email)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=owner.id).one()
    create_quiz(client, classroom.id)
    quiz = Quiz.query.filter_by(teacher_id=owner.id).one()

    login_teacher(client, other.email)
    assert client.get(f"/teacher/classrooms/{classroom.id}").status_code == 404
    assert client.get(f"/teacher/quizzes/{quiz.id}").status_code == 404
    assert (
        client.get(f"/teacher/quizzes/{quiz.id}/questions/new").status_code == 404
    )
    assert (
        create_question(client, quiz.id, prompt="Hijack this quiz please?").status_code
        == 404
    )
    assert Question.query.count() == 0


def test_student_cannot_manage_teacher_resources(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()

    client.post("/logout")
    make_student()
    login_student(client)

    assert client.get("/teacher/dashboard").status_code == 403
    assert client.get("/teacher/classrooms").status_code == 403
    assert client.get("/teacher/classrooms/new").status_code == 403
    assert client.get(f"/teacher/classrooms/{classroom.id}").status_code == 403
    assert client.get("/teacher/quizzes/new").status_code == 403
    assert client.post("/teacher/classrooms/new", data={"name": "Nope"}).status_code == 403
    assert Classroom.query.count() == 1


def test_anonymous_visitor_is_redirected_from_teacher_pages(client):
    response = client.get("/teacher/dashboard")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


# ----------------------------------------------------------------------
# Invitation and student joining
# ----------------------------------------------------------------------
def test_invitation_page_shows_classroom_details(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()
    client.post("/logout")

    page = client.get(f"/join/{classroom.code}")
    assert page.status_code == 200
    assert b"Science 8B" in page.data
    assert b"Tom Teacher" in page.data
    assert b"Log in to join" in page.data
    assert client.get("/join/DOESNOTEXIST").status_code == 404


def test_student_joins_classroom_once(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()
    client.post("/logout")

    student = make_student()
    login_student(client)

    response = client.post(f"/student/join/{classroom.code}", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/student/dashboard")
    assert ClassroomMember.query.filter_by(
        classroom_id=classroom.id, student_id=student.id
    ).count() == 1

    # Joining again does not create a duplicate membership.
    client.post(f"/student/join/{classroom.code}")
    assert ClassroomMember.query.count() == 1

    dashboard = client.get("/student/dashboard")
    assert dashboard.status_code == 200
    assert b"Science 8B" in dashboard.data


def test_teacher_cannot_accept_student_invitation(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()

    response = client.post(f"/student/join/{classroom.code}")
    assert response.status_code == 403
    assert ClassroomMember.query.count() == 0


def test_dashboard_shows_real_counts_and_working_links(client, app):
    teacher = make_teacher()
    login_teacher(client)
    create_classroom(client)
    classroom = Classroom.query.filter_by(teacher_id=teacher.id).one()
    create_quiz(client, classroom.id)
    quiz = Quiz.query.filter_by(teacher_id=teacher.id).one()
    create_question(client, quiz.id)

    page = client.get("/teacher/dashboard")
    assert page.status_code == 200
    assert b"Create classroom" in page.data
    assert b"Create quiz" in page.data
    assert b"Add questions" in page.data
    assert b"Cells and their parts" in page.data
    assert b'Science 8B' in page.data
    assert f"/teacher/classrooms/{classroom.id}".encode() in page.data
    assert f"/teacher/quizzes/{quiz.id}".encode() in page.data

    classrooms_page = client.get("/teacher/classrooms")
    assert classrooms_page.status_code == 200
    assert b"Science 8B" in classrooms_page.data

    quizzes_page = client.get("/teacher/quizzes")
    assert quizzes_page.status_code == 200
    assert b"Cells and their parts" in quizzes_page.data

    question_page = client.get(f"/teacher/quizzes/{quiz.id}/questions/new")
    assert question_page.status_code == 200
    assert b"Option A" in question_page.data
    assert b"Option D" in question_page.data
