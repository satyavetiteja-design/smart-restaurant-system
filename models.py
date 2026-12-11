"""All 20 normalized tables."""
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db

ROLES = ["admin", "waiter", "chef", "inventory", "cashier"]
ORDER_STATUSES = ["Order Received", "Confirmed", "Preparing", "Ready to Serve", "Served", "Completed", "Cancelled"]


class Role(db.Model):                                   # 3
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)
    description = db.Column(db.String(120))


class User(UserMixin, db.Model):                        # 1
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    role = db.relationship("Role")
    employee = db.relationship("Employee", back_populates="user", uselist=False)

    def set_password(self, pw): self.password_hash = generate_password_hash(pw)
    def check_password(self, pw): return check_password_hash(self.password_hash, pw)
    @property
    def role_name(self): return self.role.name
    @property
    def is_active(self): return bool(self.active)


class Employee(db.Model):                               # 2
    __tablename__ = "employees"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)
    hourly_rate = db.Column(db.Float, default=100)
    hire_date = db.Column(db.Date, default=datetime.utcnow)
    specialty = db.Column(db.String(50))                # chef: menu category name
    is_available = db.Column(db.Boolean, default=True)
    user = db.relationship("User", back_populates="employee")
    role = db.relationship("Role")


class Shift(db.Model):                                  # 5
    __tablename__ = "shifts"
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    shift_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    employee = db.relationship("Employee")


class Attendance(db.Model):                             # 4
    __tablename__ = "attendance"
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    check_in = db.Column(db.DateTime, nullable=False, default=datetime.now)
    check_out = db.Column(db.DateTime)
    employee = db.relationship("Employee")

    @property
    def hours(self):
        end = self.check_out or datetime.now()
        return round((end - self.check_in).total_seconds() / 3600, 2)


class DiningTable(db.Model):                            # 6
    __tablename__ = "dining_tables"
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.Integer, unique=True, nullable=False)
    capacity = db.Column(db.Integer, default=4)
    status = db.Column(db.String(20), default="available")  # available/occupied/reserved/cleaning
    waiter_id = db.Column(db.Integer, db.ForeignKey("employees.id"))
    waiter = db.relationship("Employee")


class Reservation(db.Model):                            # 18
    __tablename__ = "reservations"
    id = db.Column(db.Integer, primary_key=True)
    table_id = db.Column(db.Integer, db.ForeignKey("dining_tables.id"), nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    guests = db.Column(db.Integer, default=2)
    reserved_for = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default="booked")  # booked/seated/cancelled
    table = db.relationship("DiningTable")


class MenuCategory(db.Model):                           # 7
    __tablename__ = "menu_categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)


class Supplier(db.Model):                               # 15
    __tablename__ = "suppliers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(200))


class Ingredient(db.Model):                             # 9
    __tablename__ = "ingredients"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    unit = db.Column(db.String(20), default="kg")
    stock_qty = db.Column(db.Float, default=0)
    min_stock = db.Column(db.Float, default=5)
    expiry_date = db.Column(db.Date)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"))
    supplier = db.relationship("Supplier")

    @property
    def is_low(self): return self.stock_qty <= self.min_stock


class FoodItem(db.Model):                               # 8
    __tablename__ = "food_items"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("menu_categories.id"), nullable=False)
    price = db.Column(db.Float, nullable=False)
    prep_time = db.Column(db.Integer, default=15)       # minutes
    image = db.Column(db.String(200))
    description = db.Column(db.String(255))
    is_available = db.Column(db.Boolean, default=True)  # manual switch
    category = db.relationship("MenuCategory")
    recipes = db.relationship("Recipe", cascade="all, delete-orphan", back_populates="food")

    @property
    def can_prepare(self):
        """Manual flag AND every recipe ingredient in sufficient stock."""
        return self.is_available and all(r.ingredient.stock_qty >= r.quantity for r in self.recipes)


class Recipe(db.Model):                                 # 10
    __tablename__ = "recipes"
    id = db.Column(db.Integer, primary_key=True)
    food_id = db.Column(db.Integer, db.ForeignKey("food_items.id"), nullable=False)
    ingredient_id = db.Column(db.Integer, db.ForeignKey("ingredients.id"), nullable=False)
    quantity = db.Column(db.Float, nullable=False)      # per single serving
    food = db.relationship("FoodItem", back_populates="recipes")
    ingredient = db.relationship("Ingredient")
    __table_args__ = (db.UniqueConstraint("food_id", "ingredient_id"),)


class Order(db.Model):                                  # 11
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    table_id = db.Column(db.Integer, db.ForeignKey("dining_tables.id"))
    order_type = db.Column(db.String(20), default="dine-in")  # dine-in/takeaway/delivery
    customer_name = db.Column(db.String(100))
    customer_phone = db.Column(db.String(20))
    waiter_id = db.Column(db.Integer, db.ForeignKey("employees.id"))
    status = db.Column(db.String(30), default="Order Received")
    created_at = db.Column(db.DateTime, default=datetime.now)
    confirmed_at = db.Column(db.DateTime)
    ready_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    delay_notified = db.Column(db.Boolean, default=False)
    table = db.relationship("DiningTable")
    waiter = db.relationship("Employee")
    items = db.relationship("OrderItem", cascade="all, delete-orphan", back_populates="order")

    @property
    def subtotal(self): return round(sum(i.price * i.quantity for i in self.items), 2)
    @property
    def payment(self):
        return Payment.query.filter_by(order_id=self.id).first()


class OrderItem(db.Model):                              # 12
    __tablename__ = "order_items"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    food_id = db.Column(db.Integer, db.ForeignKey("food_items.id"), nullable=False)
    quantity = db.Column(db.Integer, default=1)
    price = db.Column(db.Float, nullable=False)
    instructions = db.Column(db.String(255))
    order = db.relationship("Order", back_populates="items")
    food = db.relationship("FoodItem")
    task = db.relationship("KitchenTask", uselist=False, back_populates="order_item", cascade="all, delete-orphan")


class KitchenTask(db.Model):                            # 13
    __tablename__ = "kitchen_tasks"
    id = db.Column(db.Integer, primary_key=True)
    order_item_id = db.Column(db.Integer, db.ForeignKey("order_items.id"), nullable=False)
    chef_id = db.Column(db.Integer, db.ForeignKey("employees.id"))
    status = db.Column(db.String(20), default="pending")  # pending/preparing/ready/cancelled
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)
    order_item = db.relationship("OrderItem", back_populates="task")
    chef = db.relationship("Employee")


class Inventory(db.Model):                              # 14 stock movement ledger
    __tablename__ = "inventory"
    id = db.Column(db.Integer, primary_key=True)
    ingredient_id = db.Column(db.Integer, db.ForeignKey("ingredients.id"), nullable=False)
    change = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(20), nullable=False)   # purchase/consumption/wastage/adjustment
    note = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.now)
    ingredient = db.relationship("Ingredient")


class PurchaseOrder(db.Model):                          # 16
    __tablename__ = "purchase_orders"
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False)
    ingredient_id = db.Column(db.Integer, db.ForeignKey("ingredients.id"), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    cost = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default="ordered")  # ordered/delivered
    ordered_at = db.Column(db.DateTime, default=datetime.now)
    delivered_at = db.Column(db.DateTime)
    supplier = db.relationship("Supplier")
    ingredient = db.relationship("Ingredient")


class Payment(db.Model):                                # 17
    __tablename__ = "payments"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), unique=True, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)
    tax = db.Column(db.Float, default=0)
    service_charge = db.Column(db.Float, default=0)
    discount = db.Column(db.Float, default=0)
    total = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(20))                   # cash/upi/card/online
    status = db.Column(db.String(20), default="pending")
    created_at = db.Column(db.DateTime, default=datetime.now)
    paid_at = db.Column(db.DateTime)
    order = db.relationship("Order")


class Notification(db.Model):                           # 19
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    message = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(30), default="info")
    target_role = db.Column(db.String(30))              # NULL = everyone
    created_at = db.Column(db.DateTime, default=datetime.now)
    is_read = db.Column(db.Boolean, default=False)


class Feedback(db.Model):                               # 20
    __tablename__ = "customer_feedback"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.now)
