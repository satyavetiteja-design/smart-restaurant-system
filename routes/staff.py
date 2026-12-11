from collections import defaultdict
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import current_user, login_required
from extensions import db
from models import Employee, User, Role, Attendance, Shift, Order, KitchenTask
from utils import role_required, paginate
import services

bp = Blueprint("staff", __name__, url_prefix="/staff")


@bp.route("/")
@role_required()
def index():
    q = Employee.query
    term = request.args.get("q", "").strip()
    if term:
        q = q.filter(Employee.full_name.ilike(f"%{term}%"))
    page = paginate(q.order_by(Employee.full_name))
    load = {}
    for e in page.items:
        load[e.id] = (Order.query.filter_by(waiter_id=e.id).count() if e.role.name == "waiter" else
                      KitchenTask.query.filter(KitchenTask.chef_id == e.id,
                                               KitchenTask.status.in_(["pending", "preparing"])).count())
    return render_template("staff.html", page=page, roles=Role.query.filter(Role.name != "admin").all(), term=term, load=load)


@bp.route("/add", methods=["POST"])
@role_required()
def add():
    f = request.form
    try:
        if User.query.filter((User.username == f["username"]) | (User.email == f["email"])).first():
            raise ValueError("Username or email already exists")
        role = db.session.get(Role, int(f["role_id"]))
        u = User(username=f["username"].strip(), email=f["email"].strip(), role=role)
        u.set_password(f["password"])
        db.session.add(u)
        db.session.flush()
        db.session.add(Employee(user_id=u.id, full_name=f["full_name"], phone=f.get("phone"), address=f.get("address"),
                                role_id=role.id, hourly_rate=float(f.get("hourly_rate") or 100),
                                specialty=f.get("specialty") or None))
        db.session.commit()
        flash("Employee added", "success")
    except Exception as e:
        db.session.rollback()
        flash(str(e), "danger")
    return redirect(url_for("staff.index"))


@bp.route("/<int:eid>/remove", methods=["POST"])
@role_required()
def remove(eid):
    e = db.get_or_404(Employee, eid)
    if e.user and e.user.id == current_user.id:
        flash("You cannot remove yourself", "danger")
    else:   # deactivate login, keep history intact
        if e.user:
            e.user.active = False
        e.is_available = False
        db.session.commit()
        flash("Employee deactivated (history preserved)", "success")
    return redirect(url_for("staff.index"))


@bp.route("/<int:eid>/availability", methods=["POST"])
@role_required()
def availability(eid):
    e = db.get_or_404(Employee, eid)
    e.is_available = not e.is_available
    db.session.commit()
    return redirect(url_for("staff.index"))


@bp.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    me = current_user.employee
    if request.method == "POST":
        emp = db.session.get(Employee, int(request.form.get("employee_id") or (me.id if me else 0)))
        if not emp or (current_user.role_name != "admin" and emp.id != (me.id if me else None)):
            flash("Not allowed", "danger")
            return redirect(url_for("staff.attendance"))
        open_rec = Attendance.query.filter_by(employee_id=emp.id, check_out=None).first()
        if request.form["action"] == "in" and not open_rec:
            db.session.add(Attendance(employee_id=emp.id))
            db.session.commit()
            services.notify(f"{emp.full_name} checked in", "attendance", "admin")
        elif request.form["action"] == "out" and open_rec:
            open_rec.check_out = datetime.now()
            db.session.commit()
            services.notify(f"{emp.full_name} checked out", "attendance", "admin")
        return redirect(url_for("staff.attendance"))
    q = Attendance.query
    if current_user.role_name != "admin":
        q = q.filter_by(employee_id=me.id if me else 0)
    records = q.order_by(Attendance.check_in.desc()).limit(60).all()
    ot_after = current_app.config["OVERTIME_AFTER_HOURS"]
    summary = defaultdict(lambda: {"hours": 0.0, "overtime": 0.0})
    for r in q.all():
        s = summary[r.employee.full_name]
        s["hours"] += r.hours
        s["overtime"] += max(0, r.hours - ot_after)
    open_ids = {a.employee_id for a in Attendance.query.filter_by(check_out=None).all()}
    emps = Employee.query.all() if current_user.role_name == "admin" else ([me] if me else [])
    return render_template("attendance.html", records=records, summary=summary, emps=emps, open_ids=open_ids,
                           ot_after=ot_after)


@bp.route("/shifts", methods=["GET", "POST"])
@role_required()
def shifts():
    if request.method == "POST":
        f = request.form
        try:
            db.session.add(Shift(employee_id=int(f["employee_id"]), shift_date=datetime.strptime(f["shift_date"], "%Y-%m-%d").date(),
                                 start_time=datetime.strptime(f["start_time"], "%H:%M").time(),
                                 end_time=datetime.strptime(f["end_time"], "%H:%M").time()))
            db.session.commit()
            flash("Shift scheduled", "success")
        except ValueError:
            flash("Invalid date/time", "danger")
        return redirect(url_for("staff.shifts"))
    q = Shift.query.filter(Shift.shift_date >= date.today()).order_by(Shift.shift_date, Shift.start_time)
    return render_template("shifts.html", page=paginate(q), emps=Employee.query.order_by(Employee.full_name).all())


@bp.route("/shifts/<int:sid>/delete", methods=["POST"])
@role_required()
def shift_delete(sid):
    db.session.delete(db.get_or_404(Shift, sid))
    db.session.commit()
    return redirect(url_for("staff.shifts"))
