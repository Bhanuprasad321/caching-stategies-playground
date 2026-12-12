# Write-Through vs Cache-Aside

## Experimental Setup

- 20 PUT-GET pairs per strategy
- 80 measured HTTP requests
- SQLite with an artificial 150 ms delay
- Redis running inside Docker
- Persistent HTTP connections using Python Requests
- Product price validation after every update

## Results

| Metric | Cache-Aside | Write-Through |
|---|---:|---:|
| Average PUT latency | 165.615 ms | 171.522 ms |
| Average GET latency | 164.607 ms | 13.248 ms |
| Combined latency | 330.222 ms | 184.770 ms |
| Cache hit ratio | 0% | 100% |

## Key Findings

- 44.05% reduction in combined read-after-write latency.
- 91.95% reduction in GET latency.
- 1.79x combined speedup.
- 12.42x GET speedup.
- 3.57% increase in measured PUT latency.

## Conclusion

Write-Through performed better for the tested read-after-write workload because updated products were immediately available in Redis, eliminating subsequent database reads.

## Limitations

The experiment uses sequential requests, a single product, a small sample size and simulated database latency. Results should not be generalized to all production workloads.