"""Business logic: order lifecycle, kitchen routing, stock deduction, billing, analytics."""
from collections import defaultdict
from datetime import datetime, timedelta, date
from flask import current_app
from sqlalchemy import func
from extensions import db, socketio
from models import *


# ---------- notifications ----------
def notify(message, category="info", role=None):
    db.session.add(Notification(message=message, category=category, target_role=role))
    db.session.commit()
    socketio.emit("notification", {"message": message, "category": category, "role": role})


def refresh():
    socketio.emit("refresh", {})


# ---------- stock helpers ----------
def shortfall(order):
    """Ingredients missing to prepare the whole order (aggregated across items)."""
    need = defaultdict(float)
    for it in order.items:
        for r in it.food.recipes:
            need[r.ingredient] += r.quantity * it.quantity
    return [ing.name for ing, q in need.items() if ing.stock_qty < q]


def adjust_stock(ingredient, change, reason, note=""):
    before = ingredient.stock_qty
    ingredient.stock_qty = round(before + change, 3)
    db.session.add(Inventory(ingredient=ingredient, change=change, reason=reason, note=note))
    return before > ingredient.min_stock >= ingredient.stock_qty   # True when it just went low


# ---------- orders ----------
def create_order(user, order_type, table_id, customer_name, phone, items):
    if not items:
        raise ValueError("Add at least one item")
    order = Order(order_type=order_type, table_id=table_id or None, customer_name=customer_name,
                  customer_phone=phone, waiter_id=user.employee.id if user.employee else None)
    for it in items:
        food = db.session.get(FoodItem, int(it["food_id"]))
        qty = max(1, int(it.get("qty", 1)))
        if not food or not food.can_prepare:
            raise ValueError(f"{food.name if food else 'Item'} is unavailable")
        order.items.append(OrderItem(food=food, quantity=qty, price=food.price,
                                     instructions=(it.get("instructions") or "")[:255]))
    if order_type == "dine-in" and order.table_id:
        t = db.session.get(DiningTable, order.table_id)
        t.status = "occupied"
        if not t.waiter_id and order.waiter_id:
            t.waiter_id = order.waiter_id
    db.session.add(order)
    db.session.commit()
    notify(f"New order #{order.id} received ({order.order_type})", "order", "waiter")
    refresh()
    return order


def pick_chef(food):
    chefs = Employee.query.join(Role, Employee.role_id == Role.id).filter(
        Role.name == "chef", Employee.is_available.is_(True)).all()
    if not chefs:
        return None
    matching = [c for c in chefs if c.specialty == food.category.name] or chefs

    def load(c):
        return KitchenTask.query.filter(KitchenTask.chef_id == c.id,
                                        KitchenTask.status.in_(["pending", "preparing"])).count()
    return min(matching, key=load)


def confirm_order(order):
    if order.status != "Order Received":
        raise ValueError("Only new orders can be confirmed")
    short = shortfall(order)
    if short:
        raise ValueError("Insufficient stock: " + ", ".join(short))
    order.status, order.confirmed_at = "Confirmed", datetime.now()
    for item in order.items:
        db.session.add(KitchenTask(order_item=item, chef=pick_chef(item.food)))
        db.session.flush()
    db.session.commit()
    notify(f"Kitchen: new order #{order.id} with {len(order.items)} item(s)", "kitchen", "chef")
    refresh()


def start_task(task):
    if task.status != "pending":
        raise ValueError("Task already started")
    item, order = task.order_item, task.order_item.order
    for r in item.food.recipes:
        if r.ingredient.stock_qty < r.quantity * item.quantity:
            raise ValueError(f"Not enough {r.ingredient.name}")
    low = []
    for r in item.food.recipes:   # auto-deduct per recipe: 2 biryanis -> 2x recipe quantities
        if adjust_stock(r.ingredient, -r.quantity * item.quantity, "consumption", f"Order #{order.id}"):
            low.append(r.ingredient)
    task.status, task.started_at = "preparing", datetime.now()
    if order.status == "Confirmed":
        order.status = "Preparing"
    db.session.commit()
    for ing in low:
        notify(f"Low stock: {ing.name} ({ing.stock_qty:g} {ing.unit} left)", "inventory", "inventory")
    refresh()


def finish_task(task):
    if task.status != "preparing":
        raise ValueError("Start the task first")
    order = task.order_item.order
    task.status, task.finished_at = "ready", datetime.now()
    db.session.flush()
    live = [i.task for i in order.items if i.task and i.task.status != "cancelled"]
    if all(t.status == "ready" for t in live):
        order.status, order.ready_at = "Ready to Serve", datetime.now()
        db.session.commit()
        where = f"table {order.table.number}" if order.table else order.order_type
        notify(f"Order #{order.id} is ready to serve ({where})", "ready", "waiter")
    else:
        db.session.commit()
    refresh()


def set_order_status(order, status):
    cur = order.status
    if status == "Confirmed":
        return confirm_order(order)
    if status == "Cancelled":
        if cur in ("Served", "Completed", "Cancelled"):
            raise ValueError("Order can no longer be cancelled")
        if any(i.task and i.task.status in ("preparing", "ready") for i in order.items):
            raise ValueError("Kitchen already started this order")
        for i in order.items:
            if i.task:
                i.task.status = "cancelled"
        order.status = "Cancelled"
        _free_table(order)
    elif status == "Served":
        if cur != "Ready to Serve":
            raise ValueError("Order is not ready yet")
        order.status = "Served"
    elif status == "Completed":
        if cur not in ("Served", "Ready to Serve"):
            raise ValueError("Order must be served first")
        order.status, order.completed_at = "Completed", datetime.now()
        _free_table(order)
    else:
        raise ValueError("Invalid status")
    db.session.commit()
    refresh()


def _free_table(order):
    if order.table and order.table.status == "occupied":
        order.table.status = "cleaning"


def check_delays():
    limit = datetime.now() - timedelta(minutes=current_app.config["DELAY_MINUTES"])
    late = Order.query.filter(Order.status.in_(["Confirmed", "Preparing"]), Order.confirmed_at < limit,
                              Order.delay_notified.is_(False)).all()
    for o in late:
        o.delay_notified = True
        db.session.commit()
        notify(f"Order #{o.id} is delayed (> {current_app.config['DELAY_MINUTES']} min)", "delay", None)


def is_delayed(order):
    if order.status not in ("Confirmed", "Preparing") or not order.confirmed_at:
        return False
    return (datetime.now() - order.confirmed_at).total_seconds() / 60 > current_app.config["DELAY_MINUTES"]


# ---------- billing ----------
def generate_bill(order, discount=0.0):
    if order.status == "Cancelled":
        raise ValueError("Cancelled order cannot be billed")
    if order.payment:
        return order.payment
    cfg = current_app.config
    sub = order.subtotal
    discount = max(0.0, min(float(discount or 0), sub))
    taxable = sub - discount
    tax = round(taxable * cfg["TAX_RATE"], 2)
    svc = round(taxable * cfg["SERVICE_CHARGE_RATE"], 2) if order.order_type == "dine-in" else 0.0
    p = Payment(order_id=order.id, subtotal=sub, tax=tax, service_charge=svc, discount=discount,
                total=round(taxable + tax + svc, 2))
    db.session.add(p)
    db.session.commit()
    return p


def pay(payment, method):
    if payment.status == "paid":
        raise ValueError("Already paid")
    if method not in ("cash", "upi", "card", "online"):
        raise ValueError("Invalid payment method")
    payment.method, payment.status, payment.paid_at = method, "paid", datetime.now()
    order = payment.order
    if order.status in ("Served", "Ready to Serve"):
        order.status, order.completed_at = "Completed", datetime.now()
        _free_table(order)
    db.session.commit()
    notify(f"Payment of Rs.{payment.total:.2f} received for order #{order.id}", "payment", "admin")
    refresh()


# ---------- analytics ----------
def _daily(dates, values):
    return {d: values.get(d, 0) for d in dates}


def dashboard_stats():
    today = date.today()
    start_today = datetime.combine(today, datetime.min.time())
    paid = Payment.query.filter_by(status="paid").all()
    pending_states = ["Order Received", "Confirmed", "Preparing", "Ready to Serve"]

    stats = {
        "total_orders": Order.query.count(),
        "today_revenue": round(sum(p.total for p in paid if p.paid_at and p.paid_at >= start_today), 2),
        "pending_orders": Order.query.filter(Order.status.in_(pending_states)).count(),
        "completed_orders": Order.query.filter_by(status="Completed").count(),
        "ingredients_total": Ingredient.query.count(),
        "ingredients_available": Ingredient.query.filter(Ingredient.stock_qty > 0).count(),
        "low_stock": [{"name": i.name, "qty": i.stock_qty, "unit": i.unit}
                      for i in Ingredient.query.all() if i.is_low],
        "staff_present": Attendance.query.filter(Attendance.check_in >= start_today,
                                                 Attendance.check_out.is_(None)).count(),
        "staff_total": Employee.query.count(),
    }
    done = KitchenTask.query.filter(KitchenTask.finished_at.isnot(None)).all()
    mins = [(t.finished_at - t.started_at).total_seconds() / 60 for t in done if t.started_at]
    stats["avg_prep_time"] = round(sum(mins) / len(mins), 1) if mins else 0
    avg = db.session.query(func.avg(Feedback.rating)).scalar()
    stats["avg_rating"] = round(float(avg), 1) if avg else 0
    stats["feedback_count"] = Feedback.query.count()

    # revenue by day / week / month
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    by_day, by_week, by_month = defaultdict(float), defaultdict(float), defaultdict(float)
    for p in paid:
        d = p.paid_at.date()
        by_day[d] += p.total
        by_week[(d - timedelta(days=d.weekday()))] += p.total
        by_month[d.replace(day=1)] += p.total
    weeks = [(today - timedelta(days=today.weekday())) - timedelta(weeks=i) for i in range(7, -1, -1)]
    months = []
    m = today.replace(day=1)
    for _ in range(6):
        months.insert(0, m)
        m = (m - timedelta(days=1)).replace(day=1)
    stats["revenue"] = {
        "daily": {"labels": [d.strftime("%d %b") for d in days], "data": [round(by_day[d], 2) for d in days]},
        "weekly": {"labels": [w.strftime("%d %b") for w in weeks], "data": [round(by_week[w], 2) for w in weeks]},
        "monthly": {"labels": [m.strftime("%b %Y") for m in months], "data": [round(by_month[m], 2) for m in months]},
    }

    # food sales
    sales = defaultdict(int)
    for it in OrderItem.query.join(Order).filter(Order.status != "Cancelled").all():
        sales[it.food.name] += it.quantity
    ranked = sorted(sales.items(), key=lambda x: -x[1])
    stats["best_sellers"] = ranked[:5]
    stats["food_sales"] = {"labels": [r[0] for r in ranked[:8]], "data": [r[1] for r in ranked[:8]]}
    sold_names = set(sales)
    unsold = [(f.name, 0) for f in FoodItem.query.all() if f.name not in sold_names]
    stats["low_sellers"] = (sorted(ranked, key=lambda x: x[1])[:5] if len(ranked) > 5 else ranked[::-1][:5]) if not unsold else unsold[:5]

    # order trends + peak hours
    orders = Order.query.filter(Order.status != "Cancelled").all()
    trend = defaultdict(int)
    hours = defaultdict(int)
    for o in orders:
        trend[o.created_at.date()] += 1
        hours[o.created_at.hour] += 1
    stats["order_trend"] = {"labels": [d.strftime("%d %b") for d in days], "data": [trend[d] for d in days]}
    hrs = list(range(8, 24))
    stats["peak_hours"] = {"labels": [f"{h}:00" for h in hrs], "data": [hours[h] for h in hrs]}
    peak = sorted(hours.items(), key=lambda x: -x[1])[:3]
    stats["peak_list"] = [f"{h}:00-{h+1}:00 ({c} orders)" for h, c in peak]

    # inventory consumption + prediction of run-out
    since = datetime.now() - timedelta(days=14)
    cons = defaultdict(float)
    for mv in Inventory.query.filter(Inventory.reason == "consumption", Inventory.created_at >= since).all():
        cons[mv.ingredient.name] += -mv.change
    top = sorted(cons.items(), key=lambda x: -x[1])[:8]
    stats["consumption"] = {"labels": [t[0] for t in top], "data": [round(t[1], 2) for t in top]}
    preds = []
    for ing in Ingredient.query.all():
        daily = cons.get(ing.name, 0) / 14
        if daily > 0:
            left = ing.stock_qty / daily
            preds.append({"name": ing.name, "days_left": round(left, 1), "daily": round(daily, 2), "unit": ing.unit})
    stats["predictions"] = sorted(preds, key=lambda x: x["days_left"])[:6]

    # staff performance (chef tasks completed, waiter orders handled)
    perf = defaultdict(int)
    for t in done:
        if t.chef:
            perf[t.chef.full_name] += 1
    for w in Employee.query.join(Role, Employee.role_id == Role.id).filter(Role.name == "waiter").all():
        perf[w.full_name] += Order.query.filter_by(waiter_id=w.id).count()
    stats["staff_perf"] = {"labels": list(perf.keys()), "data": list(perf.values())}
    return stats
