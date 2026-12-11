# Smart Restaurant Management System
Flask + SQLAlchemy + MySQL + Flask-SocketIO + Bootstrap 5 + Chart.js

## Setup
1. **Python 3.10+**, **MySQL 8+** running locally.
2. `python -m venv venv && source venv/bin/activate` (Windows: `venv\Scripts\activate`)
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and set `DATABASE_URL` (e.g. `mysql+pymysql://root:YOURPASS@localhost/restaurant_db`) and `SECRET_KEY`.
5. Create the database: `mysql -u root -p < schema.sql`  (or just create an empty `restaurant_db`; the app creates tables itself).
6. Load demo data: `python seed.py`
7. Run: `python app.py` and open http://localhost:5000

Demo logins: `admin/admin123`, `waiter1/waiter1123`, `chef1/chef1123`, `inventory1/inventory1123`, `cashier1/cashier1123`.
New users can self-register at `/register` (the very first account becomes admin); admin can also add staff under Staff.

## Try the workflow
waiter1: New Order (pick table, add 2 × Chicken Biryani) → Confirm & send to kitchen →
chef1: Start preparing (ingredients auto-deducted per recipe) → Mark ready (waiter is notified) →
waiter1: Mark served → cashier1: Generate bill → Record payment (table moves to cleaning) → admin Dashboard.

## Structure
- `app.py` factory + role navigation · `models.py` 20 tables · `services.py` business logic (order lifecycle, chef routing, stock deduction, billing, analytics/prediction)
- `routes/` one blueprint per module · `templates/`, `static/` UI · `schema.sql` (regenerate with `python gen_schema.py`)
- `python test_workflow.py` runs an automated end-to-end test on in-memory SQLite.

## Key behaviours
- Role-based access (403 for other roles' pages); admin can access everything.
- Confirmed orders create kitchen tasks, auto-assigned to the available chef (matching category specialty) with the lowest workload; the board is sorted by waiting time + prep time; orders older than 20 min are flagged delayed (configurable in `config.py`).
- Stock is deducted from recipes when the chef starts a dish; dishes auto-disable when any ingredient is insufficient; low-stock alerts fire as stock crosses the minimum.
- Run-out prediction uses the last 14 days of consumption; peak hours and best/low sellers are on the dashboard.

## Deployment (production)
`pip install gunicorn eventlet`, set `async_mode="eventlet"` in `extensions.py`, then:
`gunicorn -k eventlet -w 1 -b 0.0.0.0:8000 "app:create_app()"` behind Nginx (proxy WebSocket upgrade headers). Set a strong `SECRET_KEY`, use a dedicated MySQL user, enable HTTPS, and change the demo passwords.
