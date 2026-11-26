web: python -m flask --app "app:create_app" db upgrade && gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 120 wsgi:application
