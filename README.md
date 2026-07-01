# ISMS Project

A Flask-based academic **Result Management System** for managing result upload, review, approval, publishing, and student access.

This project is designed to be a secure internal system with role-based access, two-factor authentication for sensitive roles, audit logging, and PDF generation for student records.

## What this project does

- Lets examiners open and close result submission windows
- Lets lecturers upload single results or bulk CSV results
- Lets examiners review and approve/reject/publish results
- Lets students view published results and download official PDF transcripts
- Lets administrators manage users, courses, students, sessions, and security logs
- Tracks every important event with audit records and login activity

## Core roles

- **Administrator**: manage users, students, courses, sessions, and security logs
- **Examiner**: control result windows, approve/reject results, publish to students
- **Lecturer**: upload results, manage assigned courses, and submit batches
- **Student**: view results, download PDF slip and transcript

## Key features

- Role-based workflows for secure academic operations
- Email OTP 2FA for Administrator and Examiner logins
- CSRF protection on all forms and security headers in every response
- 30-minute session timeout and active session enforcement
- Brute-force lockout after repeated login failures
- MySQL trigger-backed audit trail for result changes
- Local CSS/JavaScript only — no CDN dependencies
- PDF generation for student result slip and transcript

## Prerequisites

- Python 3.10 or newer
- MySQL 8.x
- `pip` and virtual environment support

## Installation

1. Clone the repository and enter the project folder:

```bash
git clone <repo-url>
cd isms-project
```

2. Create and activate a Python virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

3. Install requirements:

```bash
pip install -r requirements.txt
```

## Database setup

Create the database schema and sample data:

```bash
mysql -u root -p < schema.sql
```

## Environment configuration

Copy `.env.example` to `.env`, then update values as needed.

Example environment variables:

```bash
MYSQL_HOST=127.0.0.1
MYSQL_USER=admin
MYSQL_PASSWORD=admin123
MYSQL_DB=rms_db
SECRET_KEY='your-secret-key'
SMTP_HOST=localhost
SMTP_PORT=1025
EMAIL_FROM='noreply@rms.local'
SMTP2GO_ENABLED=false
```

For production email, enable SMTP2GO and set `SMTP2GO_API_KEY`.

## Run locally

Use the provided application entrypoint:

```bash
python run.py
```

The app will be available at **http://localhost:5000**.

## Local email testing

Use the built-in SMTP debug server for OTP email output:

```bash
chmod +x smtp.sh
./smtp.sh
```

Incoming OTP emails will print to the terminal.

## Default demo accounts

| Role | Username | Password |
|------|----------|----------|
| Administrator | `admin` | `Password123!` |
| Examiner | `examiner1` | `ExaminerPass1!` |
| Lecturer | `lecturer1` | `LecturerPass1!` |
| Student | `student1` | `StudentPass1!` |

> Administrator and Examiner accounts require OTP after the password step. OTP codes appear in the SMTP debug terminal when using local email testing.

## Result workflow

1. Examiner opens a result submission window
2. Lecturer uploads single or bulk results for a selected window
3. Examiner reviews results and approves/rejects them
4. Examiner publishes approved results
5. Student views published results and downloads PDF records

### Status meanings

| Status | Description |
|--------|-------------|
| Pending | Uploaded and waiting examiner review |
| Approved | Verified and ready to publish |
| Published | Visible to the student |
| Locked | Protected from further edits |

## Project structure

```text
isms-project/
├── run.py                  # App entry point
├── schema.sql              # DB schema, triggers, views, sample data
├── requirements.txt
├── .env.example            # Example environment variables
├── smtp.sh                 # Local SMTP debug server for OTP development
├── app/
│   ├── __init__.py         # Flask app factory and blueprint registration
│   ├── config.py           # Environment loading and configuration
│   ├── auth.py             # Login, OTP, profile, password change
│   ├── admin.py            # Admin pages and reports
│   ├── examiner.py         # Examiner workflows and result actions
│   ├── lecturer.py         # Lecturer upload pages and validation
│   ├── student.py          # Student views and PDF generation
│   ├── security.py         # RBAC, CSRF, session timeout, headers
│   ├── notifications.py    # In-app notification handling
│   ├── logs.py             # Security and activity logging
│   ├── utils.py            # Helpers for hashing, email, grading, validation
│   ├── db.py               # MySQL connection helper
│   ├── templates/          # Jinja2 HTML templates
│   └── static/             # CSS and JavaScript assets
```

## Testing

Run the test suite:

```bash
pytest
```

## Notes

- The application uses only local assets; no CDN-provided CSS or JS is required.
- The `.env` file is loaded automatically by `app/config.py`.
- For production, enable HTTPS and use secure session cookie settings in `app/config.py`.

## License

Academic project — RMS Result Management System.
