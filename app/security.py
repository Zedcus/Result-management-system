from datetime import datetime, timedelta
from functools import wraps
from flask import session, redirect, url_for, flash, request, current_app, g
from .db import query_db
from .utils import validate_csrf_token, now_iso


def attach_security_headers(response):
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "font-src 'self' data:; "
        "img-src 'self' data:;"
    )
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def role_required(*roles):
    def wrapper(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'role' not in session or session.get('role') not in roles:
                flash('Access denied.', 'warning')
                return redirect(url_for('auth.dashboard'))
            return f(*args, **kwargs)
        return decorated
    return wrapper


def require_session_timeout():
    now = datetime.utcnow()
    if 'last_activity' in session:
        last = datetime.fromisoformat(session['last_activity'])
        if now - last > timedelta(minutes=30):
            session.clear()
            flash('Session timed out. Please login again.', 'warning')
            return redirect(url_for('auth.login'))
    session['last_activity'] = now.isoformat()


def validate_form_csrf():
    token = request.form.get('csrf_token')
    if not validate_csrf_token(token):
        flash('Invalid CSRF token. Please try again.', 'danger')
        return False
    return True


def audit_log(user_id, action, table_name, record_id, ip_address, old_value=None, new_value=None):
    query_db(
        "INSERT INTO security_logs (user_id, action, target_table, target_id, old_value, new_value, ip_address, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (user_id, action, table_name, record_id, old_value, new_value, ip_address, now_iso(),),
        commit=True
    )
