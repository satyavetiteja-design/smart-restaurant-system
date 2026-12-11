import io
from datetime import date, datetime, timedelta
import pandas as pd
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from extensions import db
from models import Ingredient, Supplier, PurchaseOrder, Inventory
from utils import role_required, paginate
import services

bp = Blueprint("inventory", __name__, url_prefix="/inventory")


def _date(s):
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None


@bp.route("/")
@role_required("inventory")
def index():
    q = Ingredient.query
    term = request.args.get("q", "").strip()
    if term:
        q = q.filter(Ingredient.name.ilike(f"%{term}%"))
    if request.args.get("low"):
        q = q.filter(Ingredient.stock_qty <= Ingredient.min_stock)
    sort = request.args.get("sort", "name")
    q = q.order_by({"stock": Ingredient.stock_qty, "expiry": Ingredient.expiry_date}.get(sort, Ingredient.name))
    return render_template("inventory.html", page=paginate(q), suppliers=Supplier.query.all(), term=term, sort=sort,
                           today=date.today(), soon=date.today() + timedelta(days=3))


@bp.route("/ingredient", methods=["POST"])
@role_required("inventory")
def save_ingredient():
    f = request.form
    try:
        ing = db.session.get(Ingredient, int(f["id"])) if f.get("id") else Ingredient()
        ing.name, ing.unit = f["name"].strip(), f.get("unit", "kg")
        ing.min_stock, ing.expiry_date = float(f.get("min_stock") or 0), _date(f.get("expiry_date"))
        ing.supplier_id = int(f["supplier_id"]) if f.get("supplier_id") else None
        if not ing.id:
            ing.stock_qty = 0
        db.session.add(ing)
        db.session.flush()
        opening = float(f.get("stock_qty") or 0)
        if opening and not f.get("id"):
            services.adjust_stock(ing, opening, "purchase", "Opening stock")
        db.session.commit()
        flash("Ingredient saved", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Could not save: {e}", "danger")
    return redirect(url_for("inventory.index"))


@bp.route("/<int:iid>/adjust", methods=["POST"])
@role_required("inventory")
def adjust(iid):
    ing = db.get_or_404(Ingredient, iid)
    reason, qty = request.form["reason"], float(request.form["quantity"])
    if reason in ("wastage",):
        qty = -abs(qty)
    if ing.stock_qty + qty < 0:
        flash("Stock cannot go below zero", "danger")
    else:
        went_low = services.adjust_stock(ing, qty, reason, request.form.get("note", ""))
        db.session.commit()
        if went_low:
            services.notify(f"Low stock: {ing.name} ({ing.stock_qty:g} {ing.unit} left)", "inventory", "inventory")
        flash("Stock updated", "success")
    return redirect(url_for("inventory.index"))


@bp.route("/<int:iid>/delete", methods=["POST"])
@role_required("inventory")
def delete(iid):
    ing = db.get_or_404(Ingredient, iid)
    from models import Recipe
    if Recipe.query.filter_by(ingredient_id=iid).first():
        flash("Ingredient is used in a recipe", "danger")
    else:
        Inventory.query.filter_by(ingredient_id=iid).delete()
        PurchaseOrder.query.filter_by(ingredient_id=iid).delete()
        db.session.delete(ing)
        db.session.commit()
        flash("Ingredient deleted", "success")
    return redirect(url_for("inventory.index"))


@bp.route("/suppliers", methods=["GET", "POST"])
@role_required("inventory")
def suppliers():
    if request.method == "POST":
        f = request.form
        db.session.add(Supplier(name=f["name"], phone=f.get("phone"), email=f.get("email"), address=f.get("address")))
        db.session.commit()
        flash("Supplier added", "success")
        return redirect(url_for("inventory.suppliers"))
    return render_template("suppliers.html", suppliers=Supplier.query.order_by(Supplier.name).all())


@bp.route("/purchases", methods=["GET", "POST"])
@role_required("inventory")
def purchases():
    if request.method == "POST":
        f = request.form
        db.session.add(PurchaseOrder(supplier_id=int(f["supplier_id"]), ingredient_id=int(f["ingredient_id"]),
                                     quantity=float(f["quantity"]), cost=float(f.get("cost") or 0)))
        db.session.commit()
        flash("Purchase order recorded", "success")
        return redirect(url_for("inventory.purchases"))
    q = PurchaseOrder.query.order_by(PurchaseOrder.ordered_at.desc())
    return render_template("purchases.html", page=paginate(q), suppliers=Supplier.query.all(),
                           ingredients=Ingredient.query.order_by(Ingredient.name).all())


@bp.route("/purchases/<int:pid>/deliver", methods=["POST"])
@role_required("inventory")
def deliver(pid):
    po = db.get_or_404(PurchaseOrder, pid)
    if po.status != "delivered":
        services.adjust_stock(po.ingredient, po.quantity, "purchase", f"PO #{po.id}")
        po.status, po.delivered_at = "delivered", datetime.now()
        db.session.commit()
        flash("Delivery received and stock updated", "success")
    return redirect(url_for("inventory.purchases"))


@bp.route("/movements")
@role_required("inventory")
def movements():
    q = Inventory.query.order_by(Inventory.created_at.desc())
    if request.args.get("reason"):
        q = q.filter_by(reason=request.args["reason"])
    return render_template("movements.html", page=paginate(q, 20), reason=request.args.get("reason", ""))


@bp.route("/report.csv")
@role_required("inventory")
def report():
    rows = [{"Ingredient": i.name, "Unit": i.unit, "Stock": i.stock_qty, "Min stock": i.min_stock,
             "Low": "YES" if i.is_low else "", "Expiry": i.expiry_date or "",
             "Supplier": i.supplier.name if i.supplier else ""} for i in Ingredient.query.all()]
    waste = pd.DataFrame([{"Ingredient": m.ingredient.name, "Wasted": -m.change} for m in
                          Inventory.query.filter_by(reason="wastage").all()])
    df = pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    if not waste.empty:
        buf.write("\nWastage summary\n")
        waste.groupby("Ingredient").sum().reset_index().to_csv(buf, index=False)
    return send_file(io.BytesIO(buf.getvalue().encode()), mimetype="text/csv", as_attachment=True,
                     download_name=f"inventory_report_{date.today()}.csv")
