import os
import sqlite3
import time

ORDER_URL = "https://www.swiggy.com/dapi/order/all"
DB_PATH = "swiggy.db"
PAGE_DELAY = 1.5  # seconds between API calls
TIMEOUT = 20  # seconds


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

def load_cookie_string(env_path=".env"):
    """Read SWIGGY_COOKIE from .env file. Returns the raw cookie header string."""
    if not os.path.exists(env_path):
        raise FileNotFoundError(
            f"{env_path} not found. Copy .env.example to .env and fill in your cookie."
        )
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line.startswith("SWIGGY_COOKIE="):
                return line.partition("=")[2].strip()
    raise ValueError("SWIGGY_COOKIE not found in .env")


def make_session(cookie_string):
    import requests
    s = requests.Session()
    s.headers.update({
        "user-agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
        ),
        "Cookie": cookie_string,
    })
    return s


# ---------------------------------------------------------------------------
# Fetch orders
# ---------------------------------------------------------------------------

def fetch_page(session, offset_id=None):
    url = ORDER_URL if offset_id is None else f"{ORDER_URL}?order_id={offset_id}"
    resp = session.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json().get("data", {})


def fetch_all_orders(session):
    data = fetch_page(session)
    orders = data.get("orders", [])
    total = data.get("total_orders", 0)
    print(f"Total orders on account: {total}")

    if not orders:
        return []

    all_orders = list(orders)

    while len(orders) > 0:
        offset_id = orders[-1]["order_id"]
        time.sleep(PAGE_DELAY)
        data = fetch_page(session, offset_id)
        orders = data.get("orders", [])
        all_orders.extend(orders)
        print(f"  Fetched {len(all_orders)} / {total}", end="\r")

    print()
    return all_orders


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

def init_db(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id        TEXT PRIMARY KEY,
            order_total     REAL,
            restaurant_name TEXT,
            order_time      TEXT,
            order_status    TEXT,
            rain_mode       BOOLEAN,
            on_time         BOOLEAN
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id                   INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id             TEXT,
            item_name            TEXT,
            is_veg               BOOLEAN,
            quantity             INTEGER,
            meal_quantity        INTEGER,
            base_price           REAL,
            final_price          REAL,
            subtotal             REAL,
            total                REAL,
            effective_item_price REAL,
            item_total_discount  REAL,
            packing_charges      REAL,
            gst                  REAL,
            service_charges      REAL,
            service_tax          REAL,
            category             TEXT,
            veg_classifier       TEXT,
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        );
    """)
    conn.commit()


def save_orders(conn, raw_orders):
    inserted_orders = 0
    inserted_items = 0

    for o in raw_orders:
        if o.get("order_status") != "Delivered":
            continue

        order_id = str(o.get("order_id"))
        try:
            cur = conn.execute(
                """INSERT OR IGNORE INTO orders
                   (order_id, order_total, restaurant_name, order_time, order_status, rain_mode, on_time)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    order_id,
                    o.get("order_total"),
                    o.get("restaurant_name"),
                    o.get("order_time"),
                    o.get("order_status"),
                    o.get("rain_mode", False),
                    o.get("on_time", True),
                ),
            )
        except sqlite3.Error as e:
            print(f"  Skipping order {order_id}: {e}")
            continue

        if cur.rowcount == 0:
            continue  # order already in DB, skip its items entirely

        inserted_orders += 1
        for item in o.get("order_items", []):
            charges = item.get("item_charges", {})
            attrs = item.get("attributes", {})
            category = item.get("category_details", {}).get("category")
            try:
                conn.execute(
                    """INSERT INTO order_items (
                        order_id, item_name, is_veg, quantity, meal_quantity,
                        base_price, final_price, subtotal, total,
                        effective_item_price, item_total_discount, packing_charges,
                        gst, service_charges, service_tax,
                        category, veg_classifier
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        order_id,
                        item.get("name"),
                        item.get("is_veg"),
                        item.get("quantity"),
                        item.get("meal_quantity"),
                        item.get("base_price"),
                        item.get("final_price"),
                        item.get("subtotal"),
                        item.get("total"),
                        item.get("effective_item_price"),
                        item.get("item_total_discount"),
                        item.get("packing_charges"),
                        charges.get("GST"),
                        charges.get("Service Charges"),
                        charges.get("Service Tax"),
                        category,
                        attrs.get("vegClassifier"),
                    ),
                )
                inserted_items += 1
            except sqlite3.Error as e:
                print(f"  Skipping item in order {order_id}: {e}")

    conn.commit()
    return inserted_orders, inserted_items


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    cookie_string = load_cookie_string()
    session = make_session(cookie_string)

    print("Fetching orders...")
    raw_orders = fetch_all_orders(session)
    print(f"Downloaded {len(raw_orders)} orders (including non-delivered).")

    with sqlite3.connect(DB_PATH) as conn:
        init_db(conn)
        orders_saved, items_saved = save_orders(conn, raw_orders)

    print(f"Saved {orders_saved} new orders and {items_saved} items to {DB_PATH}.")
