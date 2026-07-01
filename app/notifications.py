from flask import Blueprint, session, redirect, url_for, request
from .db import query_db
from .security import login_required

notifications_bp = Blueprint('notifications', __name__)


def get_notifications(user_id):
    return query_db(
        'SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 15',
        (user_id,),
    )


@notifications_bp.context_processor
def inject_notifications():
    if 'user_id' in session:
        return {'notifications': get_notifications(session['user_id'])}
    return {}


@notifications_bp.route('/notifications/mark-read/<int:notification_id>')
@login_required
def mark_read(notification_id):
    query_db(
        'UPDATE notifications SET is_read = 1 WHERE notification_id = %s AND user_id = %s',
        (notification_id, session['user_id']),
        commit=True,
    )
    return redirect(request.referrer or url_for('auth.dashboard'))


@notifications_bp.route('/notifications/mark-all-read')
@login_required
def mark_all_read():
    query_db(
        'UPDATE notifications SET is_read = 1 WHERE user_id = %s',
        (session['user_id'],),
        commit=True,
    )
    return redirect(request.referrer or url_for('auth.dashboard'))
