import requests
import time
import csv
import sqlite3

from statistics import mean
from pathlib import Path
from contextlib import closing

BASE_URL = "http://127.0.0.1:8000"

ITERATIONS = 20
PRODUCT_COUNT = 5

OUTPUT_DIR = Path(__file__).resolve().parent
DB_PATH = OUTPUT_DIR.parent / "products.db"

session = requests.Session()

results = []
summary = []


def read_database():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        rows = conn.execute("""
            SELECT id, price FROM products
            WHERE id BETWEEN 1 AND 5
        """).fetchall()

        return dict(rows)


def reset_products():
    for product_id in range(1, PRODUCT_COUNT + 1):
        response = session.put(
            f"{BASE_URL}/products/{product_id}",
            params={"strategy": "write_through"},
            json={
                "name": f"Product {product_id}",
                "price": 50000
            },
            timeout=10
        )

        response.raise_for_status()


def benchmark(strategy):

    reset_products()

    latencies = []
    expected = {}

    print(f"\n=== {strategy.upper()} ===")

    # Send 20 PUT requests across 5 products
    for i in range(1, ITERATIONS + 1):

        product_id = (i - 1) % PRODUCT_COUNT + 1
        price = 60000 + i * 100

        start = time.perf_counter()

        response = session.put(
            f"{BASE_URL}/products/{product_id}",
            params={"strategy": strategy},
            json={
                "name": f"Product {product_id}",
                "price": price
            },
            timeout=10
        )

        latency = (time.perf_counter() - start) * 1000

        response.raise_for_status()

        assert response.json()["price"] == price

        expected[product_id] = price
        latencies.append(latency)

        results.append({
            "Strategy": strategy,
            "Request": i,
            "Product_ID": product_id,
            "Price": price,
            "Latency_ms": round(latency, 3)
        })

        print(
            f"PUT {i:02d} | Product {product_id} | "
            f"{latency:.3f} ms"
        )

    acknowledged_at = time.perf_counter()

    # Inspect SQLite immediately after all writes
    immediate_db = read_database()

    print("\nExpected final values:", expected)
    print("Immediate SQLite values:", immediate_db)

    # Verify latest values through the caching strategy
    for product_id, price in expected.items():

        response = session.get(
            f"{BASE_URL}/products/{product_id}",
            params={"strategy": strategy},
            timeout=10
        )

        response.raise_for_status()

        assert response.json()["price"] == price

    # Wait until all values are persisted
    deadline = time.perf_counter() + 45

    while read_database() != expected:

        if time.perf_counter() >= deadline:
            raise TimeoutError("Database flush not observed")

        time.sleep(0.5)

    persistence_wait = time.perf_counter() - acknowledged_at

    print("Final SQLite values:", read_database())
    print("All updates persisted successfully")

    result = {
        "Strategy": strategy,
        "Requests": ITERATIONS,
        "Distinct_Products": PRODUCT_COUNT,
        "Average_PUT_ms": round(mean(latencies), 3),
        "Minimum_PUT_ms": round(min(latencies), 3),
        "Maximum_PUT_ms": round(max(latencies), 3),
        "Total_PUT_ms": round(sum(latencies), 3),
        "DB_Matched_Immediately": immediate_db == expected,
        "Persistence_Verification_s": round(
            persistence_wait, 3
        )
    }

    summary.append(result)


def save_csv(filename, data):

    with open(
        OUTPUT_DIR / filename,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=data[0].keys()
        )

        writer.writeheader()
        writer.writerows(data)


benchmark("write_behind")
benchmark("write_through")

save_csv("write-behind-results.csv", results)
save_csv("write-behind-summary.csv", summary)

print("\n=== FINAL SUMMARY ===")

for row in summary:
    print()

    for key, value in row.items():
        print(f"{key}: {value}")

session.close()