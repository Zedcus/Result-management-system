import os
from flask import Flask, g, session, render_template
from .config import Config
from .db import init_db
from .security import attach_security_headers, require_session_timeout
from .auth import auth_bp
from .admin import admin_bp
from .examiner import examiner_bp
from .lecturer import lecturer_bp
from .student import student_bp
from .notifications import notifications_bp
from .utils import ensure_csrf_token


def create_app():
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.from_object(Config)

    init_db(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(examiner_bp, url_prefix='/examiner')
    app.register_blueprint(lecturer_bp, url_prefix='/lecturer')
    app.register_blueprint(student_bp, url_prefix='/student')
    app.register_blueprint(notifications_bp)

    @app.context_processor
    def inject_csrf():
        if session.get('user_id') or session.get('pending_user_id'):
            return {'csrf_token': ensure_csrf_token()}
        return {}

    @app.errorhandler(404)
    def not_found(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template('errors/500.html'), 500

    app.before_request(require_session_timeout)
    app.after_request(attach_security_headers)

    return app
