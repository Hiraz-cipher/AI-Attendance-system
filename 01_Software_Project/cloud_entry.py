"""Gunicorn entry point for the Firestore-backed online portal."""
from cloud_app import create_app
app=create_app()
