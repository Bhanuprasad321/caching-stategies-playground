import sqlite3
import time #for artificial delay
from pathlib import Path
from contextlib import closing #automatically close database connections

DB_PATH = Path(__file__).resolve().parent.parent / "products.db" #database is created in the project root
DB_DELAY = 0.15 #articial delay (150 milliseconds)


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                price INTEGER NOT NULL
            )
        """)

        products = [
            (i, f"Product {i}", i * 100)
            for i in range(1, 101)
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO products (id, name, price)
            VALUES (?, ?, ?)
        """, products)

        conn.commit()


def get_product(product_id: int):
    time.sleep(DB_DELAY)

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row # sqlite3.Row allows us to access columns by name and convert the result into a dictionary

        product = conn.execute(
            "SELECT * FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()

        return dict(product) if product else None


def update_product(product_id: int, name: str, price: int):
    time.sleep(DB_DELAY)

    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.execute("""
            UPDATE products
            SET name = ?, price = ?
            WHERE id = ?
        """, (name, price, product_id))

        conn.commit()

        if cursor.rowcount == 0:
            return None

        return {
            "id": product_id,
            "name": name,
            "price": price
        }


def batch_update_products(updates: list):

    if not updates:
        return 0

    time.sleep(DB_DELAY)

    with closing(sqlite3.connect(DB_PATH)) as conn:

        with conn:
            cursor = conn.executemany("""
                UPDATE products
                SET name = ?, price = ?
                WHERE id = ?
            """, updates)

            if cursor.rowcount != len(updates):
                raise ValueError("One or more products not found")

        return cursor.rowcount