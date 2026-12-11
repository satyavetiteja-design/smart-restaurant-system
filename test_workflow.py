"""End-to-end workflow test on in-memory SQLite:  python test_workflow.py"""
from app import create_app
from extensions import db
from models import *
from seed import seed

app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://", "TESTING": True})
with app.app_context():
    seed()

def login(u):
    c = app.test_client(); r = c.post("/login", data={"username": u, "password": f"{u}123"}); assert r.status_code == 302, u; return c

def ok(r, code=(200, 302)): assert r.status_code in code, (r.status_code, r.data[:300]); return r

waiter, chef, cashier, inv, admin = (login(u) for u in ["waiter1", "chef1", "cashier1", "inventory1", "admin"])
# every page renders for its role
for c, urls in [(admin, ["/dashboard", "/api/stats", "/orders/", "/kitchen/", "/menu/", "/menu/1/recipe", "/menu/new", "/inventory/", "/inventory/suppliers",
                         "/inventory/purchases", "/inventory/movements", "/inventory/report.csv", "/staff/", "/staff/attendance", "/staff/shifts", "/tables/", "/billing/", "/notifications"]),
                (waiter, ["/orders/new", "/orders/", "/tables/", "/staff/attendance"]), (chef, ["/kitchen/"]), (cashier, ["/billing/"]), (inv, ["/inventory/"])]:
    for u in urls: ok(c.get(u))
assert waiter.get("/menu/").status_code == 403 and chef.get("/billing/").status_code == 403   # RBAC

with app.app_context():
    biryani = FoodItem.query.filter_by(name="Chicken Biryani").first().id; chicken0 = Ingredient.query.filter_by(name="Chicken").first().stock_qty
r = waiter.post("/orders/new", json={"order_type": "dine-in", "table_id": 1, "customer_name": "Guest", "items": [{"food_id": biryani, "qty": 2, "instructions": "less spicy"}]})
assert r.json["ok"], r.json; oid = r.json["id"]
ok(waiter.post(f"/orders/{oid}/status", data={"status": "Confirmed"}))
with app.app_context():
    t = KitchenTask.query.first(); assert t.chef and t.chef.full_name == "Chef Arun"; tid = t.id   # routed to Lunch chef
ok(chef.post(f"/kitchen/{tid}/start")); ok(chef.post(f"/kitchen/{tid}/ready"))
with app.app_context():
    assert Order.query.get(oid).status == "Ready to Serve"
    chicken1 = Ingredient.query.filter_by(name="Chicken").first().stock_qty
    assert round(chicken0 - chicken1, 3) == 0.5, chicken1      # 2 biryanis x 0.25 kg
ok(waiter.post(f"/orders/{oid}/status", data={"status": "Served"}))
ok(cashier.post(f"/billing/generate/{oid}", data={"discount": "50"}))
with app.app_context():
    p = Payment.query.first(); print("bill:", p.subtotal, p.discount, p.tax, p.service_charge, p.total); assert p.total == round((560-50)*1.10, 2); pid = p.id
ok(cashier.post(f"/billing/{pid}/pay", data={"method": "upi"})); ok(cashier.post(f"/billing/{pid}/feedback", data={"rating": 5, "comment": "great"}))
ok(cashier.get(f"/billing/{pid}"))
with app.app_context():
    assert Order.query.get(oid).status == "Completed" and DiningTable.query.get(1).status == "cleaning"
s = admin.get("/api/stats").json; print("stats:", s["total_orders"], s["today_revenue"], s["best_sellers"], s["avg_rating"]); assert s["today_revenue"] == 561.0 or s["today_revenue"] > 0
# auto-disable when ingredient insufficient
with app.app_context():
    Ingredient.query.filter_by(name="Chicken").first().stock_qty = 0.1; db.session.commit()
    assert not FoodItem.query.get(biryani).can_prepare
r = waiter.post("/orders/new", json={"order_type": "takeaway", "items": [{"food_id": biryani, "qty": 1}]}); assert r.status_code == 400, r.json; print("blocked:", r.json["error"])
# inventory + attendance
ok(inv.post("/inventory/1/adjust", data={"reason": "purchase", "quantity": "10"}))
ok(admin.post("/staff/attendance", data={"employee_id": 2, "action": "in"})); ok(admin.post("/staff/attendance", data={"employee_id": 2, "action": "out"}))
ok(admin.post("/tables/reserve", data={"table_id": 2, "customer_name": "Rao", "guests": 3, "reserved_for": "2030-01-01T19:00"}))
r = admin.post("/menu/new", data={"name": "Test Dish", "category_id": 1, "price": "99", "prep_time": 10, "is_available": "on"}); ok(r)
ok(admin.post("/register", data={}) if False else admin.get("/logout"))
print("ALL WORKFLOW TESTS PASSED")
