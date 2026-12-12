import requests
import time
import csv
from statistics import mean
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"
PRODUCT_ID = 1
ITERATIONS = 20

OUTPUT_DIR = Path(__file__).resolve().parent

results = []
summary = []

session = requests.Session()


def get_stats(strategy):
    response = session.get(
        f"{BASE_URL}/stats",
        params={"strategy": strategy},
        timeout=10
    )
    response.raise_for_status()
    return response.json()


def benchmark(strategy):

    url = f"{BASE_URL}/products/{PRODUCT_ID}"
    params = {"strategy": strategy}

    # Establish the same initial state for both strategies
    response = session.put(
        url,
        params=params,
        json={"name": "Laptop", "price": 50000},
        timeout=10
    )
    response.raise_for_status()

    response = session.get(url, params=params, timeout=10)
    response.raise_for_status()

    before = get_stats(strategy)

    put_times = []
    get_times = []

    print(f"\n=== {strategy.upper()} ===")

    for i in range(1, ITERATIONS + 1):

        product = {
            "name": "Laptop",
            "price": 50000 + i * 100
        }

        # Measure PUT latency
        start = time.perf_counter()

        response = session.put(
            url,
            params=params,
            json=product,
            timeout=10
        )

        put_ms = (time.perf_counter() - start) * 1000
        response.raise_for_status()

        # Measure GET latency
        start = time.perf_counter()

        response = session.get(
            url,
            params=params,
            timeout=10
        )

        get_ms = (time.perf_counter() - start) * 1000
        response.raise_for_status()

        # Verify data consistency
        assert response.json()["price"] == product["price"]

        put_times.append(put_ms)
        get_times.append(get_ms)

        results.append({
            "Strategy": strategy,
            "Iteration": i,
            "PUT_ms": round(put_ms, 3),
            "GET_ms": round(get_ms, 3),
            "Total_ms": round(put_ms + get_ms, 3)
        })

        print(
            f"Iteration {i:02d} | "
            f"PUT: {put_ms:.3f} ms | "
            f"GET: {get_ms:.3f} ms"
        )

    after = get_stats(strategy)

    hits = after["hits"] - before["hits"]
    misses = after["misses"] - before["misses"]
    total = hits + misses

    summary.append({
        "Strategy": strategy,
        "Iterations": ITERATIONS,
        "Average_PUT_ms": round(mean(put_times), 3),
        "Average_GET_ms": round(mean(get_times), 3),
        "Average_Total_ms": round(
            mean(put_times) + mean(get_times), 3
        ),
        "Hits": hits,
        "Misses": misses,
        "Hit_Ratio_Percent": round(
            hits / total * 100, 2
        ) if total else 0
    })


benchmark("cache_aside")
benchmark("write_through")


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


save_csv("write-comparison-results.csv", results)
save_csv("write-comparison-summary.csv", summary)

print("\n=== FINAL SUMMARY ===")

for row in summary:
    print()

    for key, value in row.items():
        print(f"{key}: {value}")

session.close()