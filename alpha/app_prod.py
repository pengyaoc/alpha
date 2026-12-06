"""Production entry point: gunicorn -c deploy/gunicorn_config.py alpha.app_prod:app"""
from alpha.app_base import create_app

app = create_app()
