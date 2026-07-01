from flask import Blueprint, render_template, send_file, session, redirect, url_for, flash
from io import BytesIO
from datetime import datetime
from fpdf import FPDF
from .db import query_db
from .security import login_required, role_required

student_bp = Blueprint('student', __name__)


# ─── PDF helpers ────────────────────────────────────────────────────────────

def _grade_color(grade):
    return {
        'A': (63, 185, 80),
        'B': (47, 129, 247),
        'C': (210, 153, 34),
    }.get(grade, (248, 81, 73))


def _pdf_safe_text(value):
    if value is None:
        return ''
    text = str(value)
    text = text.replace('…', '...')
    return text.encode('latin-1', 'replace').decode('latin-1')


def build_result_pdf(student, results, title='Academic Result Slip', subtitle=''):
    pdf = FPDF('P', 'mm', 'A4')
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # Page border
    pdf.set_draw_color(70, 130, 180)
    pdf.set_line_width(0.6)
    pdf.rect(10, 10, 190, 277)

    # Top corner RMS mark
    pdf.set_font('Helvetica', 'B', 16)
    pdf.set_text_color(170, 170, 170)
    pdf.set_xy(138, 12)
    pdf.cell(62, 8, 'RMS', align='R')

    # Header
    pdf.set_font('Helvetica', 'B', 18)
    pdf.set_text_color(24, 36, 60)
    pdf.set_xy(14, 18)
    pdf.cell(0, 10, 'Result Management System')

    pdf.set_font('Helvetica', '', 10)
    pdf.set_text_color(100, 110, 125)
    pdf.set_xy(14, 26)
    pdf.cell(0, 6, 'Official student academic document')

    if subtitle:
        pdf.set_font('Helvetica', 'B', 12)
        pdf.set_text_color(47, 129, 247)
        pdf.set_xy(14, 34)
        pdf.cell(0, 8, _pdf_safe_text(subtitle))

    # Student details
    detail_y = 46 if subtitle else 40
    pdf.set_fill_color(245, 247, 251)
    pdf.set_draw_color(200, 210, 220)
    pdf.rect(14, detail_y, 182, 34, 'DF')
    pdf.set_font('Helvetica', 'B', 10)
    pdf.set_text_color(45, 55, 75)
    pdf.set_xy(18, detail_y + 6)
    pdf.cell(0, 6, 'Student Information')

    pdf.set_font('Helvetica', '', 10)
    pdf.set_text_color(70, 82, 100)
    pdf.set_xy(18, detail_y + 14)
    pdf.cell(90, 6, f'Name: {_pdf_safe_text(student.get("first_name", ""))} {_pdf_safe_text(student.get("last_name", ""))}')
    pdf.set_xy(18, detail_y + 20)
    pdf.cell(90, 6, f'Student No: {_pdf_safe_text(student.get("student_number", ""))}')
    pdf.set_xy(108, detail_y + 14)
    pdf.cell(90, 6, f'Programme: {_pdf_safe_text(student.get("programme", ""))}')
    pdf.set_xy(108, detail_y + 20)
    pdf.cell(90, 6, f'Year: {_pdf_safe_text(student.get("year", ""))}')
    pdf.set_xy(18, detail_y + 26)
    pdf.cell(0, 6, f'Date: {datetime.utcnow().strftime("%Y-%m-%d")}', align='L')

    # Course header for a single result slip
    table_y = detail_y + 40
    if len(results) == 1 and title.lower().startswith('course'):
        result = results[0]
        pdf.set_font('Helvetica', 'B', 12)
        pdf.set_text_color(47, 129, 247)
        pdf.set_xy(14, table_y)
        course_title = _pdf_safe_text(result.get('title', ''))
        if len(course_title) > 48:
            course_title = course_title[:45] + '...'
        pdf.cell(0, 8, f'{_pdf_safe_text(result.get("code", ""))} — {course_title}')
        pdf.set_font('Helvetica', '', 9)
        pdf.set_text_color(95, 105, 120)
        pdf.set_xy(14, table_y + 6)
        pdf.multi_cell(0, 5, 'This course result slip shows the student performance for the selected module.', border=0)
        table_y += 15

    # Table header
    pdf.set_xy(14, table_y)
    pdf.set_fill_color(47, 129, 247)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Helvetica', 'B', 10)
    headers = ['Course', 'Title', 'Score', 'Grade', 'Status']
    col_widths = [32, 88, 22, 22, 30]
    for i, header in enumerate(headers):
        pdf.cell(col_widths[i], 8, header, border=0, ln=0, align='C', fill=True)
    pdf.ln(8)

    pdf.set_font('Helvetica', '', 9)
    pdf.set_text_color(35, 45, 65)
    total_score = 0
    published = [r for r in results if r.get('status') == 'Published']

    for idx, r in enumerate(results):
        y = pdf.get_y()
        if y > 265:
            pdf.add_page()
            pdf.set_xy(14, 18)
            pdf.set_font('Helvetica', 'B', 10)
            pdf.set_fill_color(47, 129, 247)
            pdf.set_text_color(255, 255, 255)
            for i, header in enumerate(headers):
                pdf.cell(col_widths[i], 8, header, border=0, ln=0, align='C', fill=True)
            pdf.ln(8)
            pdf.set_font('Helvetica', '', 9)
            pdf.set_text_color(35, 45, 65)
            y = pdf.get_y()

        if idx % 2 == 0:
            pdf.set_fill_color(245, 247, 251)
            pdf.rect(14, y, sum(col_widths), 8, 'F')

        pdf.set_xy(14, y)
        pdf.cell(col_widths[0], 8, _pdf_safe_text(r.get('code', '')), border=0)
        title_text = _pdf_safe_text(r.get('title', ''))
        if len(title_text) > 50:
            title_text = title_text[:47] + '...'
        pdf.cell(col_widths[1], 8, title_text, border=0)
        pdf.cell(col_widths[2], 8, _pdf_safe_text(f'{float(r.get("score", 0)):.2f}' if r.get('status') == 'Published' else '-'), border=0, align='C')
        pdf.cell(col_widths[3], 8, _pdf_safe_text(str(r.get('grade', '')) if r.get('status') == 'Published' else '-'), border=0, align='C')
        pdf.cell(col_widths[4], 8, _pdf_safe_text(r.get('status', '')), border=0, align='C')
        pdf.ln(8)
        if r.get('status') == 'Published':
            total_score += float(r.get('score', 0))

    if published:
        avg = total_score / len(published)
        pdf.set_xy(14, pdf.get_y() + 6)
        pdf.set_fill_color(245, 247, 251)
        pdf.rect(14, pdf.get_y() - 2, 182, 14, 'F')
        pdf.set_font('Helvetica', 'B', 10)
        pdf.set_text_color(47, 129, 247)
        pdf.cell(0, 6, f'Published Courses: {len(published)}   |   Average Score: {avg:.1f}')

    pdf.set_draw_color(200, 210, 220)
    pdf.set_line_width(0.4)
    pdf.line(14, 286, 196, 286)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(120, 130, 140)
    pdf.set_xy(14, 288)
    pdf.cell(0, 5, f'Generated by RMS · {datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")}', ln=0)

    buf = BytesIO()
    pdf.output(buf)
    buf.seek(0)
    return buf


# ─── Routes ──────────────────────────────────────────────────────────────────

@student_bp.route('/dashboard')
@login_required
@role_required('Student')
def dashboard():
    student = query_db('SELECT * FROM students WHERE user_id = %s', (session['user_id'],), one=True)
    results = query_db(
        'SELECT r.*, c.code, c.title, rw.name AS window_name FROM results r '
        'JOIN courses c ON r.course_id = c.course_id '
        'JOIN result_windows rw ON r.window_id = rw.window_id '
        'WHERE r.student_id = %s ORDER BY r.uploaded_at DESC',
        (student['student_id'],),
    )
    published = [r for r in results if r['status'] == 'Published']
    average = round(sum(r['score'] for r in published) / len(published), 1) if published else None
    return render_template('student/dashboard.html', student=student, results=results, average=average)


@student_bp.route('/results')
@login_required
@role_required('Student')
def results():
    student = query_db('SELECT * FROM students WHERE user_id = %s', (session['user_id'],), one=True)
    results = query_db(
        'SELECT r.*, c.code, c.title, rw.name AS window_name FROM results r '
        'JOIN courses c ON r.course_id = c.course_id '
        'JOIN result_windows rw ON r.window_id = rw.window_id '
        'WHERE r.student_id = %s ORDER BY r.uploaded_at DESC',
        (student['student_id'],),
    )
    return render_template('student/results.html', student=student, results=results)


@student_bp.route('/transcript')
@login_required
@role_required('Student')
def transcript():
    student = query_db('SELECT * FROM students WHERE user_id = %s', (session['user_id'],), one=True)
    results = query_db(
        'SELECT r.*, c.code, c.title, rw.name AS window_name FROM results r '
        'JOIN courses c ON r.course_id = c.course_id '
        'JOIN result_windows rw ON r.window_id = rw.window_id '
        'WHERE r.student_id = %s ORDER BY r.uploaded_at DESC',
        (student['student_id'],),
    )
    published = [r for r in results if r['status'] == 'Published']
    average = round(sum(r['score'] for r in published) / len(published), 1) if published else None
    return render_template('student/transcript.html', student=student, published=published, average=average)


@student_bp.route('/result/<int:result_id>/download')
@login_required
@role_required('Student')
def download_result(result_id):
    student = query_db('SELECT * FROM students WHERE user_id = %s', (session['user_id'],), one=True)
    result = query_db(
        'SELECT r.*, c.code, c.title FROM results r JOIN courses c ON r.course_id = c.course_id '
        'WHERE r.result_id = %s AND r.student_id = %s',
        (result_id, student['student_id']), one=True,
    )
    if not result:
        flash('Result not found.', 'danger')
        return redirect(url_for('student.results'))
    if result['status'] != 'Published':
        flash('Only published results can be downloaded.', 'warning')
        return redirect(url_for('student.results'))
    buf = build_result_pdf(student, [result], 'Course Result Slip')
    return send_file(buf, as_attachment=True, download_name=f'result_{result["code"]}.pdf', mimetype='application/pdf')


@student_bp.route('/transcript/download')
@login_required
@role_required('Student')
def download_transcript():
    student = query_db('SELECT * FROM students WHERE user_id = %s', (session['user_id'],), one=True)
    results = query_db(
        'SELECT r.*, c.code, c.title FROM results r JOIN courses c ON r.course_id = c.course_id '
        'WHERE r.student_id = %s AND r.status = %s ORDER BY c.code',
        (student['student_id'], 'Published'),
    )
    if not results:
        flash('No published results available for transcript.', 'warning')
        return redirect(url_for('student.results'))
    buf = build_result_pdf(student, results, 'Academic Transcript', 'Official Transcript of Results')
    return send_file(buf, as_attachment=True, download_name='academic_transcript.pdf', mimetype='application/pdf')
