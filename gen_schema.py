"""Generate schema.sql (MySQL DDL) from the models: python gen_schema.py"""
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import mysql
from app import create_app
from extensions import db
import models

out = ["-- Smart Restaurant Management System - MySQL schema",
       "CREATE DATABASE IF NOT EXISTS restaurant_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;",
       "USE restaurant_db;", "SET FOREIGN_KEY_CHECKS=0;"]
with create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://"}).app_context():
    for t in db.metadata.sorted_tables:
        out.append(f"DROP TABLE IF EXISTS `{t.name}`;")
        out.append(str(CreateTable(t).compile(dialect=mysql.dialect())).strip() + ";")
out.append("SET FOREIGN_KEY_CHECKS=1;")
out.append("""
INSERT INTO roles (name, description) VALUES ('admin','Admin / Manager'),('waiter','Waiter'),('chef','Chef'),('inventory','Inventory Manager'),('cashier','Cashier');
-- Create demo users, menu, stock and tables with:  python seed.py
""")
open("schema.sql", "w").write("\n".join(out))
print("schema.sql written")
