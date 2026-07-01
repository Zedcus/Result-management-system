import os
from datetime import timedelta
from dotenv import load_dotenv
from flask import session, render_template
from .utils import ensure_csrf_token

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, '..', '.env'))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'change-me-please-2026')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)

    MYSQL = {
        'host': os.environ.get('MYSQL_HOST', '127.0.0.1'),
        'user': os.environ.get('MYSQL_USER', 'admin'),
        'password': os.environ.get('MYSQL_PASSWORD', 'admin123'),
        'db': os.environ.get('MYSQL_DB', 'rms_db'),
        'charset': 'utf8mb4',
        'cursorclass': 'DictCursor',
        'autocommit': False,
    }

    SMTP_HOST = os.environ.get('SMTP_HOST', 'localhost')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', 1025))
    SMTP_USER = os.environ.get('SMTP_USER', '')
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    SMTP2GO_API_KEY = os.environ.get('SMTP2GO_API_KEY', '')
    SMTP2GO_ENABLED = os.environ.get('SMTP2GO_ENABLED', 'false').lower() in ('1', 'true', 'yes', 'on')
    SMTP_USE_TLS = os.environ.get('SMTP_USE_TLS', 'false').lower() in ('1', 'true', 'yes', 'on')
    SMTP_TIMEOUT = int(os.environ.get('SMTP_TIMEOUT', 10))
    EMAIL_FROM = os.environ.get('EMAIL_FROM') or os.environ.get('SMTP_USER') or 'noreply@rms.local'
