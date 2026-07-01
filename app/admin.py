from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, session, make_response
from io import BytesIO, StringIO
import csv
from fpdf import FPDF
from .db import query_db
from .security import login_required, role_required, validate_form_csrf, audit_log
from .utils import sanitize_text, now_iso, hash_password, get_client_ip, notify_user, validate_password_strength

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/dashboard')
@login_required
@role_required('Administrator')
def dashboard():
    stats = {
        'users': query_db('SELECT COUNT(*) AS count FROM users', one=True)['count'],
        'students': query_db('SELECT COUNT(*) AS count FROM students', one=True)['count'],
        'results': query_db('SELECT COUNT(*) AS count FROM results', one=True)['count'],
        'active_sessions': query_db('SELECT COUNT(*) AS count FROM active_sessions WHERE expires_at > NOW()', one=True)['count'],
        'pending_results': query_db('SELECT COUNT(*) AS count FROM results WHERE status = %s', ('Pending',), one=True)['count'],
        'published_results': query_db('SELECT COUNT(*) AS count FROM results WHERE status = %s', ('Published',), one=True)['count'],
    }
    threats = query_db('SELECT * FROM security_logs ORDER BY created_at DESC LIMIT 8')
    login_graph = query_db(
        'SELECT DATE(attempt_time) AS day, SUM(success=0) AS failures, SUM(success=1) AS successes FROM login_attempts GROUP BY DATE(attempt_time) ORDER BY day DESC LIMIT 14'
    )
    max_login_total = max(
        [int((row.get('successes') or 0) + (row.get('failures') or 0)) for row in login_graph] or [1]
    )
    return render_template(
        'admin/dashboard.html',
        stats=stats,
        threats=threats,
        login_graph=login_graph,
        max_login_total=max_login_total,
    )


@admin_bp.route('/users')
@login_required
@role_required('Administrator')
def users():
    users = query_db('SELECT u.*, r.name AS role_name FROM users u JOIN roles r ON u.role_id = r.role_id ORDER BY u.created_at DESC')
    roles = query_db('SELECT * FROM roles')
    return render_template('admin/users.html', users=users, roles=roles)


@admin_bp.route('/users/create', methods=['POST'])
@login_required
@role_required('Administrator')
def create_user():
    if not validate_form_csrf():
        return redirect(url_for('admin.users'))
    username = sanitize_text(request.form.get('username'))
    email = sanitize_text(request.form.get('email'))
    role_id = request.form.get('role_id')
    password = request.form.get('password')
    if not username or not email or not password:
        flash('All fields are required.', 'warning')
        return redirect(url_for('admin.users'))
    valid, message = validate_password_strength(password)
    if not valid:
        flash(message, 'warning')
        return redirect(url_for('admin.users'))
    query_db(
        'INSERT INTO users (username, email, password_hash, role_id, status, created_at) VALUES (%s, %s, %s, %s, %s, NOW())',
        (username, email, hash_password(password).decode('utf-8'), role_id, 'Active'), commit=True,
    )
    audit_log(session['user_id'], 'user_created', 'users', 0, get_client_ip(), None, username)
    flash('User account created successfully.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/update/<int:user_id>', methods=['POST'])
@login_required
@role_required('Administrator')
def update_user(user_id):
    if not validate_form_csrf():
        return redirect(url_for('admin.users'))

    target_admin = query_db('SELECT is_super_admin FROM admins WHERE user_id = %s', (user_id,), one=True)
    if target_admin and target_admin['is_super_admin']:
        flash('Super Admin accounts cannot be modified.', 'danger')
        return redirect(url_for('admin.users'))

    email = sanitize_text(request.form.get('email'))
    role_id = request.form.get('role_id')
    status = request.form.get('status')
    query_db(
        'UPDATE users SET email = %s, role_id = %s, status = %s, updated_at = NOW() WHERE user_id = %s',
        (email, role_id, status, user_id), commit=True,
    )
    audit_log(session['user_id'], 'user_updated', 'users', user_id, get_client_ip())
    flash('User profile updated.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/unlock/<int:user_id>')
@login_required
@role_required('Administrator')
def unlock_user(user_id):
    query_db('UPDATE users SET is_locked = 0, locked_until = NULL WHERE user_id = %s', (user_id,), commit=True)
    notify_user(user_id, 'Account Unlocked', 'Your account has been unlocked by an administrator.', 'security')
    audit_log(session['user_id'], 'user_unlocked', 'users', user_id, get_client_ip())
    flash('User account unlocked.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/students')
@login_required
@role_required('Administrator')
def students():
    students = query_db(
        'SELECT s.*, u.username, u.email, u.status FROM students s JOIN users u ON s.user_id = u.user_id ORDER BY s.last_name'
    )
    return render_template('admin/students.html', students=students)


@admin_bp.route('/students/create', methods=['POST'])
@login_required
@role_required('Administrator')
def create_student():
    if not validate_form_csrf():
        return redirect(url_for('admin.students'))
    username = sanitize_text(request.form.get('username'))
    email = sanitize_text(request.form.get('email'))
    password = request.form.get('password')
    student_number = sanitize_text(request.form.get('student_number'))
    first_name = sanitize_text(request.form.get('first_name'))
    last_name = sanitize_text(request.form.get('last_name'))
    programme = sanitize_text(request.form.get('programme'))
    year = request.form.get('year')

    if not all([username, email, password, student_number, first_name, last_name, programme, year]):
        flash('All student fields are required.', 'warning')
        return redirect(url_for('admin.students'))

    valid, message = validate_password_strength(password)
    if not valid:
        flash(message, 'warning')
        return redirect(url_for('admin.students'))

    student_role = query_db('SELECT role_id FROM roles WHERE name = %s', ('Student',), one=True)
    user_id = query_db(
        'INSERT INTO users (username, email, password_hash, role_id, status, created_at) VALUES (%s, %s, %s, %s, %s, NOW())',
        (username, email, hash_password(password).decode('utf-8'), student_role['role_id'], 'Active'), commit=True,
    )
    query_db(
        'INSERT INTO students (user_id, student_number, first_name, last_name, programme, year, enrollment_date) VALUES (%s, %s, %s, %s, %s, %s, CURDATE())',
        (user_id, student_number, first_name, last_name, programme, year), commit=True,
    )
    notify_user(user_id, 'Welcome Student', 'Your student account has been created. You can view results when published.', 'system')
    audit_log(session['user_id'], 'student_created', 'students', user_id, get_client_ip(), None, student_number)
    flash('Student enrolled successfully.', 'success')
    return redirect(url_for('admin.students'))


@admin_bp.route('/courses')
@login_required
@role_required('Administrator')
def courses():
    courses = query_db(
        'SELECT c.*, u.username AS lecturer_name FROM courses c LEFT JOIN users u ON c.lecturer_id = u.user_id ORDER BY c.code'
    )
    lecturers = query_db(
        'SELECT u.user_id, u.username FROM users u JOIN roles r ON u.role_id = r.role_id WHERE r.name = %s AND u.status = %s',
        ('Lecturer', 'Active'),
    )
    sessions = query_db('SELECT * FROM academic_sessions ORDER BY session_name DESC')
    return render_template('admin/courses.html', courses=courses, lecturers=lecturers, sessions=sessions)


@admin_bp.route('/courses/create', methods=['POST'])
@login_required
@role_required('Administrator')
def create_course():
    if not validate_form_csrf():
        return redirect(url_for('admin.courses'))
    code = sanitize_text(request.form.get('code'))
    title = sanitize_text(request.form.get('title'))
    lecturer_id = request.form.get('lecturer_id')
    academic_session = sanitize_text(request.form.get('academic_session'))
    semester = request.form.get('semester')
    credit_unit = request.form.get('credit_unit')

    if not all([code, title, academic_session, semester, credit_unit]):
        flash('All course fields are required.', 'warning')
        return redirect(url_for('admin.courses'))

    lecturer_id = lecturer_id if lecturer_id else None
    course_id = query_db(
        'INSERT INTO courses (code, title, lecturer_id, academic_session, semester, credit_unit) VALUES (%s, %s, %s, %s, %s, %s)',
        (code, title, lecturer_id, academic_session, semester, credit_unit), commit=True,
    )
    if lecturer_id:
        notify_user(int(lecturer_id), 'Course Assigned', f'You have been assigned to course {code}.', 'course')
    audit_log(session['user_id'], 'course_created', 'courses', course_id, get_client_ip(), None, code)
    flash('Course created successfully.', 'success')
    return redirect(url_for('admin.courses'))


@admin_bp.route('/logs')
@login_required
@role_required('Administrator')
def logs():
    logs = query_db(
        'SELECT sl.*, u.username FROM security_logs sl LEFT JOIN users u ON sl.user_id = u.user_id ORDER BY sl.created_at DESC LIMIT 200'
    )
    stats = {
        'total': query_db('SELECT COUNT(*) AS count FROM security_logs', one=True)['count'],
        'failed_logins': query_db('SELECT COUNT(*) AS count FROM security_logs WHERE action = %s', ('failed_login',), one=True)['count'],
        'today': query_db('SELECT COUNT(*) AS count FROM security_logs WHERE DATE(created_at) = CURDATE()', one=True)['count'],
    }
    return render_template('admin/logs.html', logs=logs, stats=stats)


@admin_bp.route('/result-audit')
@login_required
@role_required('Administrator')
def result_audit():
    changes = query_db(
        'SELECT rcl.*, u.username FROM result_change_log rcl LEFT JOIN users u ON rcl.changed_by = u.user_id ORDER BY rcl.changed_at DESC LIMIT 200'
    )
    return render_template('admin/result_audit.html', changes=changes)


@admin_bp.route('/sessions')
@login_required
@role_required('Administrator')
def sessions():
    active = query_db(
        'SELECT a.*, u.username, u.email FROM active_sessions a JOIN users u ON a.user_id = u.user_id WHERE a.expires_at > NOW() ORDER BY a.last_activity DESC'
    )
    return render_template('admin/sessions.html', sessions=active)


@admin_bp.route('/sessions/revoke/<int:session_id>')
@login_required
@role_required('Administrator')
def revoke_session(session_id):
    session_row = query_db('SELECT * FROM active_sessions WHERE session_id = %s', (session_id,), one=True)
    if session_row:
        query_db('DELETE FROM active_sessions WHERE session_id = %s', (session_id,), commit=True)
        notify_user(session_row['user_id'], 'Session Revoked', 'An administrator ended one of your active sessions.', 'security')
        audit_log(session['user_id'], 'session_revoked', 'active_sessions', session_id, get_client_ip())
    flash('Session revoked.', 'success')
    return redirect(url_for('admin.sessions'))


@admin_bp.route('/reports/login-audit')
@login_required
@role_required('Administrator')
def login_audit_report():
    attempts = query_db('SELECT * FROM login_attempts ORDER BY attempt_time DESC LIMIT 200')
    output = BytesIO()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font('Helvetica', 'B', 14)
    pdf.cell(0, 10, 'Login Audit Report', ln=1)
    pdf.set_font('Helvetica', '', 10)
    pdf.cell(0, 6, f'Generated: {now_iso()}', ln=1)
    pdf.ln(4)
    for attempt in attempts:
        status = 'Success' if attempt['success'] else 'Failure'
        pdf.cell(0, 6, f"{attempt['attempt_time']} | {attempt['username_attempt']} | {status} | {attempt['ip_address']}", ln=1)
    pdf.output(output)
    output.seek(0)
    return send_file(output, as_attachment=True, download_name='login_audit.pdf', mimetype='application/pdf')


@admin_bp.route('/reports/security-csv')
@login_required
@role_required('Administrator')
def security_csv_report():
    logs = query_db('SELECT * FROM security_logs ORDER BY created_at DESC LIMIT 300')
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'User', 'Action', 'Target Table', 'Target ID', 'IP', 'When'])
    for log in logs:
        user = query_db('SELECT username FROM users WHERE user_id = %s', (log['user_id'],), one=True)
        writer.writerow([
            log['log_id'], user['username'] if user else 'system', log['action'],
            log['target_table'], log['target_id'], log['ip_address'], log['created_at'],
        ])
    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    response.headers['Content-Disposition'] = 'attachment; filename=security_incidents.csv'
    return response
