import pymysql
from flask import g, current_app


def get_db():
    if 'db' not in g:
        mysql_config = current_app.config['MYSQL'].copy()
        cursorclass = mysql_config.pop('cursorclass')
        mysql_config['cursorclass'] = pymysql.cursors.DictCursor
        g.db = pymysql.connect(**mysql_config)
    return g.db


def query_db(query, args=None, commit=False, one=False):
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(query, args or ())
        if commit:
            db.commit()
        if query.strip().upper().startswith('SELECT'):
            return cursor.fetchone() if one else cursor.fetchall()
        return cursor.lastrowid


def init_db(app):
    @app.teardown_appcontext
    def close_db(exception=None):
        db = g.pop('db', None)
        if db is not None:
            db.close()
