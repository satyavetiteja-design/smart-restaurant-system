import os, uuid
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from werkzeug.utils import secure_filename
from extensions import db
from models import FoodItem, MenuCategory, Recipe, Ingredient
from utils import role_required, paginate

bp = Blueprint("menu", __name__, url_prefix="/menu")
ALLOWED = {"png", "jpg", "jpeg", "webp", "gif"}


def _save_image(file):
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED:
        raise ValueError("Image must be png/jpg/webp/gif")
    name = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], secure_filename(name)))
    return name


@bp.route("/")
@role_required()
def index():
    q = FoodItem.query
    term, cat = request.args.get("q", "").strip(), request.args.get("cat", type=int)
    if term:
        q = q.filter(FoodItem.name.ilike(f"%{term}%"))
    if cat:
        q = q.filter_by(category_id=cat)
    sort = request.args.get("sort", "name")
    q = q.order_by({"price": FoodItem.price, "prep": FoodItem.prep_time}.get(sort, FoodItem.name))
    return render_template("menu.html", page=paginate(q, 8), cats=MenuCategory.query.all(), term=term, cat=cat, sort=sort)


@bp.route("/category", methods=["POST"])
@role_required()
def add_category():
    name = request.form["name"].strip()
    if name and not MenuCategory.query.filter_by(name=name).first():
        db.session.add(MenuCategory(name=name))
        db.session.commit()
        flash("Category added", "success")
    else:
        flash("Invalid or duplicate category", "danger")
    return redirect(url_for("menu.index"))


@bp.route("/new", methods=["GET", "POST"])
@bp.route("/<int:fid>/edit", methods=["GET", "POST"])
@role_required()
def edit(fid=None):
    food = db.get_or_404(FoodItem, fid) if fid else FoodItem()
    if request.method == "POST":
        f = request.form
        try:
            food.name, food.description = f["name"].strip(), f.get("description")
            food.category_id, food.price = int(f["category_id"]), float(f["price"])
            food.prep_time = int(f.get("prep_time") or 15)
            food.is_available = "is_available" in f
            img = _save_image(request.files.get("image"))
            if img:
                food.image = img
            db.session.add(food)
            db.session.commit()
            flash("Saved. Now define its recipe." if not fid else "Saved", "success")
            return redirect(url_for("menu.recipe", fid=food.id))
        except (ValueError, KeyError) as e:
            db.session.rollback()
            flash(f"Invalid input: {e}", "danger")
    return render_template("menu_form.html", food=food, cats=MenuCategory.query.all())


@bp.route("/<int:fid>/delete", methods=["POST"])
@role_required()
def delete(fid):
    from models import OrderItem
    food = db.get_or_404(FoodItem, fid)
    if OrderItem.query.filter_by(food_id=fid).first():
        food.is_available = False
        flash("Dish has order history, so it was marked unavailable instead of deleted", "warning")
    else:
        db.session.delete(food)
        flash("Dish deleted", "success")
    db.session.commit()
    return redirect(url_for("menu.index"))


@bp.route("/<int:fid>/toggle", methods=["POST"])
@role_required()
def toggle(fid):
    food = db.get_or_404(FoodItem, fid)
    food.is_available = not food.is_available
    db.session.commit()
    return redirect(request.referrer or url_for("menu.index"))


@bp.route("/<int:fid>/recipe", methods=["GET", "POST"])
@role_required()
def recipe(fid):
    food = db.get_or_404(FoodItem, fid)
    if request.method == "POST":
        iid, qty = int(request.form["ingredient_id"]), float(request.form["quantity"])
        r = Recipe.query.filter_by(food_id=fid, ingredient_id=iid).first() or Recipe(food_id=fid, ingredient_id=iid)
        r.quantity = qty
        db.session.add(r)
        db.session.commit()
        return redirect(url_for("menu.recipe", fid=fid))
    return render_template("recipe.html", food=food, ingredients=Ingredient.query.order_by(Ingredient.name).all())


@bp.route("/recipe/<int:rid>/delete", methods=["POST"])
@role_required()
def recipe_delete(rid):
    r = db.get_or_404(Recipe, rid)
    fid = r.food_id
    db.session.delete(r)
    db.session.commit()
    return redirect(url_for("menu.recipe", fid=fid))
