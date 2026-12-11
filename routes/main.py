from flask import Blueprint, render_template, jsonify, request, redirect, url_for
from flask_login import login_required, current_user
from sqlalchemy import or_
from extensions import db
from models import Notification
from utils import role_required
import services

bp = Blueprint("main", __name__)


@bp.route("/dashboard")
@role_required("admin")
def dashboard():
    services.check_delays()
    return render_template("dashboard.html")


@bp.route("/api/stats")
@role_required("admin")
def api_stats():
    return jsonify(services.dashboard_stats())


@bp.route("/notifications")
@login_required
def notifications():
    q = Notification.query
    if current_user.role_name != "admin":
        q = q.filter(or_(Notification.target_role.is_(None), Notification.target_role == current_user.role_name))
    items = q.order_by(Notification.created_at.desc()).limit(100).all()
    return render_template("notifications.html", items=items)


@bp.route("/notifications/read", methods=["POST"])
@login_required
def mark_read():
    Notification.query.update({"is_read": True})
    db.session.commit()
    return redirect(url_for("main.notifications"))
