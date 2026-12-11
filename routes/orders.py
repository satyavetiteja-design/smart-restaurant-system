from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import current_user
from extensions import db
from models import Order, FoodItem, DiningTable, MenuCategory, ORDER_STATUSES
from utils import role_required, paginate
import services

bp = Blueprint("orders", __name__, url_prefix="/orders")


@bp.route("/")
@role_required("waiter", "cashier")
def list_orders():
    q = Order.query
    status, term = request.args.get("status", ""), request.args.get("q", "").strip()
    if status:
        q = q.filter_by(status=status)
    if term:
        q = q.filter((Order.customer_name.ilike(f"%{term}%")) | (Order.id == (int(term) if term.isdigit() else -1)))
    sort = request.args.get("sort", "new")
    q = q.order_by(Order.created_at.asc() if sort == "old" else Order.created_at.desc())
    return render_template("orders.html", page=paginate(q), statuses=ORDER_STATUSES, status=status, term=term, sort=sort,
                           delayed=services.is_delayed)


@bp.route("/new", methods=["GET", "POST"])
@role_required("waiter")
def new_order():
    if request.method == "POST":
        d = request.get_json(force=True)
        try:
            o = services.create_order(current_user, d.get("order_type", "dine-in"), d.get("table_id") or None,
                                      d.get("customer_name"), d.get("phone"), d.get("items", []))
            return jsonify(ok=True, id=o.id, url=url_for("orders.detail", oid=o.id))
        except (ValueError, KeyError, TypeError) as e:
            db.session.rollback()
            return jsonify(ok=False, error=str(e)), 400
    foods = [{"id": f.id, "name": f.name, "price": f.price, "category": f.category.name, "ok": f.can_prepare}
             for f in FoodItem.query.order_by(FoodItem.name).all()]
    return render_template("order_new.html", foods=foods, categories=MenuCategory.query.all(),
                           tables=DiningTable.query.order_by(DiningTable.number).all())


@bp.route("/<int:oid>")
@role_required("waiter", "cashier")
def detail(oid):
    return render_template("order_detail.html", o=db.get_or_404(Order, oid), delayed=services.is_delayed)


@bp.route("/<int:oid>/status", methods=["POST"])
@role_required("waiter", "cashier")
def update_status(oid):
    o = db.get_or_404(Order, oid)
    try:
        services.set_order_status(o, request.form["status"])
        flash(f"Order #{o.id} updated", "success")
    except ValueError as e:
        db.session.rollback()
        flash(str(e), "danger")
    return redirect(request.referrer or url_for("orders.detail", oid=oid))
