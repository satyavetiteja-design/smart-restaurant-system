"""Create tables + demo data.  Usage: python seed.py"""
from datetime import date, timedelta
from app import create_app
from extensions import db
from models import *


def seed():
    db.create_all()
    if Role.query.first():
        print("Already seeded"); return
    roles = {n: Role(name=n, description=n.title()) for n in ROLES}
    db.session.add_all(roles.values()); db.session.flush()

    def user(username, role, name, pw=None, **kw):
        u = User(username=username, email=f"{username}@restaurant.local", role=roles[role]); u.set_password(pw or f"{username}123")
        db.session.add(u); db.session.flush()
        db.session.add(Employee(user_id=u.id, full_name=name, role_id=roles[role].id, **kw))
    user("admin", "admin", "Restaurant Manager", hourly_rate=400)
    user("waiter1", "waiter", "Ravi Kumar", hourly_rate=120)
    user("waiter2", "waiter", "Anita Rao", hourly_rate=120)
    user("chef1", "chef", "Chef Arun", hourly_rate=250, specialty="Lunch")
    user("chef2", "chef", "Chef Meena", hourly_rate=250, specialty="Desserts")
    user("inventory1", "inventory", "Suresh Stock", hourly_rate=150)
    user("cashier1", "cashier", "Priya Cash", hourly_rate=130)

    cats = {n: MenuCategory(name=n) for n in ["Breakfast", "Lunch", "Dinner", "Beverages", "Desserts"]}
    db.session.add_all(cats.values())
    sup = Supplier(name="Fresh Farms", phone="9876500000", email="sales@freshfarms.in", address="Tirupati")
    db.session.add(sup); db.session.flush()
    ing = {}
    for name, unit, qty, mn in [("Chicken", "kg", 20, 5), ("Basmati Rice", "kg", 30, 8), ("Onion", "kg", 15, 5), ("Spices Mix", "kg", 4, 1),
                                ("Milk", "l", 20, 5), ("Sugar", "kg", 10, 3), ("Flour", "kg", 15, 4), ("Tea Leaves", "kg", 3, 1), ("Paneer", "kg", 8, 3)]:
        ing[name] = Ingredient(name=name, unit=unit, stock_qty=qty, min_stock=mn, supplier=sup, expiry_date=date.today() + timedelta(days=30))
    db.session.add_all(ing.values()); db.session.flush()
    for i in ing.values():
        db.session.add(Inventory(ingredient=i, change=i.stock_qty, reason="purchase", note="Opening stock"))
    menu = [("Chicken Biryani", "Lunch", 280, 25, {"Chicken": .25, "Basmati Rice": .2, "Onion": .05, "Spices Mix": .02}),
            ("Paneer Butter Masala", "Dinner", 240, 20, {"Paneer": .2, "Onion": .08, "Spices Mix": .02}),
            ("Masala Dosa", "Breakfast", 90, 12, {"Flour": .15, "Onion": .05}),
            ("Masala Tea", "Beverages", 30, 5, {"Milk": .15, "Tea Leaves": .01, "Sugar": .02}),
            ("Gulab Jamun", "Desserts", 80, 8, {"Milk": .1, "Sugar": .06, "Flour": .03})]
    for n, c, p, t, rec in menu:
        f = FoodItem(name=n, category=cats[c], price=p, prep_time=t)
        f.recipes = [Recipe(ingredient=ing[k], quantity=q) for k, q in rec.items()]
        db.session.add(f)
    for n in range(1, 9):
        db.session.add(DiningTable(number=n, capacity=2 if n <= 3 else 4))
    db.session.commit()
    print("Seeded. Logins: admin/admin123, waiter1/waiter1123, chef1/chef1123, inventory1/inventory1123, cashier1/cashier1123")


if __name__ == "__main__":
    with create_app().app_context():
        seed()
