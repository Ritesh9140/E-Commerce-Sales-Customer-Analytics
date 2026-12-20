-- =====================================================================
-- 01_schema.sql  -  Olist E-Commerce database (MySQL 8 / MariaDB 10.5+)
-- Creates the database and 9 tables with primary and foreign keys.
-- Run:  mysql -u root -p < sql/01_schema.sql
-- =====================================================================

DROP DATABASE IF EXISTS olist_ecommerce;
CREATE DATABASE olist_ecommerce CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE olist_ecommerce;

-- ---------- Dimension tables ----------

CREATE TABLE customers (
    customer_id              CHAR(32)     NOT NULL,   -- one per order
    customer_unique_id       CHAR(32)     NOT NULL,   -- the real person
    customer_zip_code_prefix CHAR(5)      NOT NULL,
    customer_city            VARCHAR(64)  NOT NULL,
    customer_state           CHAR(2)      NOT NULL,
    PRIMARY KEY (customer_id),
    INDEX idx_customers_unique (customer_unique_id),
    INDEX idx_customers_state (customer_state)
);

CREATE TABLE sellers (
    seller_id              CHAR(32)    NOT NULL,
    seller_zip_code_prefix CHAR(5)     NOT NULL,
    seller_city            VARCHAR(64) NOT NULL,
    seller_state           CHAR(2)     NOT NULL,
    PRIMARY KEY (seller_id)
);

CREATE TABLE category_translation (
    product_category_name         VARCHAR(64) NOT NULL,
    product_category_name_english VARCHAR(64) NOT NULL,
    PRIMARY KEY (product_category_name)
);

CREATE TABLE products (
    product_id                 CHAR(32)    NOT NULL,
    product_category_name      VARCHAR(64) NULL,
    product_name_length        INT         NULL,   -- source column is misspelled "lenght"
    product_description_length INT         NULL,
    product_photos_qty         INT         NULL,
    product_weight_g           INT         NULL,
    product_length_cm          INT         NULL,
    product_height_cm          INT         NULL,
    product_width_cm           INT         NULL,
    PRIMARY KEY (product_id),
    INDEX idx_products_category (product_category_name)
);

-- One row per zip-code prefix (averaged from the 1M-row raw file)
CREATE TABLE geolocation (
    zip_code_prefix CHAR(5)       NOT NULL,
    lat             DECIMAL(10,6) NOT NULL,
    lng             DECIMAL(10,6) NOT NULL,
    city            VARCHAR(64)   NOT NULL,
    state           CHAR(2)       NOT NULL,
    PRIMARY KEY (zip_code_prefix)
);

-- ---------- Fact tables ----------

CREATE TABLE orders (
    order_id                      CHAR(32)    NOT NULL,
    customer_id                   CHAR(32)    NOT NULL,
    order_status                  VARCHAR(16) NOT NULL,
    order_purchase_timestamp      DATETIME    NOT NULL,
    order_approved_at             DATETIME    NULL,
    order_delivered_carrier_date  DATETIME    NULL,
    order_delivered_customer_date DATETIME    NULL,
    order_estimated_delivery_date DATETIME    NOT NULL,
    PRIMARY KEY (order_id),
    INDEX idx_orders_customer (customer_id),
    INDEX idx_orders_purchase (order_purchase_timestamp),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE order_items (
    order_id            CHAR(32)      NOT NULL,
    order_item_id       INT           NOT NULL,   -- 1, 2, 3 ... within an order
    product_id          CHAR(32)      NOT NULL,
    seller_id           CHAR(32)      NOT NULL,
    shipping_limit_date DATETIME      NOT NULL,
    price               DECIMAL(10,2) NOT NULL,
    freight_value       DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id),
    INDEX idx_items_product (product_id),
    INDEX idx_items_seller (seller_id),
    CONSTRAINT fk_items_order   FOREIGN KEY (order_id)   REFERENCES orders (order_id),
    CONSTRAINT fk_items_product FOREIGN KEY (product_id) REFERENCES products (product_id),
    CONSTRAINT fk_items_seller  FOREIGN KEY (seller_id)  REFERENCES sellers (seller_id)
);

CREATE TABLE order_payments (
    order_id             CHAR(32)      NOT NULL,
    payment_sequential   INT           NOT NULL,
    payment_type         VARCHAR(16)   NOT NULL,
    payment_installments INT           NOT NULL,
    payment_value        DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (order_id, payment_sequential),
    CONSTRAINT fk_payments_order FOREIGN KEY (order_id) REFERENCES orders (order_id)
);

-- review_id is NOT unique in the source data (814 repeats), so the key is (review_id, order_id)
CREATE TABLE order_reviews (
    review_id               CHAR(32)     NOT NULL,
    order_id                CHAR(32)     NOT NULL,
    review_score            TINYINT      NOT NULL,
    review_comment_title    VARCHAR(64)  NULL,
    review_comment_message  VARCHAR(512) NULL,
    review_creation_date    DATETIME     NOT NULL,
    review_answer_timestamp DATETIME     NOT NULL,
    PRIMARY KEY (review_id, order_id),
    INDEX idx_reviews_order (order_id),
    CONSTRAINT fk_reviews_order FOREIGN KEY (order_id) REFERENCES orders (order_id)
);
