"""Teacher area."""

from flask import Blueprint

bp = Blueprint("teacher", __name__, url_prefix="/teacher")

from . import classrooms, quizzes, routes  # noqa: E402,F401
