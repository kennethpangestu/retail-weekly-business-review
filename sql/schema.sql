-- Star schema for the weekly business review.
-- Grain of the fact table: one invoice line (a sale or a cancellation of merchandise).

DROP TABLE IF EXISTS fact_sales_line;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_week;
DROP TABLE IF EXISTS dim_country;

CREATE TABLE fact_sales_line (
    invoice       TEXT    NOT NULL,
    invoice_ts    TEXT    NOT NULL,
    invoice_date  TEXT    NOT NULL,
    week_start    TEXT    NOT NULL REFERENCES dim_week(week_start),
    stock_code    TEXT    NOT NULL REFERENCES dim_product(stock_code),
    quantity      REAL    NOT NULL,
    unit_price    REAL    NOT NULL,
    line_value    REAL    NOT NULL,
    customer_id   INTEGER REFERENCES dim_customer(customer_id),  -- NULL = guest / unidentified
    country       TEXT    NOT NULL REFERENCES dim_country(country),
    line_type     TEXT    NOT NULL CHECK (line_type IN ('sale', 'cancellation'))
);

CREATE TABLE dim_customer (
    customer_id      INTEGER PRIMARY KEY,
    first_order_date TEXT NOT NULL,
    first_order_week TEXT NOT NULL,
    home_country     TEXT NOT NULL
);

CREATE TABLE dim_product (
    stock_code       TEXT PRIMARY KEY,
    description      TEXT,
    first_sold_week  TEXT
);

CREATE TABLE dim_week (
    week_start          TEXT PRIMARY KEY,   -- Monday, ISO week
    week_end            TEXT NOT NULL,      -- Sunday
    iso_year            INTEGER NOT NULL,
    iso_week            INTEGER NOT NULL,
    week_label          TEXT NOT NULL,      -- e.g. 2011-W46
    trading_days        INTEGER NOT NULL,   -- days with at least one sale
    is_complete         INTEGER NOT NULL,   -- 1 if the data covers the whole week
    is_short_week       INTEGER NOT NULL,   -- 1 if fewer trading days than normal (holidays)
    lookback_complete   INTEGER NOT NULL    -- 1 if the data has 39 weeks of history before it
);

CREATE TABLE dim_country (
    country      TEXT PRIMARY KEY,
    is_domestic  INTEGER NOT NULL           -- 1 = United Kingdom
);

CREATE INDEX ix_fact_week ON fact_sales_line(week_start, line_type);
CREATE INDEX ix_fact_customer ON fact_sales_line(customer_id);
CREATE INDEX ix_fact_product ON fact_sales_line(stock_code, week_start);
