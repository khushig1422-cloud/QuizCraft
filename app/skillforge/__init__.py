"""SkillForge independent practice blueprint."""

from flask import Blueprint

bp = Blueprint("skillforge", __name__, url_prefix="/skillforge")

from . import routes  # noqa: E402,F401
