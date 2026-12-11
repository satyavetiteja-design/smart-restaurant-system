from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from sqlalchemy import or_
from extensions import db
from models import KitchenTask, OrderItem, Order
from utils import role_required
import services

bp = Blueprint("kitchen", __name__, url_prefix="/kitchen")


@bp.route("/")
@role_required("chef")
def board():
    services.check_delays()
    q = KitchenTask.query.filter(KitchenTask.status.in_(["pending", "preparing"]))
    if current_user.role_name == "chef" and current_user.employee:
        q = q.filter(or_(KitchenTask.chef_id == current_user.employee.id, KitchenTask.chef_id.is_(None)))
    tasks = q.all()
    now = datetime.now()
    rows = []
    for t in tasks:
        o = t.order_item.order
        waited = (now - (o.confirmed_at or o.created_at)).total_seconds() / 60
        rows.append({"t": t, "o": o, "waited": round(waited), "late": services.is_delayed(o),
                     "prio": waited + t.order_item.food.prep_time * 0.5})   # waiting time + dish length
    rows.sort(key=lambda r: -r["prio"])
    return render_template("kitchen.html", rows=rows)


def _task(tid):
    return db.get_or_404(KitchenTask, tid)


@bp.route("/<int:tid>/claim", methods=["POST"])
@role_required("chef")
def claim(tid):
    t = _task(tid)
    if current_user.employee and not t.chef_id:
        t.chef_id = current_user.employee.id
        db.session.commit()
    return redirect(url_for("kitchen.board"))


@bp.route("/<int:tid>/start", methods=["POST"])
@role_required("chef")
def start(tid):
    try:
        services.start_task(_task(tid))
    except ValueError as e:
        db.session.rollback()
        flash(str(e), "danger")
    return redirect(url_for("kitchen.board"))


@bp.route("/<int:tid>/ready", methods=["POST"])
@role_required("chef")
def ready(tid):
    try:
        services.finish_task(_task(tid))
    except ValueError as e:
        db.session.rollback()
        flash(str(e), "danger")
    return redirect(url_for("kitchen.board"))
