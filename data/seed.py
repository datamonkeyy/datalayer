"""
Seed script: creates a realistic retail SQLite DB for the prototype.
Schema mirrors a simplified Woolworths/Walmart-style data warehouse.
"""
import sqlite3
import random
from datetime import datetime, timedelta

DB_PATH = "data/retail.db"

DDL = """
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id     INTEGER PRIMARY KEY,
    customer_name   TEXT,
    segment         TEXT,   -- 'Consumer', 'Corporate', 'SMB'
    region          TEXT,   -- 'NSW', 'VIC', 'QLD', 'WA', 'SA'
    acquisition_channel TEXT, -- 'organic', 'paid_search', 'referral', 'email'
    created_at      DATE
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id      INTEGER PRIMARY KEY,
    product_name    TEXT,
    category        TEXT,   -- 'Fresh Produce', 'Dairy', 'Bakery', 'Beverages', 'Snacks'
    subcategory     TEXT,
    brand           TEXT,
    unit_cost       REAL,
    unit_price      REAL,
    is_private_label INTEGER  -- 0/1
);

CREATE TABLE IF NOT EXISTS dim_store (
    store_id        INTEGER PRIMARY KEY,
    store_name      TEXT,
    store_type      TEXT,   -- 'Superstore', 'Metro', 'Online'
    region          TEXT,
    state           TEXT,
    opened_date     DATE
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_id         TEXT PRIMARY KEY,  -- YYYY-MM-DD
    year            INTEGER,
    quarter         INTEGER,
    month           INTEGER,
    week            INTEGER,
    day_of_week     TEXT,
    is_weekend      INTEGER,
    is_public_holiday INTEGER
);

CREATE TABLE IF NOT EXISTS fct_orders (
    order_id        INTEGER PRIMARY KEY,
    customer_id     INTEGER REFERENCES dim_customer(customer_id),
    store_id        INTEGER REFERENCES dim_store(store_id),
    order_date      TEXT,   -- FK to dim_date.date_id
    order_status    TEXT,   -- 'completed', 'returned', 'pending'
    total_amount    REAL,
    discount_amount REAL,
    shipping_cost   REAL
);

CREATE TABLE IF NOT EXISTS fct_order_items (
    item_id         INTEGER PRIMARY KEY,
    order_id        INTEGER REFERENCES fct_orders(order_id),
    product_id      INTEGER REFERENCES dim_product(product_id),
    quantity        INTEGER,
    unit_price      REAL,
    unit_cost       REAL,
    line_revenue    REAL,
    line_margin     REAL
);

CREATE TABLE IF NOT EXISTS fct_customer_events (
    event_id        INTEGER PRIMARY KEY,
    customer_id     INTEGER REFERENCES dim_customer(customer_id),
    event_date      TEXT,
    event_type      TEXT,   -- 'signup', 'churn', 'reactivation', 'loyalty_tier_change'
    metadata        TEXT    -- JSON string
);
"""

def seed():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executescript(DDL)

    random.seed(42)
    segments = ['Consumer', 'Corporate', 'SMB']
    regions = ['NSW', 'VIC', 'QLD', 'WA', 'SA']
    channels = ['organic', 'paid_search', 'referral', 'email']

    # Customers
    for i in range(1, 501):
        cur.execute(
            "INSERT OR IGNORE INTO dim_customer VALUES (?,?,?,?,?,?)",
            (i, f"Customer_{i}", random.choice(segments), random.choice(regions),
             random.choice(channels),
             (datetime(2022,1,1) + timedelta(days=random.randint(0,730))).strftime('%Y-%m-%d'))
        )

    # Products
    cats = {
        'Fresh Produce': ['Apples','Bananas','Tomatoes','Spinach','Carrots'],
        'Dairy': ['Full Cream Milk','Greek Yoghurt','Cheddar','Butter','Cream Cheese'],
        'Bakery': ['Sourdough','White Bread','Croissants','Muffins','Bagels'],
        'Beverages': ['Orange Juice','Sparkling Water','Coffee Beans','Green Tea','Kombucha'],
        'Snacks': ['Corn Chips','Muesli Bar','Popcorn','Dark Chocolate','Mixed Nuts'],
    }
    brands = ['Woolworths Select','Macro Organic','Coles','No Name','Signature']
    pid = 1
    for cat, items in cats.items():
        for item in items:
            cost = round(random.uniform(1.5, 8.0), 2)
            cur.execute(
                "INSERT OR IGNORE INTO dim_product VALUES (?,?,?,?,?,?,?,?)",
                (pid, item, cat, cat.split()[0], random.choice(brands),
                 cost, round(cost * random.uniform(1.3, 2.2), 2), random.randint(0,1))
            )
            pid += 1

    # Stores
    store_types = ['Superstore', 'Metro', 'Online']
    for i in range(1, 21):
        cur.execute(
            "INSERT OR IGNORE INTO dim_store VALUES (?,?,?,?,?,?)",
            (i, f"Store_{i}", random.choice(store_types),
             random.choice(regions), random.choice(regions),
             '2020-01-01')
        )

    # Dates
    start = datetime(2023,1,1)
    for d in range(730):
        dt = start + timedelta(days=d)
        date_str = dt.strftime('%Y-%m-%d')
        cur.execute("INSERT OR IGNORE INTO dim_date VALUES (?,?,?,?,?,?,?,?)",
            (date_str, dt.year, (dt.month-1)//3+1, dt.month,
             dt.isocalendar()[1], dt.strftime('%A'),
             1 if dt.weekday() >= 5 else 0, 0))

    # Orders + items
    statuses = ['completed']*85 + ['returned']*10 + ['pending']*5
    order_id = 1
    item_id = 1
    for _ in range(3000):
        cust = random.randint(1,500)
        store = random.randint(1,20)
        dt = (start + timedelta(days=random.randint(0,729))).strftime('%Y-%m-%d')
        status = random.choice(statuses)
        discount = round(random.uniform(0, 15), 2)
        shipping = round(random.uniform(0, 9.99), 2) if random.random() > 0.3 else 0
        total = round(random.uniform(20, 300), 2)
        cur.execute(
            "INSERT OR IGNORE INTO fct_orders VALUES (?,?,?,?,?,?,?,?)",
            (order_id, cust, store, dt, status, total, discount, shipping)
        )
        for _ in range(random.randint(1,6)):
            prod = random.randint(1,25)
            qty = random.randint(1,5)
            up = round(random.uniform(2,20), 2)
            uc = round(up * 0.6, 2)
            rev = round(up * qty, 2)
            margin = round((up - uc) * qty, 2)
            cur.execute(
                "INSERT OR IGNORE INTO fct_order_items VALUES (?,?,?,?,?,?,?,?)",
                (item_id, order_id, prod, qty, up, uc, rev, margin)
            )
            item_id += 1
        order_id += 1

    # Customer events
    event_types = ['signup','churn','reactivation','loyalty_tier_change']
    for i in range(1,801):
        cust = random.randint(1,500)
        dt = (start + timedelta(days=random.randint(0,729))).strftime('%Y-%m-%d')
        cur.execute(
            "INSERT OR IGNORE INTO fct_customer_events VALUES (?,?,?,?,?)",
            (i, cust, dt, random.choice(event_types), '{}')
        )

    conn.commit()
    conn.close()
    print("Database seeded successfully.")

if __name__ == "__main__":
    seed()
