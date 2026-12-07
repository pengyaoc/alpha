"""Production entry point: gunicorn -c deploy/gunicorn_config.py alpha.app_prod:app"""
from alpha.app import create_app

app = create_app()
