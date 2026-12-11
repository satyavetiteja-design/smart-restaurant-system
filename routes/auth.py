from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models import User, Role, Employee

bp = Blueprint("auth", __name__)
HOME = {"admin": "main.dashboard", "waiter": "orders.list_orders", "chef": "kitchen.board",
        "inventory": "inventory.index", "cashier": "billing.index"}


@bp.route("/")
@login_required
def home():
    return redirect(url_for(HOME[current_user.role_name]))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = User.query.filter_by(username=request.form["username"].strip()).first()
        if u and u.active and u.check_password(request.form["password"]):
            login_user(u)
            return redirect(request.args.get("next") or url_for("auth.home"))
        flash("Invalid credentials", "danger")
    return render_template("login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    first = User.query.count() == 0   # first account becomes admin
    if request.method == "POST":
        f = request.form
        role_name = "admin" if first else f.get("role")
        if role_name not in ("waiter", "chef", "inventory", "cashier", "admin"):
            flash("Choose a valid role", "danger")
        elif User.query.filter((User.username == f["username"]) | (User.email == f["email"])).first():
            flash("Username or email already exists", "danger")
        elif len(f["password"]) < 6:
            flash("Password must be at least 6 characters", "danger")
        else:
            role = Role.query.filter_by(name=role_name).first()
            u = User(username=f["username"].strip(), email=f["email"].strip(), role=role)
            u.set_password(f["password"])
            db.session.add(u)
            db.session.flush()
            db.session.add(Employee(user_id=u.id, full_name=f.get("full_name") or u.username,
                                    phone=f.get("phone"), role_id=role.id))
            db.session.commit()
            flash("Account created. Please sign in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("register.html", first=first)


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
