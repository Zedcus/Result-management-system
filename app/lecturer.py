from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from .db import query_db
from .security import login_required, role_required, validate_form_csrf, audit_log
from .utils import sanitize_text, grade_for_score, validate_score, get_client_ip, notify_user

lecturer_bp = Blueprint('lecturer', __name__)


@lecturer_bp.route('/dashboard')
@login_required
@role_required('Lecturer')
def dashboard():
    courses = query_db('SELECT * FROM courses WHERE lecturer_id = %s', (session['user_id'],))
    windows = query_db('SELECT * FROM result_windows WHERE status = %s ORDER BY start_date DESC', ('Open',))
    students = query_db('SELECT * FROM students ORDER BY last_name')
    results = query_db(
        'SELECT r.*, s.student_number, s.first_name, s.last_name, c.code FROM results r '
        'JOIN students s ON r.student_id = s.student_id JOIN courses c ON r.course_id = c.course_id '
        'WHERE r.lecturer_id = %s ORDER BY r.uploaded_at DESC',
        (session['user_id'],),
    )
    return render_template('lecturer/dashboard.html', courses=courses, windows=windows, results=results, students=students)


@lecturer_bp.route('/upload')
@login_required
@role_required('Lecturer')
def upload():
    courses = query_db('SELECT * FROM courses WHERE lecturer_id = %s', (session['user_id'],))
    windows = query_db('SELECT * FROM result_windows WHERE status = %s ORDER BY start_date DESC', ('Open',))
    students = query_db('SELECT * FROM students ORDER BY last_name')
    return render_template('lecturer/upload.html', courses=courses, windows=windows, students=students)


@lecturer_bp.route('/bulk-upload')
@login_required
@role_required('Lecturer')
def bulk_upload():
    windows = query_db('SELECT * FROM result_windows WHERE status = %s ORDER BY start_date DESC', ('Open',))
    return render_template('lecturer/bulk_upload.html', windows=windows)


@lecturer_bp.route('/my-results')
@login_required
@role_required('Lecturer')
def my_results():
    results = query_db(
        'SELECT r.*, s.student_number, s.first_name, s.last_name, c.code, rw.name AS window_name FROM results r '
        'JOIN students s ON r.student_id = s.student_id JOIN courses c ON r.course_id = c.course_id '
        'LEFT JOIN result_windows rw ON r.window_id = rw.window_id '
        'WHERE r.lecturer_id = %s ORDER BY r.uploaded_at DESC',
        (session['user_id'],),
    )
    return render_template('lecturer/my_results.html', results=results)


@lecturer_bp.route('/my-courses')
@login_required
@role_required('Lecturer')
def my_courses():
    courses = query_db('SELECT * FROM courses WHERE lecturer_id = %s ORDER BY code', (session['user_id'],))
    return render_template('lecturer/my_courses.html', courses=courses)


@lecturer_bp.route('/upload-results')
@login_required
@role_required('Lecturer')
def upload_results():
    courses = query_db('SELECT * FROM courses WHERE lecturer_id = %s', (session['user_id'],))
    windows = query_db('SELECT * FROM result_windows WHERE status = %s ORDER BY start_date DESC', ('Open',))
    students = query_db('SELECT * FROM students ORDER BY last_name')
    return render_template('lecturer/upload_results.html', courses=courses, windows=windows, students=students)


@lecturer_bp.route('/result/upload', methods=['POST'])
@login_required
@role_required('Lecturer')
def upload_result():
    if not validate_form_csrf():
        return redirect(url_for('lecturer.upload_results'))
    student_id = request.form.get('student_id')
    course_id = request.form.get('course_id')
    score = request.form.get('score')
    window_id = request.form.get('window_id')

    if not student_id or not course_id or not score or not window_id:
        flash('All fields are required to upload a result.', 'warning')
        return redirect(url_for('lecturer.upload_results'))

    valid, score_value = validate_score(score)
    if not valid:
        flash(score_value, 'danger')
        return redirect(url_for('lecturer.upload_results'))

    window = query_db('SELECT * FROM result_windows WHERE window_id = %s AND status = %s', (window_id, 'Open'), one=True)
    if not window:
        flash('Selected submission window is not open.', 'danger')
        return redirect(url_for('lecturer.upload_results'))

    course = query_db('SELECT * FROM courses WHERE course_id = %s AND lecturer_id = %s', (course_id, session['user_id']), one=True)
    if not course:
        flash('You are not assigned to this course.', 'danger')
        return redirect(url_for('lecturer.upload_results'))

    duplicate = query_db(
        'SELECT result_id FROM results WHERE student_id = %s AND course_id = %s AND window_id = %s',
        (student_id, course_id, window_id), one=True,
    )
    if duplicate:
        flash('A result for this student, course, and window already exists.', 'warning')
        return redirect(url_for('lecturer.upload_results'))

    result_id = query_db(
        'INSERT INTO results (student_id, course_id, lecturer_id, window_id, score, grade, status, uploaded_at) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())',
        (student_id, course_id, session['user_id'], window_id, score_value, grade_for_score(score_value), 'Pending'), commit=True,
    )
    examiners = query_db(
        'SELECT user_id FROM users u JOIN roles r ON u.role_id = r.role_id WHERE r.name = %s AND u.status = %s',
        ('Examiner', 'Active'),
    )
    for examiner in examiners:
        notify_user(examiner['user_id'], 'New Result Submitted', f'Result pending approval for course {course["code"]}.', 'workflow')
    audit_log(session['user_id'], 'result_uploaded', 'results', result_id, get_client_ip())
    flash('Result uploaded successfully.', 'success')
    return redirect(url_for('lecturer.upload_results'))


@lecturer_bp.route('/result/<int:result_id>/edit', methods=['POST'])
@login_required
@role_required('Lecturer')
def edit_result(result_id):
    if not validate_form_csrf():
        return redirect(url_for('lecturer.dashboard'))
    score = request.form.get('score')
    result = query_db('SELECT * FROM results WHERE result_id = %s AND lecturer_id = %s', (result_id, session['user_id']), one=True)
    if not result:
        flash('Result not found or access denied.', 'danger')
        return redirect(url_for('lecturer.dashboard'))
    window = query_db('SELECT * FROM result_windows WHERE window_id = %s', (result['window_id'],), one=True)
    if window['status'] != 'Open' or result['status'] in ('Locked', 'Published'):
        flash('Cannot edit locked, published, or closed-window results.', 'warning')
        return redirect(url_for('lecturer.dashboard'))
    valid, score_value = validate_score(score)
    if not valid:
        flash(score_value, 'danger')
        return redirect(url_for('lecturer.dashboard'))
    query_db(
        'UPDATE results SET score = %s, grade = %s, status = %s, updated_at = NOW() WHERE result_id = %s',
        (score_value, grade_for_score(score_value), 'Pending', result_id), commit=True,
    )
    audit_log(session['user_id'], 'result_edited', 'results', result_id, get_client_ip())
    flash('Result updated successfully.', 'success')
    return redirect(url_for('lecturer.dashboard'))


@lecturer_bp.route('/result/upload-csv', methods=['POST'])
@login_required
@role_required('Lecturer')
def upload_csv():
    if not validate_form_csrf():
        return redirect(url_for('lecturer.bulk_upload'))
    file = request.files.get('csv_file')
    selected_window_id = request.form.get('window_id')
    if not file or not file.filename.lower().endswith('.csv'):
        flash('A valid CSV file is required.', 'danger')
        return redirect(url_for('lecturer.bulk_upload'))
    selected_window = query_db(
        'SELECT * FROM result_windows WHERE window_id = %s AND status = %s',
        (selected_window_id, 'Open'), one=True,
    )
    if not selected_window:
        flash('Select an open submission window before importing CSV results.', 'warning')
        return redirect(url_for('lecturer.bulk_upload'))
    content = file.read()
    if len(content) > 2 * 1024 * 1024:
        flash('CSV file must be smaller than 2MB.', 'danger')
        return redirect(url_for('lecturer.bulk_upload'))
    rows = content.decode('utf-8').splitlines()
    created = 0
    skipped = 0
    for row in rows[1:]:
        cols = [sanitize_text(value) for value in row.split(',')]
        if len(cols) < 4:
            skipped += 1
            continue
        student_id, course_id, score, window_id = cols[:4]
        valid, score_value = validate_score(score)
        if not valid:
            skipped += 1
            continue
        window_id = selected_window_id
        course = query_db('SELECT * FROM courses WHERE course_id = %s AND lecturer_id = %s', (course_id, session['user_id']), one=True)
        if not course:
            skipped += 1
            continue
        duplicate = query_db(
            'SELECT result_id FROM results WHERE student_id = %s AND course_id = %s AND window_id = %s',
            (student_id, course_id, window_id), one=True,
        )
        if duplicate:
            skipped += 1
            continue
        query_db(
            'INSERT INTO results (student_id, course_id, lecturer_id, window_id, score, grade, status, uploaded_at) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())',
            (student_id, course_id, session['user_id'], window_id, score_value, grade_for_score(score_value), 'Pending'), commit=True,
        )
        created += 1
    flash(f'CSV import completed for {selected_window["name"]}: {created} uploaded, {skipped} skipped.', 'success')
    return redirect(url_for('lecturer.bulk_upload'))
