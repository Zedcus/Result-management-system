from .db import query_db
from .utils import now_iso


def log_security_event(user_id, action, ip_address, metadata=None):
    query_db(
        'INSERT INTO security_logs (user_id, action, ip_address, created_at, new_value) VALUES (%s, %s, %s, %s, %s)',
        (user_id, action, ip_address, now_iso(), metadata or ''),
        commit=True
    )


def log_login_attempt(user_id, username, ip_address, success):
    query_db(
        'INSERT INTO login_attempts (user_id, username_attempt, ip_address, success, attempt_time) VALUES (%s, %s, %s, %s, %s)',
        (user_id, username, ip_address, int(success), now_iso()),
        commit=True
    )
