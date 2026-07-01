from datetime import datetime, timedelta
from uuid import uuid4
from flask import Blueprint, request, render_template, redirect, url_for, flash, session
from .db import query_db
from .utils import (
    verify_password, create_csrf_token, generate_token, send_email, sanitize_text,
    hash_password, validate_password_strength, get_client_ip, notify_user,
)
from .logs import log_login_attempt, log_security_event
from .security import login_required, validate_form_csrf, audit_log

auth_bp = Blueprint('auth', __name__)


def reset_failed_attempts(user_id):
    query_db(
        'DELETE FROM login_attempts WHERE user_id = %s AND success = 0 AND attempt_time > DATE_SUB(NOW(), INTERVAL 1 MINUTE)',
        (user_id,), commit=True,
    )


def lock_account(user_id, ip_address):
    lock_until = datetime.utcnow() + timedelta(minutes=9)
    query_db(
        'UPDATE users SET is_locked = 1, locked_until = %s WHERE user_id = %s',
        (lock_until.strftime('%Y-%m-%d %H:%M:%S'), user_id), commit=True,
    )
    log_security_event(user_id, 'account_locked', ip_address, f'Locked until {lock_until}')


def needs_otp(role_name):
    return role_name in ('Administrator', 'Examiner')


def issue_otp(user_id, email):
    token = generate_token()
    query_db(
        "INSERT INTO otp_tokens (user_id, token, expires_at, used, created_at) VALUES (%s, %s, DATE_ADD(UTC_TIMESTAMP(), INTERVAL 10 MINUTE), 0, UTC_TIMESTAMP())",
        (user_id, token), commit=True,
    )
    body = f'Your RMS verification code is {token}. It expires in 10 minutes.'
    send_email(email, 'RMS Two-Factor Login Code', body)
    return token


def verify_otp(user_id, token):
    record = query_db(
        'SELECT * FROM otp_tokens WHERE user_id = %s AND token = %s AND used = 0 AND expires_at >= UTC_TIMESTAMP()',
        (user_id, token), one=True,
    )
    if record:
        query_db('UPDATE otp_tokens SET used = 1 WHERE token_id = %s', (record['token_id'],), commit=True)
        return True
    return False


def navigate_role_dashboard(role):
    if role == 'Administrator':
        return url_for('admin.dashboard')
    if role == 'Examiner':
        return url_for('examiner.dashboard')
    if role == 'Lecturer':
        return url_for('lecturer.dashboard')
    return url_for('student.dashboard')


def start_session(user, ip_address):
    session.clear()
    session['user_id'] = user['user_id']
    session['username'] = user['username']
    session['role'] = user['role_name']
    session['last_activity'] = datetime.utcnow().isoformat()
    session.permanent = True
    session_key = str(uuid4())
    session['session_key'] = session_key
    query_db(
        'INSERT INTO active_sessions (user_id, session_key, ip_address, user_agent, last_activity, created_at, expires_at) VALUES (%s, %s, %s, %s, %s, NOW(), DATE_ADD(NOW(), INTERVAL 30 MINUTE))',
        (user['user_id'], session_key, ip_address, request.user_agent.string, datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')),
        commit=True,
    )


@auth_bp.route('/', methods=['GET', 'POST'])
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = sanitize_text(request.form.get('username'))
        password = request.form.get('password', '')
        if not validate_form_csrf():
            return redirect(url_for('auth.login'))

        user = query_db(
            'SELECT u.*, r.name AS role_name FROM users u JOIN roles r ON u.role_id = r.role_id WHERE u.username = %s',
            (username,), one=True,
        )
        ip_address = get_client_ip()

        if not user:
            flash('Invalid login credentials.', 'danger')
            log_login_attempt(None, username, ip_address, False)
            return redirect(url_for('auth.login'))

        if user['status'] != 'Active':
            flash('Account is not active. Contact the administrator.', 'warning')
            return redirect(url_for('auth.login'))

        if user['is_locked'] and user['locked_until'] and user['locked_until'] > datetime.utcnow():
            flash('Account locked due to failed login attempts. Please wait or contact administrator.', 'danger')
            return redirect(url_for('auth.login'))

        authorized = verify_password(password, user['password_hash'].encode('utf-8'))
        if not authorized:
            log_login_attempt(user['user_id'], username, ip_address, False)
            failed = query_db(
                'SELECT COUNT(*) AS total FROM login_attempts WHERE user_id = %s AND success = 0 AND attempt_time > DATE_SUB(NOW(), INTERVAL 1 MINUTE)',
                (user['user_id'],), one=True,
            )
            if failed and failed['total'] >= 3:
                lock_account(user['user_id'], ip_address)
                flash('Too many failed attempts. Account temporarily locked.', 'danger')
            else:
                flash('Invalid login credentials.', 'danger')
            return redirect(url_for('auth.login'))

        log_login_attempt(user['user_id'], username, ip_address, True)
        if needs_otp(user['role_name']):
            session['pending_user_id'] = user['user_id']
            session['pending_username'] = user['username']
            session['pending_role'] = user['role_name']
            issue_otp(user['user_id'], user['email'])
            flash('OTP sent to your email. Enter the code to continue.', 'info')
            return redirect(url_for('auth.otp'))

        start_session(user, ip_address)
        flash('Welcome back.', 'success')
        return redirect(navigate_role_dashboard(user['role_name']))

    token = create_csrf_token()
    return render_template('auth/login.html', csrf_token=token)


@auth_bp.route('/otp', methods=['GET', 'POST'])
def otp():
    if 'pending_user_id' not in session:
        return redirect(url_for('auth.login'))
    if request.method == 'POST':
        if not validate_form_csrf():
            return redirect(url_for('auth.otp'))
        token = sanitize_text(request.form.get('token'))
        user_id = session['pending_user_id']
        if verify_otp(user_id, token):
            user = query_db(
                'SELECT u.*, r.name AS role_name FROM users u JOIN roles r ON u.role_id = r.role_id WHERE u.user_id = %s',
                (user_id,), one=True,
            )
            start_session(user, get_client_ip())
            flash('Two-factor authentication complete.', 'success')
            return redirect(navigate_role_dashboard(user['role_name']))
        flash('Invalid or expired OTP code.', 'danger')
    token = create_csrf_token()
    return render_template('auth/otp.html', csrf_token=token)


@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = query_db(
        'SELECT u.*, r.name AS role_name FROM users u JOIN roles r ON u.role_id = r.role_id WHERE u.user_id = %s',
        (session['user_id'],), one=True,
    )
    extra = {}
    if user['role_name'] == 'Student':
        extra['student'] = query_db('SELECT * FROM students WHERE user_id = %s', (session['user_id'],), one=True)
    elif user['role_name'] == 'Lecturer':
        extra['lecturer'] = query_db('SELECT * FROM lecturers WHERE user_id = %s', (session['user_id'],), one=True)
    elif user['role_name'] == 'Examiner':
        extra['examiner'] = query_db('SELECT * FROM examiners WHERE user_id = %s', (session['user_id'],), one=True)
    elif user['role_name'] == 'Administrator':
        extra['admin'] = query_db('SELECT * FROM admins WHERE user_id = %s', (session['user_id'],), one=True)

    if request.method == 'POST':
        if not validate_form_csrf():
            return redirect(url_for('auth.profile'))
        action = request.form.get('action')
        if action == 'change_password':
            current_password = request.form.get('current_password', '')
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')
            if not verify_password(current_password, user['password_hash'].encode('utf-8')):
                flash('Current password is incorrect.', 'danger')
            elif new_password != confirm_password:
                flash('New passwords do not match.', 'danger')
            else:
                valid, message = validate_password_strength(new_password)
                if not valid:
                    flash(message, 'warning')
                else:
                    new_hash = hash_password(new_password).decode('utf-8')
                    query_db(
                        'UPDATE users SET password_hash = %s, updated_at = NOW() WHERE user_id = %s',
                        (new_hash, session['user_id']), commit=True,
                    )
                    query_db(
                        'INSERT INTO password_history (user_id, password_hash) VALUES (%s, %s)',
                        (session['user_id'], new_hash), commit=True,
                    )
                    audit_log(session['user_id'], 'password_changed', 'users', session['user_id'], get_client_ip())
                    notify_user(session['user_id'], 'Password Updated', 'Your account password was changed successfully.', 'security')
                    flash('Password updated successfully.', 'success')
        elif action == 'update_email':
            email = sanitize_text(request.form.get('email'))
            if email:
                query_db('UPDATE users SET email = %s, updated_at = NOW() WHERE user_id = %s', (email, session['user_id']), commit=True)
                audit_log(session['user_id'], 'email_updated', 'users', session['user_id'], get_client_ip(), user['email'], email)
                flash('Email updated successfully.', 'success')
    return render_template('auth/profile.html', user=user, **extra)


@auth_bp.route('/logout')
@login_required
def logout():
    session_key = session.get('session_key')
    if session_key:
        query_db('DELETE FROM active_sessions WHERE session_key = %s', (session_key,), commit=True)
    session.clear()
    flash('You have been logged out safely.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/dashboard')
@login_required
def dashboard():
    return redirect(navigate_role_dashboard(session.get('role')))
