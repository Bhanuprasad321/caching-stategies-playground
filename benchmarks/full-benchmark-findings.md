# 1,000-Request Caching Benchmark

## Experimental Setup

- 100 available products
- 1,000 sequential GET requests per configuration
- 95 unique products accessed
- 80% of requests directed toward 20 hot products
- 20% of requests directed toward 80 cold products
- Reproducible workload using random seed 42
- Simulated database latency: 150 ms
- Redis TTL: 60 seconds
- Initially empty cache

## Results

| Metric | No Cache | Cache-Aside |
|---|---:|---:|
| Mean latency (ms) | 155.754 | 21.770 |
| P50 latency (ms) | 155.689 | 7.083 |
| P95 latency (ms) | 156.180 | 160.407 |
| P99 latency (ms) | 156.577 | 161.234 |
| Minimum latency (ms) | 154.802 | 6.167 |
| Maximum latency (ms) | 203.670 | 166.405 |
| Duration (s) | 155.789 | 21.804 |
| Throughput (RPS) | 6.419 | 45.862 |
| Cache hits | N/A | 905 |
| Cache misses | N/A | 95 |
| Cache hit ratio | N/A | 90.5% |
| Database reads | 1000 | 95 |

## Key Findings

- 86.02% reduction in average response latency.
- Approximately 7.14x improvement in sequential throughput.
- 95.45% reduction in median latency.
- 90.5% reduction in database reads.
- 133.985 seconds saved across 1,000 requests.
- P95 and P99 latency slightly increased, consistent with additional cache-miss overhead.

## Conclusion

Cache-Aside significantly improves average response latency and reduces database load for a read-heavy workload with repeated product accesses. However, cache misses can introduce additional latency compared with direct database access.

## Limitations

The experiment uses simulated database latency, sequential requests, a single application instance and a small dataset. Throughput does not represent maximum concurrent server capacity. Database read counts are inferred from application behavior and cache statistics.