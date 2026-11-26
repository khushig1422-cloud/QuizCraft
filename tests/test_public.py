"""Smoke tests for the public website (Phase 2)."""


def test_public_pages_load(client):
    for path in ("/", "/about", "/features", "/contact"):
        response = client.get(path)
        assert response.status_code == 200, f"{path} returned {response.status_code}"


def test_home_contains_brand(client):
    response = client.get("/")
    assert b"QuizCraft" in response.data
    assert b"Turn every quiz into" in response.data


def test_unknown_page_returns_404(client):
    response = client.get("/this-page-does-not-exist")
    assert response.status_code == 404
    assert b"This page has gone missing" in response.data


def test_contact_rejects_invalid_input(client):
    response = client.post(
        "/contact",
        data={"name": "", "email": "not-an-email", "subject": "", "message": "short"},
    )
    assert response.status_code == 200
    assert b"Please enter your name." in response.data
    assert b"Please enter a valid email address." in response.data


def test_contact_accepts_valid_input(client):
    response = client.post(
        "/contact",
        data={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "subject": "Question about classrooms",
            "message": "I would like to know how classroom joining codes work.",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Thanks for reaching out" in response.data
