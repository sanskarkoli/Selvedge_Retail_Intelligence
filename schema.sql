PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS products (
    sku_id         TEXT PRIMARY KEY,
    style_name     TEXT NOT NULL CHECK (length(trim(style_name)) > 0),
    category       TEXT NOT NULL CHECK (length(trim(category)) > 0),
    price_tier     TEXT NOT NULL CHECK (length(trim(price_tier)) > 0),
    season         TEXT NOT NULL CHECK (length(trim(season)) > 0),
    cost_price     REAL NOT NULL CHECK (cost_price >= 0),
    retail_price   REAL NOT NULL CHECK (retail_price > 0),
    lead_time_days INTEGER NOT NULL CHECK (lead_time_days >= 0),
    received_date  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sales (
    sale_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    date       TEXT NOT NULL,
    sku_id     TEXT NOT NULL,
    units_sold INTEGER NOT NULL CHECK (units_sold >= 0),
    revenue    REAL NOT NULL CHECK (revenue >= 0),
    FOREIGN KEY (sku_id) REFERENCES products(sku_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS inventory (
    sku_id       TEXT PRIMARY KEY,
    on_hand_qty  INTEGER NOT NULL CHECK (on_hand_qty >= 0),
    on_order_qty INTEGER NOT NULL DEFAULT 0 CHECK (on_order_qty >= 0),
    FOREIGN KEY (sku_id) REFERENCES products(sku_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sales_sku_id ON sales(sku_id);
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(date);
CREATE INDEX IF NOT EXISTS idx_products_filters ON products(category, season, price_tier);
