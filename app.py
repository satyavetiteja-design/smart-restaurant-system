import os
from flask import Flask, render_template
from config import Config
from extensions import db, login_manager, socketio
from models import User, Notification
from flask_login import current_user

NAV = {
    "admin": [("main.dashboard", "Dashboard", "speedometer2"), ("orders.list_orders", "Orders", "receipt"),
              ("kitchen.board", "Kitchen", "fire"), ("menu.index", "Menu", "journal-richtext"),
              ("inventory.index", "Inventory", "box-seam"), ("staff.index", "Staff", "people"),
              ("staff.attendance", "Attendance", "clock-history"), ("staff.shifts", "Shifts", "calendar-week"),
              ("tables.index", "Tables", "grid-3x3-gap"), ("billing.index", "Billing", "cash-coin"),
              ("main.notifications", "Notifications", "bell")],
    "waiter": [("orders.list_orders", "Orders", "receipt"), ("orders.new_order", "New Order", "plus-circle"),
               ("tables.index", "Tables", "grid-3x3-gap"), ("staff.attendance", "Attendance", "clock-history"),
               ("main.notifications", "Notifications", "bell")],
    "chef": [("kitchen.board", "Kitchen Display", "fire"), ("staff.attendance", "Attendance", "clock-history"),
             ("main.notifications", "Notifications", "bell")],
    "inventory": [("inventory.index", "Ingredients", "box-seam"), ("inventory.suppliers", "Suppliers", "truck"),
                  ("inventory.purchases", "Purchases", "cart"), ("inventory.movements", "Stock Log", "list-check"),
                  ("staff.attendance", "Attendance", "clock-history"), ("main.notifications", "Notifications", "bell")],
    "cashier": [("billing.index", "Billing", "cash-coin"), ("orders.list_orders", "Orders", "receipt"),
                ("tables.index", "Tables", "grid-3x3-gap"), ("staff.attendance", "Attendance", "clock-history"),
                ("main.notifications", "Notifications", "bell")],
}


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    socketio.init_app(app)

    @login_manager.user_loader
    def load_user(uid):
        return db.session.get(User, int(uid))

    from routes import auth, main, orders, kitchen, menu, inventory, staff, tables, billing
    for m in (auth, main, orders, kitchen, menu, inventory, staff, tables, billing):
        app.register_blueprint(m.bp)

    @app.context_processor
    def inject():
        if current_user.is_authenticated:
            unread = Notification.query.filter_by(is_read=False).count()
            return {"nav": NAV[current_user.role_name], "unread": unread}
        return {}

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, msg="You do not have permission for this page."), 403

    @app.errorhandler(404)
    def missing(e):
        return render_template("error.html", code=404, msg="Page not found."), 404

    @app.template_filter("money")
    def money(v):
        return f"Rs. {v:,.2f}"

    return app


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        db.create_all()
    socketio.run(app, host="0.0.0.0", port=5000, debug=False, allow_unsafe_werkzeug=True)
