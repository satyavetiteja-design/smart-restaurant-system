import os
from dotenv import load_dotenv
load_dotenv()
BASE = os.path.dirname(os.path.abspath(__file__))

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "mysql+pymysql://root:password@localhost/restaurant_db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(BASE, "static", "uploads")
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024
    TAX_RATE = 0.05              # 5% GST
    SERVICE_CHARGE_RATE = 0.05   # dine-in only
    DELAY_MINUTES = 20           # kitchen delay threshold
    OVERTIME_AFTER_HOURS = 8
