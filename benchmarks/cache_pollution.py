import requests
import redis
import sqlite3
import time
import csv

from statistics import mean
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"
TOTAL_PRODUCTS = 100
READ_PRODUCTS = 20

OUTPUT_DIR = Path(__file__).resolve().parent
DB_PATH = OUTPUT_DIR.parent / "products.db"

redis_client = redis.Redis(
    host="127.0.0.1",
    port=6379,
    decode_responses=True
)

session = requests.Session()
summary = []


def reset_experiment():
    # Restore identical database state
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE products SET price = id * 100")
    conn.commit()
    conn.close()

    # Remove existing product cache entries
    keys = list(redis_client.scan_iter(
        match="playground:product:*"
    ))

    if keys:
        redis_client.delete(*keys)


def cache_usage():

    keys = list(redis_client.scan_iter(
        match="playground:product:*"
    ))

    sizes = [
        redis_client.memory_usage(key)
        for key in keys
    ]

    sizes = [size for size in sizes if size is not None]

    return len(sizes), sum(sizes)


def get_stats(strategy):
    response = session.get(
        f"{BASE_URL}/stats",
        params={"strategy": strategy},
        timeout=10
    )
    response.raise_for_status()
    return response.json()


def benchmark(strategy):

    reset_experiment()

    before = get_stats(strategy)

    put_times = []
    get_times = []

    print(f"\n=== {strategy.upper()} ===")

    # Phase 1: Update all 100 products
    for i in range(1, TOTAL_PRODUCTS + 1):

        start = time.perf_counter()

        response = session.put(
            f"{BASE_URL}/products/{i}",
            params={"strategy": strategy},
            json={
                "name": f"Product {i}",
                "price": i * 100 + 50
            },
            timeout=10
        )

        latency = (time.perf_counter() - start) * 1000
        response.raise_for_status()
        put_times.append(latency)

    keys_after_writes, memory_after_writes = cache_usage()

    print(f"Cached products after writes: {keys_after_writes}")

    # Phase 2: Read only 20 products
    for i in range(1, READ_PRODUCTS + 1):

        start = time.perf_counter()

        response = session.get(
            f"{BASE_URL}/products/{i}",
            params={"strategy": strategy},
            timeout=10
        )

        latency = (time.perf_counter() - start) * 1000
        response.raise_for_status()

        assert response.json()["price"] == i * 100 + 50

        get_times.append(latency)

    keys_after_reads, memory_after_reads = cache_usage()

    after = get_stats(strategy)

    hits = after["hits"] - before["hits"]
    misses = after["misses"] - before["misses"]

    result = {
        "Strategy": strategy,
        "PUT_Requests": TOTAL_PRODUCTS,
        "GET_Requests": READ_PRODUCTS,
        "Average_PUT_ms": round(mean(put_times), 3),
        "Average_GET_ms": round(mean(get_times), 3),
        "Keys_After_Writes": keys_after_writes,
        "Keys_After_Reads": keys_after_reads,
        "Memory_After_Writes_Bytes": memory_after_writes,
        "Memory_After_Reads_Bytes": memory_after_reads,
        "Hits": hits,
        "Misses": misses,
        "Hit_Ratio_Percent": round(
            hits / (hits + misses) * 100, 2
        ) if hits + misses else 0
    }

    summary.append(result)

    for key, value in result.items():
        print(f"{key}: {value}")


benchmark("write_through")
benchmark("write_around")

with open(
    OUTPUT_DIR / "cache-pollution-summary.csv",
    "w",
    newline="",
    encoding="utf-8"
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=summary[0].keys()
    )

    writer.writeheader()
    writer.writerows(summary)

session.close()

print("\nBenchmark completed. Results saved.")