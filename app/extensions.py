"""Flask extension objects.

They are created here (without an app) so every module can import
the same instance. The app factory then attaches them to the app.
This avoids circular-import problems.
"""

from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
migrate = Migrate()

# Where Flask-Login sends anonymous visitors of protected pages.
# The auth blueprint is added in Phase 3.
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to continue."
login_manager.login_message_category = "warning"
login_manager.session_protection = "strong"
