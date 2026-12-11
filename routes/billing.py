from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from extensions import db
from models import Order, Payment, Feedback
from utils import role_required, paginate
import services

bp = Blueprint("billing", __name__, url_prefix="/billing")


@bp.route("/")
@role_required("cashier")
def index():
    unbilled = [o for o in Order.query.filter(Order.status.in_(["Ready to Serve", "Served", "Completed"]))
                .order_by(Order.created_at).all() if not o.payment]
    pending = Payment.query.filter_by(status="pending").all()
    q = Payment.query.filter_by(status="paid")
    method = request.args.get("method")
    if method:
        q = q.filter_by(method=method)
    return render_template("billing.html", unbilled=unbilled, pending=pending,
                           page=paginate(q.order_by(Payment.paid_at.desc())), method=method or "")


@bp.route("/generate/<int:oid>", methods=["POST"])
@role_required("cashier")
def generate(oid):
    try:
        p = services.generate_bill(db.get_or_404(Order, oid), request.form.get("discount") or 0)
        return redirect(url_for("billing.invoice", pid=p.id))
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for("billing.index"))


@bp.route("/<int:pid>")
@role_required("cashier")
def invoice(pid):
    return render_template("invoice.html", p=db.get_or_404(Payment, pid))


@bp.route("/<int:pid>/pay", methods=["POST"])
@role_required("cashier")
def pay(pid):
    try:
        services.pay(db.get_or_404(Payment, pid), request.form["method"])
        flash("Payment recorded", "success")
    except ValueError as e:
        db.session.rollback()
        flash(str(e), "danger")
    return redirect(url_for("billing.invoice", pid=pid))


@bp.route("/<int:pid>/feedback", methods=["POST"])
@role_required("cashier")
def feedback(pid):
    p = db.get_or_404(Payment, pid)
    rating = max(1, min(5, int(request.form["rating"])))
    db.session.add(Feedback(order_id=p.order_id, rating=rating, comment=request.form.get("comment", "")[:255]))
    db.session.commit()
    flash("Feedback saved", "success")
    return redirect(url_for("billing.invoice", pid=pid))
