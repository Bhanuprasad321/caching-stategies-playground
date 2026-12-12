import requests
import redis
import random
import time
import csv
import math

from statistics import mean, median
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"

TOTAL_REQUESTS = 1000
RANDOM_SEED = 42

OUTPUT_DIR = Path(__file__).resolve().parent

redis_client = redis.Redis(
    host="127.0.0.1",
    port=6379,
    decode_responses=True
)

session = requests.Session()

results = []
summary = []


def generate_workload():

    rng = random.Random(RANDOM_SEED)

    hot_requests = [
        rng.randint(1, 20)
        for _ in range(800)
    ]

    cold_requests = [
        rng.randint(21, 100)
        for _ in range(200)
    ]

    workload = hot_requests + cold_requests

    rng.shuffle(workload)

    return workload


def clear_cache():

    keys = list(redis_client.scan_iter(
        match="playground:product:*"
    ))

    if keys:
        redis_client.delete(*keys)


def percentile(values, p):

    ordered = sorted(values)

    index = math.ceil(
        (p / 100) * len(ordered)
    ) - 1

    return ordered[index]


def get_stats(strategy):

    response = session.get(
        f"{BASE_URL}/stats",
        params={"strategy": strategy},
        timeout=10
    )

    response.raise_for_status()

    return response.json()


def benchmark(strategy, workload):

    clear_cache()

    before = (
        get_stats(strategy)
        if strategy != "none"
        else None
    )

    latencies = []

    print(f"\n=== {strategy.upper()} ===")

    benchmark_start = time.perf_counter()

    for i, product_id in enumerate(workload, 1):

        start = time.perf_counter()

        response = session.get(
            f"{BASE_URL}/products/{product_id}",
            params={"strategy": strategy},
            timeout=10
        )

        latency = (
            time.perf_counter() - start
        ) * 1000

        response.raise_for_status()

        assert response.json()["id"] == product_id

        latencies.append(latency)

        results.append({
            "Strategy": strategy,
            "Request": i,
            "Product_ID": product_id,
            "Product_Type": (
                "hot" if product_id <= 20 else "cold"
            ),
            "Latency_ms": round(latency, 3)
        })

        if i % 100 == 0:
            print(
                f"Completed {i}/{TOTAL_REQUESTS} requests"
            )

    duration = time.perf_counter() - benchmark_start

    if strategy == "none":

        hits = 0
        misses = 0
        database_reads = len(workload)
        hit_ratio = "N/A"

    else:

        after = get_stats(strategy)

        hits = after["hits"] - before["hits"]
        misses = after["misses"] - before["misses"]

        database_reads = misses

        hit_ratio = round(
            hits / (hits + misses) * 100, 2
        )

    result = {
        "Strategy": strategy,
        "Requests": len(workload),
        "Mean_ms": round(mean(latencies), 3),
        "P50_ms": round(median(latencies), 3),
        "P95_ms": round(percentile(latencies, 95), 3),
        "P99_ms": round(percentile(latencies, 99), 3),
        "Minimum_ms": round(min(latencies), 3),
        "Maximum_ms": round(max(latencies), 3),
        "Duration_s": round(duration, 3),
        "Throughput_RPS": round(
            len(workload) / duration, 3
        ),
        "Hits": hits,
        "Misses": misses,
        "Hit_Ratio_Percent": hit_ratio,
        "Database_Reads": database_reads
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


workload = generate_workload()

print("Total requests:", len(workload))
print("Unique products:", len(set(workload)))
print("Hot requests:", sum(p <= 20 for p in workload))
print("Cold requests:", sum(p > 20 for p in workload))

benchmark("none", workload)
benchmark("cache_aside", workload)

save_csv("full-benchmark-results.csv", results)
save_csv("full-benchmark-summary.csv", summary)

print("\n=== FINAL SUMMARY ===")

for row in summary:

    print()

    for key, value in row.items():
        print(f"{key}: {value}")

session.close()