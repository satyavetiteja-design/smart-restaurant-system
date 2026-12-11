-- Smart Restaurant Management System - MySQL schema
CREATE DATABASE IF NOT EXISTS restaurant_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE restaurant_db;
SET FOREIGN_KEY_CHECKS=0;
DROP TABLE IF EXISTS `menu_categories`;
CREATE TABLE menu_categories (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(50) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);
DROP TABLE IF EXISTS `notifications`;
CREATE TABLE notifications (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	message VARCHAR(255) NOT NULL, 
	category VARCHAR(30), 
	target_role VARCHAR(30), 
	created_at DATETIME, 
	is_read BOOL, 
	PRIMARY KEY (id)
);
DROP TABLE IF EXISTS `roles`;
CREATE TABLE roles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(30) NOT NULL, 
	description VARCHAR(120), 
	PRIMARY KEY (id), 
	UNIQUE (name)
);
DROP TABLE IF EXISTS `suppliers`;
CREATE TABLE suppliers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	phone VARCHAR(20), 
	email VARCHAR(120), 
	address VARCHAR(200), 
	PRIMARY KEY (id)
);
DROP TABLE IF EXISTS `food_items`;
CREATE TABLE food_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	category_id INTEGER NOT NULL, 
	price FLOAT NOT NULL, 
	prep_time INTEGER, 
	image VARCHAR(200), 
	description VARCHAR(255), 
	is_available BOOL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(category_id) REFERENCES menu_categories (id)
);
DROP TABLE IF EXISTS `ingredients`;
CREATE TABLE ingredients (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	unit VARCHAR(20), 
	stock_qty FLOAT, 
	min_stock FLOAT, 
	expiry_date DATE, 
	supplier_id INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id)
);
DROP TABLE IF EXISTS `users`;
CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	username VARCHAR(50) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	role_id INTEGER NOT NULL, 
	active BOOL, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (username), 
	UNIQUE (email), 
	FOREIGN KEY(role_id) REFERENCES roles (id)
);
DROP TABLE IF EXISTS `employees`;
CREATE TABLE employees (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER, 
	full_name VARCHAR(100) NOT NULL, 
	phone VARCHAR(20), 
	address VARCHAR(200), 
	role_id INTEGER NOT NULL, 
	hourly_rate FLOAT, 
	hire_date DATE, 
	specialty VARCHAR(50), 
	is_available BOOL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(role_id) REFERENCES roles (id)
);
DROP TABLE IF EXISTS `inventory`;
CREATE TABLE inventory (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	ingredient_id INTEGER NOT NULL, 
	`change` FLOAT NOT NULL, 
	reason VARCHAR(20) NOT NULL, 
	note VARCHAR(200), 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(ingredient_id) REFERENCES ingredients (id)
);
DROP TABLE IF EXISTS `purchase_orders`;
CREATE TABLE purchase_orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	supplier_id INTEGER NOT NULL, 
	ingredient_id INTEGER NOT NULL, 
	quantity FLOAT NOT NULL, 
	cost FLOAT, 
	status VARCHAR(20), 
	ordered_at DATETIME, 
	delivered_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id), 
	FOREIGN KEY(ingredient_id) REFERENCES ingredients (id)
);
DROP TABLE IF EXISTS `recipes`;
CREATE TABLE recipes (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	food_id INTEGER NOT NULL, 
	ingredient_id INTEGER NOT NULL, 
	quantity FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (food_id, ingredient_id), 
	FOREIGN KEY(food_id) REFERENCES food_items (id), 
	FOREIGN KEY(ingredient_id) REFERENCES ingredients (id)
);
DROP TABLE IF EXISTS `attendance`;
CREATE TABLE attendance (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	employee_id INTEGER NOT NULL, 
	check_in DATETIME NOT NULL, 
	check_out DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(employee_id) REFERENCES employees (id)
);
DROP TABLE IF EXISTS `dining_tables`;
CREATE TABLE dining_tables (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	number INTEGER NOT NULL, 
	capacity INTEGER, 
	status VARCHAR(20), 
	waiter_id INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (number), 
	FOREIGN KEY(waiter_id) REFERENCES employees (id)
);
DROP TABLE IF EXISTS `shifts`;
CREATE TABLE shifts (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	employee_id INTEGER NOT NULL, 
	shift_date DATE NOT NULL, 
	start_time TIME NOT NULL, 
	end_time TIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(employee_id) REFERENCES employees (id)
);
DROP TABLE IF EXISTS `orders`;
CREATE TABLE orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	table_id INTEGER, 
	order_type VARCHAR(20), 
	customer_name VARCHAR(100), 
	customer_phone VARCHAR(20), 
	waiter_id INTEGER, 
	status VARCHAR(30), 
	created_at DATETIME, 
	confirmed_at DATETIME, 
	ready_at DATETIME, 
	completed_at DATETIME, 
	delay_notified BOOL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(table_id) REFERENCES dining_tables (id), 
	FOREIGN KEY(waiter_id) REFERENCES employees (id)
);
DROP TABLE IF EXISTS `reservations`;
CREATE TABLE reservations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	table_id INTEGER NOT NULL, 
	customer_name VARCHAR(100) NOT NULL, 
	phone VARCHAR(20), 
	guests INTEGER, 
	reserved_for DATETIME NOT NULL, 
	status VARCHAR(20), 
	PRIMARY KEY (id), 
	FOREIGN KEY(table_id) REFERENCES dining_tables (id)
);
DROP TABLE IF EXISTS `customer_feedback`;
CREATE TABLE customer_feedback (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	rating INTEGER NOT NULL, 
	comment VARCHAR(255), 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);
DROP TABLE IF EXISTS `order_items`;
CREATE TABLE order_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	food_id INTEGER NOT NULL, 
	quantity INTEGER, 
	price FLOAT NOT NULL, 
	instructions VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(food_id) REFERENCES food_items (id)
);
DROP TABLE IF EXISTS `payments`;
CREATE TABLE payments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	subtotal FLOAT NOT NULL, 
	tax FLOAT, 
	service_charge FLOAT, 
	discount FLOAT, 
	total FLOAT NOT NULL, 
	method VARCHAR(20), 
	status VARCHAR(20), 
	created_at DATETIME, 
	paid_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (order_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);
DROP TABLE IF EXISTS `kitchen_tasks`;
CREATE TABLE kitchen_tasks (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_item_id INTEGER NOT NULL, 
	chef_id INTEGER, 
	status VARCHAR(20), 
	started_at DATETIME, 
	finished_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_item_id) REFERENCES order_items (id), 
	FOREIGN KEY(chef_id) REFERENCES employees (id)
);
SET FOREIGN_KEY_CHECKS=1;

INSERT INTO roles (name, description) VALUES ('admin','Admin / Manager'),('waiter','Waiter'),('chef','Chef'),('inventory','Inventory Manager'),('cashier','Cashier');
-- Create demo users, menu, stock and tables with:  python seed.py
