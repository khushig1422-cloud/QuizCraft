"""Public (no-login) pages: home, about, features, contact."""

from flask import Blueprint

bp = Blueprint("public", __name__)

# Import routes at the bottom so they can use `bp` defined above.
from . import routes  # noqa: E402,F401
