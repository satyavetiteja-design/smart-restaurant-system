from functools import wraps
from flask import abort, current_app
from flask_login import current_user
from sqlalchemy import func
from extensions import db


def role_required(*roles):
    """Admin always passes; other roles must be listed."""
    def deco(f):
        @wraps(f)
        def wrapped(*a, **k):
            if not current_user.is_authenticated:
                return current_app.login_manager.unauthorized()
            if current_user.role_name != "admin" and current_user.role_name not in roles:
                abort(403)
            return f(*a, **k)
        return wrapped
    return deco


def paginate(query, per_page=10):
    from flask import request
    page = request.args.get("page", 1, type=int)
    return query.paginate(page=page, per_page=per_page, error_out=False)
