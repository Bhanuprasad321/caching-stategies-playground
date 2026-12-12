import csv
from pathlib import Path

import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent
GRAPH_DIR = BASE_DIR / "graphs"

GRAPH_DIR.mkdir(exist_ok=True)

plt.style.use("seaborn-v0_8-whitegrid")

COLORS = {
    "none": "#64748b",
    "cache_aside": "#2563eb",
    "write_through": "#0d9488",
    "write_around": "#d97706",
    "write_behind": "#9333ea"
}

LABELS = {
    "none": "No Cache",
    "cache_aside": "Cache-Aside",
    "write_through": "Write-Through",
    "write_around": "Write-Around",
    "write_behind": "Write-Behind"
}


def load_csv(filename):

    path = BASE_DIR / filename

    if not path.exists():
        print(f"Skipping missing file: {filename}")
        return []

    with open(path, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def save_graph(filename):

    plt.tight_layout()

    plt.savefig(
        GRAPH_DIR / filename,
        dpi=200,
        bbox_inches="tight"
    )

    plt.close()

    print(f"Generated: {filename}")


def bar_chart(rows, metrics, labels, title, ylabel, filename):

    if not rows:
        return

    plt.figure(figsize=(9, 5))

    x = list(range(len(metrics)))
    width = 0.8 / len(rows)

    for i, row in enumerate(rows):

        strategy = row["Strategy"]

        positions = [
            value + (i - (len(rows) - 1) / 2) * width
            for value in x
        ]

        values = [
            float(row[metric])
            for metric in metrics
        ]

        bars = plt.bar(
            positions,
            values,
            width=width,
            label=LABELS[strategy],
            color=COLORS[strategy]
        )

        plt.bar_label(
            bars,
            fmt="%.2f",
            padding=3,
            fontsize=9
        )

    plt.xticks(x, labels)
    plt.title(title, fontsize=15, fontweight="bold")
    plt.ylabel(ylabel)
    plt.ylim(bottom=0)
    plt.margins(y=0.2)
    plt.legend()

    save_graph(filename)


# Experiment 1: Full read benchmark

full = load_csv("full-benchmark-summary.csv")

bar_chart(
    full,
    ["Mean_ms", "P50_ms", "P95_ms", "P99_ms"],
    ["Mean", "P50", "P95", "P99"],
    "Read Latency: No Cache vs Cache-Aside",
    "Latency (ms)",
    "01-read-latency.png"
)

bar_chart(
    full,
    ["Throughput_RPS"],
    ["Throughput"],
    "Sequential Request Throughput",
    "Requests per second",
    "02-throughput.png"
)

bar_chart(
    full,
    ["Database_Reads"],
    ["Database Reads"],
    "Database Reads Across 1,000 Requests",
    "Number of database reads",
    "03-database-reads.png"
)


# Experiment 2: Latency distribution

raw = load_csv("full-benchmark-results.csv")

if raw:

    plt.figure(figsize=(9, 5))

    for strategy in ["none", "cache_aside"]:

        latencies = sorted([
            float(row["Latency_ms"])
            for row in raw
            if row["Strategy"] == strategy
        ])

        if not latencies:
            continue

        cumulative = [
            (i + 1) / len(latencies) * 100
            for i in range(len(latencies))
        ]

        plt.step(
            latencies,
            cumulative,
            where="post",
            label=LABELS[strategy],
            color=COLORS[strategy],
            linewidth=2
        )

    plt.title(
        "Cumulative Latency Distribution",
        fontsize=15,
        fontweight="bold"
    )

    plt.xlabel("Response latency (ms)")
    plt.ylabel("Requests completed within latency (%)")
    plt.ylim(0, 105)
    plt.legend()

    save_graph("04-latency-distribution.png")


# Experiment 3: Read-after-write

writes = load_csv("write-comparison-summary.csv")

bar_chart(
    writes,
    ["Average_PUT_ms", "Average_GET_ms", "Average_Total_ms"],
    ["PUT", "GET", "Combined"],
    "Cache-Aside vs Write-Through",
    "Average latency (ms)",
    "05-read-after-write.png"
)


# Experiment 4: Cache pollution

pollution = load_csv("cache-pollution-summary.csv")

bar_chart(
    pollution,
    ["Keys_After_Writes", "Keys_After_Reads"],
    ["After 100 Writes", "After 20 Reads"],
    "Write-Through vs Write-Around: Cache Population",
    "Number of cached products",
    "06-cache-pollution.png"
)

bar_chart(
    pollution,
    ["Memory_After_Writes_Bytes", "Memory_After_Reads_Bytes"],
    ["After Writes", "After Reads"],
    "Redis Product Cache Memory Usage",
    "Memory (bytes)",
    "07-cache-memory.png"
)


# Experiment 5: Write-Behind

behind = load_csv("write-behind-summary.csv")

bar_chart(
    behind,
    ["Average_PUT_ms"],
    ["PUT Latency"],
    "Write-Through vs Write-Behind",
    "Average response latency (ms)",
    "08-write-behind.png"
)

print("\nGraph generation completed.")
print(f"Graphs saved in: {GRAPH_DIR}")