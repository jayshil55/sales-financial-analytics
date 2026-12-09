-- SQLite schema for the Sales & Financial Analytics Dashboard.
-- One row per order line (the grain of the cleaned Superstore dataset).
-- Re-running this script rebuilds the table from scratch, so pipeline runs
-- are repeatable and never duplicate records.

DROP TABLE IF EXISTS sales;

CREATE TABLE sales (
    row_id         INTEGER,
    order_id       TEXT    NOT NULL,
    order_date     TEXT    NOT NULL,
    ship_date      TEXT,
    ship_mode      TEXT,
    customer_id    TEXT    NOT NULL,
    customer_name  TEXT,
    segment        TEXT,
    country        TEXT,
    city           TEXT,
    state          TEXT,
    postal_code    TEXT,
    region         TEXT,
    product_id     TEXT,
    category       TEXT,
    sub_category   TEXT,
    product_name   TEXT,
    sales          REAL    NOT NULL CHECK (sales >= 0),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    discount       REAL,
    profit         REAL    NOT NULL,
    order_year     INTEGER,
    order_month    INTEGER,
    year_month     TEXT,
    order_quarter  TEXT,
    shipping_days  INTEGER,
    profit_margin  REAL,
    loss_flag      INTEGER CHECK (loss_flag IN (0, 1)),
    discount_band  TEXT
);

CREATE INDEX IF NOT EXISTS idx_sales_order_id    ON sales (order_id);
CREATE INDEX IF NOT EXISTS idx_sales_order_date  ON sales (order_date);
CREATE INDEX IF NOT EXISTS idx_sales_customer_id ON sales (customer_id);
CREATE INDEX IF NOT EXISTS idx_sales_region      ON sales (region);
CREATE INDEX IF NOT EXISTS idx_sales_category    ON sales (category);
