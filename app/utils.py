import bcrypt
import requests
import smtplib
import secrets
import re
from email.message import EmailMessage
from datetime import datetime, timedelta
from flask import current_app, session, request
from .db import query_db


def hash_password(password: str) -> bytes:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())


def verify_password(password: str, password_hash: bytes) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), password_hash)


def generate_token(length: int = 6) -> str:
    return ''.join(secrets.choice('0123456789') for _ in range(length))


def sanitize_text(value: str) -> str:
    if value is None:
        return ''
    return str(value).strip()


def now_iso() -> str:
    return datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')


def get_client_ip() -> str:
    return request.headers.get('X-Forwarded-For', request.remote_addr) or 'unknown'


def grade_for_score(score) -> str:
    try:
        value = float(score)
    except (TypeError, ValueError):
        value = 0.0
    if value >= 70:
        return 'A'
    if value >= 60:
        return 'B'
    if value >= 50:
        return 'C'
    if value >= 45:
        return 'D'
    return 'F'


def validate_score(score) -> tuple:
    try:
        value = float(score)
    except (TypeError, ValueError):
        return False, 'Score must be a valid number.'
    if value < 0 or value > 100:
        return False, 'Score must be between 0 and 100.'
    return True, round(value, 2)


def validate_password_strength(password: str) -> tuple:
    if len(password) < 8:
        return False, 'Password must be at least 8 characters.'
    if not re.search(r'[A-Z]', password):
        return False, 'Password must include at least one uppercase letter.'
    if not re.search(r'[a-z]', password):
        return False, 'Password must include at least one lowercase letter.'
    if not re.search(r'\d', password):
        return False, 'Password must include at least one digit.'
    return True, ''


def notify_user(user_id, title, message, category='system'):
    query_db(
        'INSERT INTO notifications (user_id, title, message, category, is_read, created_at) VALUES (%s, %s, %s, %s, 0, NOW())',
        (user_id, title, message, category),
        commit=True,
    )


def send_email(recipient: str, subject: str, body: str):
    config = current_app.config
    api_key = config.get('SMTP2GO_API_KEY')
    smtp2go_enabled = config.get('SMTP2GO_ENABLED', False)

    if smtp2go_enabled and api_key:
        response = requests.post(
            'https://api.smtp2go.com/v3/email/send',
            json={
                'api_key': api_key,
                'sender': config['EMAIL_FROM'],
                'to': [recipient],
                'subject': subject,
                'text_body': body,
            },
            timeout=config.get('SMTP_TIMEOUT', 10),
        )
        response.raise_for_status()
        result = response.json()
        if not result.get('success'):
            raise RuntimeError(f"SMTP2GO API error: {result}")
        return

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = config['EMAIL_FROM']
    msg['To'] = recipient
    msg.set_content(body)

    with smtplib.SMTP(config['SMTP_HOST'], config['SMTP_PORT'], timeout=config.get('SMTP_TIMEOUT', 10)) as smtp:
        if config.get('SMTP_USE_TLS', False) and config['SMTP_HOST'] not in {'localhost', '127.0.0.1', '::1'}:
            smtp.starttls()
        if config['SMTP_USER'] and config['SMTP_PASSWORD']:
            smtp.login(config['SMTP_USER'], config['SMTP_PASSWORD'])
        smtp.send_message(msg)


def is_admin() -> bool:
    return session.get('role') == 'Administrator'


def is_examiner() -> bool:
    return session.get('role') == 'Examiner'


def is_lecturer() -> bool:
    return session.get('role') == 'Lecturer'


def is_student() -> bool:
    return session.get('role') == 'Student'


def create_csrf_token():
    token = secrets.token_urlsafe(32)
    session['csrf_token'] = token
    return token


def ensure_csrf_token():
    if 'csrf_token' not in session:
        create_csrf_token()
    return session['csrf_token']


def validate_csrf_token(token: str) -> bool:
    return token and session.get('csrf_token') == token
