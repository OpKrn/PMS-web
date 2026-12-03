"""WSGI entry point used by gunicorn on the hosting platform."""
from campusprocure import create_app

app = create_app()
