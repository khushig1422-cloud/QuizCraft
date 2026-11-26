"""Reusable role-based access control decorators.

These checks run inside Flask on every protected request. Hiding a
link in the interface is never enough on its own.
"""

from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def role_required(*roles):
    """Allow only logged-in, active users whose role is in `roles`."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not current_user.is_active:
                abort(403)
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
