"""Production WSGI entry point.

Render, PythonAnywhere and other WSGI hosts import ``application`` from here:

    gunicorn wsgi:application

Production mode is selected with the ``APP_ENV=production`` environment
variable. Render sets ``PORT``; the start command binds Gunicorn to it.
"""

from app import create_app

application = create_app()
