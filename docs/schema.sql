-- PostgreSQL schema generated from app/models.py (money columns store paise as INTEGER).

CREATE TABLE catalog_products (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	image_url VARCHAR(500) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE categories (
	id SERIAL NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE platforms (
	id SERIAL NOT NULL, 
	code VARCHAR(30) NOT NULL, 
	name VARCHAR(60) NOT NULL, 
	delivery_fee INTEGER NOT NULL, 
	free_delivery_above INTEGER NOT NULL, 
	eta_minutes INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);

CREATE TABLE refresh_runs (
	id SERIAL NOT NULL, 
	platform_code VARCHAR(30) NOT NULL, 
	source VARCHAR(30) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	listings INTEGER NOT NULL, 
	error VARCHAR(500) NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (role IN ('customer','vendor','admin'))
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE orders (
	id SERIAL NOT NULL, 
	customer_id INTEGER NOT NULL, 
	total INTEGER NOT NULL, 
	address VARCHAR(500) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES users (id)
);

CREATE INDEX ix_orders_customer_id ON orders (customer_id);

CREATE TABLE product_prices (
	id SERIAL NOT NULL, 
	catalog_product_id INTEGER NOT NULL, 
	platform_id INTEGER NOT NULL, 
	external_id VARCHAR(100) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	price INTEGER NOT NULL, 
	mrp INTEGER, 
	available BOOLEAN NOT NULL, 
	source VARCHAR(30) NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (platform_id, external_id), 
	FOREIGN KEY(catalog_product_id) REFERENCES catalog_products (id), 
	FOREIGN KEY(platform_id) REFERENCES platforms (id)
);

CREATE INDEX ix_product_prices_catalog_product_id ON product_prices (catalog_product_id);

CREATE INDEX ix_product_prices_platform_id ON product_prices (platform_id);

CREATE TABLE vendors (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	store_name VARCHAR(120) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	commission_percent INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status IN ('pending','approved','rejected')), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (store_name)
);

CREATE TABLE payments (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	method VARCHAR(20) NOT NULL, 
	amount INTEGER NOT NULL, 
	refunded_amount INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	reference VARCHAR(60) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	UNIQUE (reference)
);

CREATE TABLE price_history (
	id SERIAL NOT NULL, 
	product_price_id INTEGER NOT NULL, 
	price INTEGER NOT NULL, 
	available BOOLEAN NOT NULL, 
	recorded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_price_id) REFERENCES product_prices (id)
);

CREATE INDEX ix_price_history_product_price_id ON price_history (product_price_id);

CREATE TABLE products (
	id SERIAL NOT NULL, 
	vendor_id INTEGER NOT NULL, 
	category_id INTEGER NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	description TEXT NOT NULL, 
	price INTEGER NOT NULL, 
	image_url VARCHAR(500) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (price > 0), 
	FOREIGN KEY(vendor_id) REFERENCES vendors (id), 
	FOREIGN KEY(category_id) REFERENCES categories (id)
);

CREATE INDEX ix_products_category_id ON products (category_id);

CREATE INDEX ix_products_name ON products (name);

CREATE INDEX ix_products_vendor_id ON products (vendor_id);

CREATE TABLE vendor_orders (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	vendor_id INTEGER NOT NULL, 
	subtotal INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id, vendor_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(vendor_id) REFERENCES vendors (id)
);

CREATE INDEX ix_vendor_orders_order_id ON vendor_orders (order_id);

CREATE INDEX ix_vendor_orders_vendor_id ON vendor_orders (vendor_id);

CREATE TABLE commissions (
	id SERIAL NOT NULL, 
	vendor_order_id INTEGER NOT NULL, 
	percent INTEGER NOT NULL, 
	gross INTEGER NOT NULL, 
	commission_amount INTEGER NOT NULL, 
	vendor_payout INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	settled_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (vendor_order_id), 
	FOREIGN KEY(vendor_order_id) REFERENCES vendor_orders (id)
);

CREATE TABLE inventory (
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (product_id), 
	CHECK (quantity >= 0), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE order_items (
	id SERIAL NOT NULL, 
	vendor_order_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	product_name VARCHAR(160) NOT NULL, 
	unit_price INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (quantity > 0), 
	FOREIGN KEY(vendor_order_id) REFERENCES vendor_orders (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE INDEX ix_order_items_vendor_order_id ON order_items (vendor_order_id);
