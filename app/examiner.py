from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from datetime import datetime
from .db import query_db
from .security import login_required, role_required, validate_form_csrf, audit_log
from .utils import sanitize_text, get_client_ip, notify_user

examiner_bp = Blueprint('examiner', __name__)


@examiner_bp.route('/dashboard')
@login_required
@role_required('Examiner')
def dashboard():
    open_windows = query_db(
        'SELECT * FROM result_windows WHERE status = %s ORDER BY start_date DESC', ('Open',)
    )
    closed_windows = query_db(
        'SELECT * FROM result_windows WHERE status = %s ORDER BY end_date DESC LIMIT 5', ('Closed',)
    )
    pending = query_db(
        'SELECT r.*, s.student_number, s.first_name, s.last_name, c.code, c.title FROM results r '
        'JOIN students s ON r.student_id = s.student_id JOIN courses c ON r.course_id = c.course_id '
        'WHERE r.status = %s ORDER BY r.uploaded_at DESC', ('Pending',)
    )
    approved = query_db(
        'SELECT r.*, s.student_number, s.first_name, s.last_name, c.code, c.title FROM results r '
        'JOIN students s ON r.student_id = s.student_id JOIN courses c ON r.course_id = c.course_id '
        'WHERE r.status = %s ORDER BY r.approved_at DESC', ('Approved',)
    )
    sessions = query_db('SELECT * FROM academic_sessions ORDER BY session_name DESC')
    published_count = query_db('SELECT COUNT(*) AS total FROM results WHERE status = %s', ('Published',), one=True)['total']
    return render_template(
        'examiner/dashboard.html',
        open_windows=open_windows,
        closed_windows=closed_windows,
        pending=pending,
        approved=approved,
        sessions=sessions,
        pending_count=len(pending),
        approved_count=len(approved),
        published_count=published_count,
        open_window_count=len(open_windows),
    )


@examiner_bp.route('/results')
@login_required
@role_required('Examiner')
def results():
    pending = query_db(
        'SELECT r.*, s.student_number, s.first_name, s.last_name, c.code, c.title FROM results r '
        'JOIN students s ON r.student_id = s.student_id JOIN courses c ON r.course_id = c.course_id '
        'WHERE r.status = %s ORDER BY r.uploaded_at DESC', ('Pending',)
    )
    approved = query_db(
        'SELECT r.*, s.student_number, s.first_name, s.last_name, c.code, c.title FROM results r '
        'JOIN students s ON r.student_id = s.student_id JOIN courses c ON r.course_id = c.course_id '
        'WHERE r.status = %s ORDER BY r.approved_at DESC', ('Approved',)
    )
    return render_template('examiner/results.html', pending=pending, approved=approved)


@examiner_bp.route('/windows')
@login_required
@role_required('Examiner')
def windows():
    open_windows = query_db(
        'SELECT * FROM result_windows WHERE status = %s ORDER BY start_date DESC', ('Open',)
    )
    closed_windows = query_db(
        'SELECT * FROM result_windows WHERE status = %s ORDER BY end_date DESC LIMIT 10', ('Closed',)
    )
    return render_template('examiner/windows.html', open_windows=open_windows, closed_windows=closed_windows)


@examiner_bp.route('/sessions')
@login_required
@role_required('Examiner')
def sessions_view():
    sessions = query_db('SELECT * FROM academic_sessions ORDER BY session_name DESC')
    return render_template('examiner/sessions.html', sessions=sessions)


@examiner_bp.route('/window/create', methods=['POST'])
@login_required
@role_required('Examiner')
def create_window():
    if not validate_form_csrf():
        return redirect(url_for('examiner.dashboard'))
    name = sanitize_text(request.form.get('name'))
    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    if not name or not start_date or not end_date:
        flash('Please fill all result window fields.', 'warning')
    else:
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d').date()
            end = datetime.strptime(end_date, '%Y-%m-%d').date()
            today = datetime.utcnow().date()
            if start < today:
                flash('Start date cannot be in the past.', 'danger')
            elif end < start:
                flash('End date must be after start date.', 'danger')
            else:
                window_id = query_db(
                    'INSERT INTO result_windows (name, start_date, end_date, status, created_by, created_at) VALUES (%s, %s, %s, %s, %s, NOW())',
                    (name, start_date, end_date, 'Open', session['user_id']), commit=True,
                )
                audit_log(session['user_id'], 'window_opened', 'result_windows', window_id, get_client_ip(), None, name)
                lecturers = query_db(
                    'SELECT user_id FROM users u JOIN roles r ON u.role_id = r.role_id WHERE r.name = %s AND u.status = %s',
                    ('Lecturer', 'Active'),
                )
                for lecturer in lecturers:
                    notify_user(lecturer['user_id'], 'Submission Window Open', f'Window "{name}" is now open for result uploads.', 'workflow')
                flash('Result window opened.', 'success')
        except ValueError:
            flash('Invalid date format. Use YYYY-MM-DD.', 'danger')
    return redirect(url_for('examiner.dashboard'))


@examiner_bp.route('/window/<int:window_id>/close')
@login_required
@role_required('Examiner')
def close_window(window_id):
    query_db('UPDATE result_windows SET status = %s WHERE window_id = %s', ('Closed', window_id), commit=True)
    audit_log(session['user_id'], 'window_closed', 'result_windows', window_id, get_client_ip())
    flash('Result window closed.', 'success')
    return redirect(url_for('examiner.dashboard'))


@examiner_bp.route('/result/<int:result_id>/approve')
@login_required
@role_required('Examiner')
def approve_result(result_id):
    result = query_db('SELECT * FROM results WHERE result_id = %s AND status = %s', (result_id, 'Pending'), one=True)
    if not result:
        flash('Result not found or already processed.', 'warning')
        return redirect(url_for('examiner.dashboard'))
    query_db(
        'UPDATE results SET status = %s, approved_by = %s, approved_at = NOW() WHERE result_id = %s',
        ('Approved', session['user_id'], result_id), commit=True,
    )
    student = query_db('SELECT user_id FROM students WHERE student_id = %s', (result['student_id'],), one=True)
    if student:
        notify_user(student['user_id'], 'Result Approved', 'A course result has been approved and awaits publication.', 'result')
    audit_log(session['user_id'], 'result_approved', 'results', result_id, get_client_ip())
    flash('Result approved.', 'success')
    return redirect(url_for('examiner.dashboard'))


@examiner_bp.route('/result/<int:result_id>/publish')
@login_required
@role_required('Examiner')
def publish_result(result_id):
    result = query_db('SELECT * FROM results WHERE result_id = %s AND status = %s', (result_id, 'Approved'), one=True)
    if not result:
        flash('Only approved results can be published.', 'warning')
        return redirect(url_for('examiner.dashboard'))
    query_db(
        'UPDATE results SET status = %s, published_at = NOW() WHERE result_id = %s',
        ('Published', result_id), commit=True,
    )
    student = query_db('SELECT user_id FROM students WHERE student_id = %s', (result['student_id'],), one=True)
    if student:
        notify_user(student['user_id'], 'Result Published', 'A new course result is now available to view.', 'result')
    audit_log(session['user_id'], 'result_published', 'results', result_id, get_client_ip())
    flash('Result published to students.', 'success')
    return redirect(url_for('examiner.dashboard'))


@examiner_bp.route('/result/<int:result_id>/reject')
@login_required
@role_required('Examiner')
def reject_result(result_id):
    result = query_db('SELECT * FROM results WHERE result_id = %s', (result_id,), one=True)
    if not result or result['status'] not in ('Pending', 'Approved'):
        flash('Result cannot be rejected in its current state.', 'warning')
        return redirect(url_for('examiner.dashboard'))
    query_db('DELETE FROM results WHERE result_id = %s', (result_id,), commit=True)
    if result['lecturer_id']:
        notify_user(result['lecturer_id'], 'Result Rejected', 'A submitted result was rejected and removed. Please review and resubmit.', 'workflow')
    audit_log(session['user_id'], 'result_rejected', 'results', result_id, get_client_ip())
    flash('Result rejected and removed.', 'success')
    return redirect(url_for('examiner.dashboard'))


@examiner_bp.route('/result/<int:result_id>/lock')
@login_required
@role_required('Examiner')
def lock_result(result_id):
    result = query_db('SELECT * FROM results WHERE result_id = %s', (result_id,), one=True)
    if not result:
        flash('Result not found.', 'warning')
        return redirect(url_for('examiner.dashboard'))
    query_db(
        'UPDATE results SET status = %s, is_locked = 1, updated_at = NOW() WHERE result_id = %s',
        ('Locked', result_id), commit=True,
    )
    audit_log(session['user_id'], 'result_locked', 'results', result_id, get_client_ip())
    flash('Result locked against further changes.', 'success')
    return redirect(url_for('examiner.dashboard'))


@examiner_bp.route('/results/publish-all')
@login_required
@role_required('Examiner')
def publish_all_approved():
    approved = query_db('SELECT result_id, student_id FROM results WHERE status = %s', ('Approved',))
    count = 0
    for row in approved:
        query_db(
            'UPDATE results SET status = %s, published_at = NOW() WHERE result_id = %s',
            ('Published', row['result_id']), commit=True,
        )
        student = query_db('SELECT user_id FROM students WHERE student_id = %s', (row['student_id'],), one=True)
        if student:
            notify_user(student['user_id'], 'Result Published', 'A new course result is now available to view.', 'result')
        count += 1
    audit_log(session['user_id'], 'bulk_publish', 'results', 0, get_client_ip(), None, f'{count} results')
    flash(f'Published {count} approved result(s).', 'success')
    return redirect(url_for('examiner.dashboard'))


@examiner_bp.route('/session/manage', methods=['POST'])
@login_required
@role_required('Examiner')
def manage_session():
    if not validate_form_csrf():
        return redirect(url_for('examiner.dashboard'))
    year = sanitize_text(request.form.get('year'))
    if year:
        query_db(
            'INSERT INTO academic_sessions (session_name, active, created_at) VALUES (%s, 1, NOW())',
            (year,), commit=True,
        )
        flash('Academic session created.', 'success')
    else:
        flash('Session name is required.', 'warning')
    return redirect(url_for('examiner.dashboard'))
