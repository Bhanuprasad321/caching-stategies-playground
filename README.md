# Caching Strategies Playground

A backend engineering playground for implementing, benchmarking, and understanding caching strategies with **FastAPI, Redis, and SQLite**. It explores the trade-offs between response latency, database load, cache memory consumption, consistency, and write durability through reproducible experiments.

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![Redis 7](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

## Benchmark highlights

| Result | Observed improvement |
| --- | ---: |
| Average read latency with Cache-Aside | **86.02% lower** |
| Sequential read throughput with Cache-Aside | **7.14x** |
| Database reads avoided across 1,000 requests | **905 (90.5%)** |
| Combined PUT + GET latency with Write-Through | **44.05% lower** |
| Product-cache memory with Write-Around | **80.48% lower** |
| PUT response latency with Write-Behind | **~95.68% lower** |

These results come from controlled local experiments with a simulated 150 ms database delay. Each improvement is relative to its experiment's baseline, not a universal performance guarantee. Write-Behind response latency excludes deferred database persistence.

## Contents

- [Architecture](#architecture)
- [Caching strategies](#caching-strategies)
- [Getting started](#getting-started)
- [API reference](#api-reference)
- [Experimental results](#experimental-results)
- [Failure and consistency experiments](#failure-and-consistency-experiments)
- [Reproducing the benchmarks](#reproducing-the-benchmarks)
- [Project structure](#project-structure)
- [Limitations and future work](#limitations-and-future-work)

## Architecture

```mermaid
flowchart TD
    C[HTTP Client / Swagger UI] --> A[FastAPI REST API]
    A --> S[Strategy Dispatcher]
    S --> R[(Redis Cache)]
    S --> D[(SQLite Database)]
    S -->|Write-Behind| B[In-memory Pending Updates]
    B --> W[Background Flush Worker]
    W -->|Batch transaction| D
    D --- V[Persistent Docker Volume]
    S -->|Hit / miss counters| R
```

The API exposes a fixed catalog of 100 products. Each request selects a caching strategy through a query parameter. Redis stores JSON-serialized product values and strategy-specific hit/miss counters. SQLite persists product data. Write-Behind uses a synchronized in-memory dictionary to coalesce repeated updates and a background thread to periodically persist the latest values in one transaction.

The `none` read strategy bypasses Redis and provides a baseline for measuring caching overhead and benefits.

### Default configuration

| Parameter | Value |
| --- | --- |
| Python | 3.11 |
| Redis image | `redis:7-alpine` |
| Catalog size | 100 products |
| Simulated database delay | 150 ms per operation or batch |
| Product cache TTL | 60 seconds |
| Write-Behind flush interval | 30 seconds |
| Cache key format | `playground:product:{id}` |
| API port | 8000 |
| Redis port | 6379 |
| Application processes | One |

## Caching strategies

| Strategy | Read behavior | Write behavior | Main trade-off |
| --- | --- | --- | --- |
| No Cache (`none`) | Read SQLite directly | Not exposed for PUT | No cache overhead, repeated database reads |
| Cache-Aside (`cache_aside`) | Check Redis; load and cache on miss | Update SQLite, invalidate Redis | Lazy loading; first read after write misses |
| Write-Through (`write_through`) | Cache-Aside read path | Update SQLite, then update Redis synchronously | Faster subsequent reads; additional cache population |
| Write-Around (`write_around`) | Cache-Aside read path | Update SQLite, invalidate Redis without repopulating | Avoids caching products that are never read |
| Write-Behind (`write_behind`) | Cache-first with pending-update recovery | Update Redis, buffer the latest value, persist later | Low acknowledgement latency; eventual consistency and potential write loss |

Cache-Aside and Write-Around are complementary patterns: Cache-Aside describes the application-managed read path, while Write-Around describes bypassing cache population on writes. In this implementation, they share the same underlying read and write behavior, with separate statistics. They are not presented as two independent performance optimizations.

### Write-Behind internals

- A dictionary keyed by product ID retains the latest pending update for each product (write coalescing).
- A mutex coordinates request-handling threads and the background worker.
- The worker periodically persists buffered updates using a batch SQLite transaction.
- Pending updates are cleared only after a successful commit; failed periodic flushes can be retried.
- Reads can recover pending values if their Redis entries expire before persistence.
- Graceful shutdown attempts a final flush; abrupt termination can discard pending writes.

## Getting started

### Run with Docker (recommended)

Prerequisites: Git, Docker Desktop or Docker Engine, and Docker Compose v2.

Clone this repository using the URL from GitHub's **Code** menu and open the repository root in your terminal.

```bash
docker compose up --build -d
docker compose ps
```

Once the API is ready, open:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>

View application logs:

```bash
docker compose logs -f api
```

Stop the application:

```bash
docker compose down
```

SQLite data is stored in the `sqlite-data` named volume. Removing and recreating containers preserves that database. **Do not use `docker compose down -v` unless you intend to delete the volume and reset the persisted catalog.** Redis health is checked before the API starts. Both published ports bind to localhost.

### Run locally for development

Python 3.11 is required for the documented local setup. Stop the containerized API before starting local Uvicorn, because both use port 8000.

```bash
docker compose down
docker compose up -d redis
python -m venv .venv
```

Activate the virtual environment using the command for your shell:

```cmd
.venv\Scripts\activate.bat
```

PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install dependencies and start the API:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app
```

Local Python uses a separate `products.db` file in the repository root, while Docker uses `/data/products.db`. Clear stale product-cache entries when switching between these database environments. Avoid running both API environments against the same Redis keys.

### Environment variables

| Variable | Local default | Docker Compose value |
| --- | --- | --- |
| `REDIS_HOST` | `127.0.0.1` | `redis` |
| `REDIS_PORT` | `6379` | `6379` |
| `DB_PATH` | `<repository>/products.db` | `/data/products.db` |

## API reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/products/{product_id}` | Retrieve a product using the selected strategy |
| PUT | `/products/{product_id}` | Update a product using the selected caching strategy |
| GET | `/stats` | Retrieve cumulative hits, misses, and hit ratio for a strategy |

Supported product IDs: `1`–`100`. Default strategy: `cache_aside`. The `none` option is available only on GET product requests. PUT and statistics accept the four caching strategies.

### Read a product

Open these URLs in a browser or use Swagger:

```text
GET /products/1?strategy=none
GET /products/1?strategy=cache_aside
```

Example response (fresh catalog):

```json
{
  "id": 1,
  "name": "Product 1",
  "price": 100
}
```

### Update a product

In Swagger UI, select `PUT /products/{product_id}`, set `product_id` to `1` and `strategy` to `write_through`, and submit:

```json
{
  "name": "Laptop",
  "price": 45000
}
```

The same request can be tested from a terminal (with project dependencies installed):

```bash
python -c "import requests; r=requests.put('http://127.0.0.1:8000/products/1', params={'strategy':'write_through'}, json={'name':'Laptop','price':45000}, timeout=10); r.raise_for_status(); print(r.json())"
```

### Inspect cache statistics

```text
GET /stats?strategy=cache_aside
```

Example response (illustrative counters):

```json
{
  "strategy": "cache_aside",
  "hits": 9,
  "misses": 1,
  "total_requests": 10,
  "hit_ratio_percent": 90.0
}
```

Statistics are cumulative in Redis. Benchmark scripts calculate differences between counters before and after each run to isolate the experiment.

## Experimental results

All reported measurements were collected during the local development setup (FastAPI on the host, Redis in Docker), before containerizing the API. HTTP latency includes application and transport overhead. Database read counts are inferred from cache misses and implementation behavior, not separately instrumented database counters.

### 1. Read-heavy workload: No Cache vs Cache-Aside

**Workload:** 1,000 sequential GET requests per configuration, using an identical seeded 80/20 request sequence (`seed = 42`). Of the requests, 800 target 20 hot products and 200 target the remaining 80 products. The generated sequence accesses 95 distinct products. Cache-Aside begins with an empty product cache.

| Metric | No Cache | Cache-Aside |
| --- | ---: | ---: |
| Mean latency | 155.754 ms | **21.770 ms** |
| P50 (median) | 155.689 ms | **7.083 ms** |
| P95 | **156.180 ms** | 160.407 ms |
| P99 | **156.577 ms** | 161.234 ms |
| Sequential throughput | 6.419 req/s | **45.862 req/s** |
| Total duration | 155.789 s | **21.804 s** |
| Cache hits | N/A | 905 |
| Cache misses | N/A | 95 |
| Hit ratio | N/A | 90.5% |
| Database reads | 1,000 | **95** |

![Mean and percentile read latency](benchmarks/graphs/01-read-latency.png)

| Throughput | Database reads |
| --- | --- |
| ![Sequential throughput](benchmarks/graphs/02-throughput.png) | ![Database reads](benchmarks/graphs/03-database-reads.png) |

Cache-Aside reduced average latency by **86.02%**, median latency by **95.45%**, and database reads by **90.5%**. All 95 distinct products incurred one initial cache miss; the remaining 905 requests were hits. The cached run finished before the 60-second TTL could expire.

P95 and P99 latency were slightly worse with caching. The 9.5% miss rate places these percentiles in the slower part of the distribution. On a miss, Redis lookup, database retrieval, cache population and statistics tracking add work compared with the direct database path.

<details>
<summary>View the cumulative latency distribution (ECDF)</summary>

![Cumulative latency distribution](benchmarks/graphs/04-latency-distribution.png)

The curve shows a large group of fast cache-hit responses and a smaller group of slower cache-miss responses. The average alone hides this separation.

</details>

[Raw request measurements](benchmarks/full-benchmark-results.csv) · [Summary CSV](benchmarks/full-benchmark-summary.csv)

### 2. Read-after-write: Cache-Aside vs Write-Through

**Workload:** 20 PUT–GET pairs per strategy for the same product. Each write is immediately followed by a read of that product.

| Metric | Cache-Aside | Write-Through |
| --- | ---: | ---: |
| Average PUT latency | **165.615 ms** | 171.522 ms |
| Average GET latency | 164.607 ms | **13.248 ms** |
| Combined latency | 330.222 ms | **184.770 ms** |
| Cache hit ratio | 0% | 100% |

![Read-after-write latency comparison](benchmarks/graphs/05-read-after-write.png)

Write-Through reduced combined latency by **44.05%** despite slightly higher measured PUT latency. Updating Redis during PUT eliminated the subsequent database read in this workload. Cache-Aside invalidates the cache on each write, so every following GET was a miss.

[Summary CSV](benchmarks/write-comparison-summary.csv)

### 3. Cache pollution: Write-Through vs Write-Around

**Workload:** Update 100 distinct products, then read only 20 of them. Each strategy begins with an empty product cache.

| Metric | Write-Through | Write-Around |
| --- | ---: | ---: |
| Cached products after writes | 100 | **0** |
| Cached products after reads | 100 | **20** |
| Unrequested products still cached | 80 | **0** |
| Product-cache memory after writes | 11,928 bytes | **0 bytes** |
| Product-cache memory after reads | 11,928 bytes | **2,328 bytes** |

| Cache population | Product-cache memory |
| --- | --- |
| ![Cache population](benchmarks/graphs/06-cache-pollution.png) | ![Redis product-cache memory](benchmarks/graphs/07-cache-memory.png) |

Write-Around avoided 80 unrequested cache entries and used **80.48% less measured product-cache memory** after reads. This illustrates why eager cache population can be wasteful in a write-heavy workload with infrequent subsequent reads. Memory figures sum Redis `MEMORY USAGE` estimates for product keys; they do not measure total Redis server memory. No eviction-pressure experiment was conducted.

[Summary CSV](benchmarks/cache-pollution-summary.csv)

### 4. Asynchronous writes: Write-Through vs Write-Behind

**Workload:** 20 PUT requests per strategy across five products, with each product updated four times.

| Metric | Write-Through | Write-Behind |
| --- | ---: | ---: |
| Average PUT response latency | 164.90 ms | **7.12 ms** |
| Database persistence | Before acknowledgement | Deferred |

![Write-Behind PUT response latency](benchmarks/graphs/08-write-behind.png)

Write-Behind reduced average PUT response latency by approximately **95.68%**, or **23.16x** speedup in acknowledgement latency (calculated from the rounded graph values). It does not imply that durable database commits became 23.16x faster.

With all 20 writes inside one flush interval, coalescing can reduce 20 individual row updates to five, and batching can reduce 20 database transactions to one. These are conditional counts derived from the design; consult the server's `FLUSHED` log to confirm the actual batch boundaries in a run.

[Summary CSV](benchmarks/write-behind-summary.csv) · [Raw request measurements](benchmarks/write-behind-results.csv)

## Failure and consistency experiments

### Stale data and invalidation

An out-of-band SQLite update can leave an older product value in Redis. Reading through Cache-Aside may return that older value until the cache key expires or is invalidated. The experiment demonstrates how delete-on-write invalidation and TTL-based expiration restore fresh reads in the controlled sequential workload. Neither mechanism alone guarantees strong consistency under concurrent writes and cache failures.

### Eventual consistency and abrupt termination

Write-Behind deliberately acknowledges updates before SQLite commits them. The crash experiment initializes a persisted price, updates it through Write-Behind, and terminates the API process before the pending update is flushed. Redis can temporarily retain the new value, but removing the cached entry and restarting the API exposes the older persisted price. This demonstrates the risk of losing an acknowledged write when the in-memory buffer is not durable.

A graceful shutdown is different: it attempts to flush pending updates before exit. The crash experiment uses an abrupt termination of the local test API process, not a normal shutdown.

[Crash experiment log](benchmarks/write-behind-crash.txt)

## Reproducing the benchmarks

Use a disposable development catalog: the write experiments intentionally modify product values, clear cached product keys, and may reset database prices. Do not run them against important data. Stop other requests and ensure no pending Write-Behind updates remain before switching write strategies.

For all experiments, use the **local development setup** described above. In particular, `cache_pollution.py` and `write_behind_benchmark.py` directly inspect or modify the local SQLite file; running them unchanged against the Dockerized API would measure a different database. Use a single API process and the default TTL and flush interval. Restart the API immediately before the Write-Behind benchmark to align the request burst with the flush interval.

From the repository root in an activated virtual environment:

```bash
python benchmarks/compare_writes.py
python benchmarks/cache_pollution.py
python -u benchmarks/write_behind_benchmark.py
python -u benchmarks/full_benchmark.py
```

Each script records CSV output under `benchmarks/`. In the full benchmark, the uncached run intentionally incurs 1,000 simulated database delays, so it is substantially slower than the cached run.

To regenerate graphs from the saved CSV files, with or without running the API:

```bash
python -m pip install -r requirements-graphs.txt
python benchmarks/generate_graphs.py
```

The generated PNGs are written to `benchmarks/graphs/`. Existing benchmark CSVs and figures may be overwritten when rerunning experiments.

## Project structure

```text
caching-strategies-playground/
├── app/
│   ├── __init__.py
│   ├── main.py                   # FastAPI routes and worker lifecycle
│   ├── db.py                     # SQLite operations and batch transactions
│   ├── cache.py                  # Redis operations, TTL and statistics
│   └── strategies/
│       ├── __init__.py
│       ├── cache_aside.py
│       ├── write_through.py
│       ├── write_around.py
│       └── write_behind.py
├── benchmarks/
│   ├── compare_writes.py
│   ├── cache_pollution.py
│   ├── write_behind_benchmark.py
│   ├── full_benchmark.py
│   ├── generate_graphs.py
│   ├── graphs/                   # Generated visualizations
│   └── ...                       # CSV results, logs and findings
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .gitignore
├── requirements.txt
├── requirements-graphs.txt
└── README.md
```

## Limitations and future work

This is an educational system design and benchmarking project, not a production-ready caching service.

- The database delay is intentionally simulated, and batch operations incur one artificial delay per transaction. The measured speedups depend heavily on this configuration.
- Benchmarks use sequential requests, a small catalog and a single application process. Reported throughput is single-client throughput, not maximum server capacity. Repeated trials and concurrent load testing would improve statistical confidence.
- SQLite and Redis updates are not atomic across systems. Cache invalidation races and Redis outages can lead to inconsistencies or failed requests.
- Write-Behind uses an in-memory buffer and holds a lock during flushes. It is not safe for multiple application processes sharing the same pending-write workload, and acknowledged updates can be lost on crashes.
- Strategy implementations share product-cache keys; mixing write strategies while deferred updates remain pending is unsupported.
- No authentication, distributed coordination, durable write queue, or production-grade cache failure recovery is implemented.

Potential extensions include durable pending-write storage and recovery, versioned updates, cache stampede protection, Redis eviction-policy experiments under memory limits, concurrent benchmarking, and independent database instrumentation.

## Key takeaway

Caching is not simply a way to make requests faster. Choosing when to populate, invalidate, or persist data changes memory usage, tail latency, consistency, and durability. The best policy depends on the application's workload and correctness requirements.
