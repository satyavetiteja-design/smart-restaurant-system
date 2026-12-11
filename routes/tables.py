from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from extensions import db
from models import DiningTable, Employee, Role, Reservation
from utils import role_required
import services

bp = Blueprint("tables", __name__, url_prefix="/tables")


@bp.route("/")
@role_required("waiter", "cashier")
def index():
    waiters = Employee.query.join(Role, Employee.role_id == Role.id).filter(Role.name == "waiter").all()
    res = Reservation.query.filter_by(status="booked").order_by(Reservation.reserved_for).all()
    return render_template("tables.html", tables=DiningTable.query.order_by(DiningTable.number).all(),
                           waiters=waiters, reservations=res)


@bp.route("/add", methods=["POST"])
@role_required()
def add():
    try:
        db.session.add(DiningTable(number=int(request.form["number"]), capacity=int(request.form.get("capacity") or 4)))
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash("Table number already exists", "danger")
    return redirect(url_for("tables.index"))


@bp.route("/<int:tid>/update", methods=["POST"])
@role_required("waiter", "cashier")
def update(tid):
    t = db.get_or_404(DiningTable, tid)
    status, wid = request.form.get("status"), request.form.get("waiter_id")
    if status in ("available", "occupied", "reserved", "cleaning"):
        t.status = status
    if wid is not None:
        t.waiter_id = int(wid) if wid else None
    db.session.commit()
    if status == "available":
        services.notify(f"Table {t.number} is now available", "table", "waiter")
    services.refresh()
    return redirect(url_for("tables.index"))


@bp.route("/reserve", methods=["POST"])
@role_required("waiter")
def reserve():
    f = request.form
    try:
        when = datetime.strptime(f["reserved_for"], "%Y-%m-%dT%H:%M")
        t = db.get_or_404(DiningTable, int(f["table_id"]))
        if Reservation.query.filter_by(table_id=t.id, status="booked", reserved_for=when).first():
            raise ValueError("Table already reserved at that time")
        db.session.add(Reservation(table_id=t.id, customer_name=f["customer_name"], phone=f.get("phone"),
                                   guests=int(f.get("guests") or 2), reserved_for=when))
        if t.status == "available" and (when - datetime.now()).total_seconds() < 3600 * 2:
            t.status = "reserved"
        db.session.commit()
        flash("Reservation booked", "success")
    except ValueError as e:
        db.session.rollback()
        flash(str(e), "danger")
    return redirect(url_for("tables.index"))


@bp.route("/reservation/<int:rid>/<action>", methods=["POST"])
@role_required("waiter")
def reservation_action(rid, action):
    r = db.get_or_404(Reservation, rid)
    if action == "seat":
        r.status, r.table.status = "seated", "occupied"
    elif action == "cancel":
        r.status = "cancelled"
        if r.table.status == "reserved":
            r.table.status = "available"
    db.session.commit()
    return redirect(url_for("tables.index"))
