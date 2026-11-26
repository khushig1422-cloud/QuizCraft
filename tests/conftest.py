r"""Shared pytest fixtures.

Run the test suite with:
    .\.venv\Scripts\python.exe -m pytest -q
"""

import pytest

from app import create_app
from app.extensions import db
from config import TestingConfig


@pytest.fixture()
def app():
    """Create a fresh app with an in-memory database for each test."""
    application = create_app(TestingConfig)

    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """A test client that can call routes without a real server."""
    return app.test_client()
