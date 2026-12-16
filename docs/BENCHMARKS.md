# Local measurements

16 December 2026. macOS 26.0.1, arm64, Docker Desktop. The benchmark targets the verdict API within Compose. It excludes npm client work, gateway downloads and package extraction on the client.

| Experiment | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| 100 sequential warm requests, initial build | 1.79 ms | 3.58 ms | 5.01 ms |
| 50 virtual users for 30 s, initial build | 69.34 ms | 123.46 ms | 164.36 ms |
| 20 sequential cold decisions, initial build | 707 ms | 1546 ms | — |

The initial warm test missed the 50 ms p95 goal. k6 measured 480.82 requests/s with zero HTTP failures. 40 of 18,154 iterations failed the cached-allow assertion during a burst of duplicate assessments. The API was downloading and hashing the same archive per request. The cold run recorded 20 HTTP 200 cache misses and met the 3 s p95 goal. These exact packages are listed in bench/cold.py.

## Reproduce

Run on an active stack after seeding. For a cold run, wait for previous decisions to expire. The cold script only reports aggregate times for 20 misses. Verdaccio may already have cached registry content.

```sh
docker compose exec -T verdict python - < bench/warm.py
docker compose -f docker-compose.yml -f tools.yml run --rm k6 run --quiet /bench/verdict_load.js
docker compose exec -T verdict python - < bench/cold.py
```

## Repeat after request coalescing

50 virtual users requested the same warm lodash version for 30 seconds. All 165,088 cached-allow checks passed. k6 recorded 5,499.30 requests/s, median 8.51 ms, p95 12.25 ms and p99 22.18 ms. This meets the 50 ms target for repeated requests to one release. The API now reuses the signed response for one second and serializes identical misses. The result does not measure a diverse workload, Redis-only latency or npm install time.

## Earlier submission build

With the queue, sandbox and revised model installed, the same 50-user, 30-second warm API workload passed 161,278 of 161,278 checks. k6 measured 5,373.39 requests/s, p50 8.61 ms, p95 13.28 ms and p99 22.96 ms with no HTTP failures. A repeated allowed release does not invoke the sandbox. Cold measurements above are from the earlier build.

## After the advisory policy review

With 50 virtual users checking a cached `lodash@4.18.1` verdict for 30 seconds, all 162,478 checks passed with zero HTTP failures. k6 measured 5,410.56 requests/s, p50 8.59 ms, p95 12.78 ms and p99 23.45 ms. This measures one warm API path. Cold scans and sandbox jobs run separately.

## After adding PyPI and the suggestion monitor

With 50 virtual users for 30 seconds, 157,331 of 157,331 cached npm checks passed. Including the setup request, k6 measured 157,332 HTTP requests, zero failures, 5,243.27 requests/s, median 8.82 ms, p95 14.05 ms and p99 23.98 ms. This is the same repeated npm release workload. The Python wheel path performs fresh registry requests and is outside this latency measurement.

## Final Round 2 check

On 16 December 2026, 50 virtual users repeatedly checked the cached verdict for `lodash@4.18.1` for 30 seconds. All 154,668 cached-allow checks passed. Including setup, k6 recorded 154,669 requests and zero HTTP failures. Throughput was 5,148.05 requests/s. The median was 8.84 ms, p95 was 15.75 ms and p99 was 25.42 ms.

The [validation log](validation.txt) includes the k6 output. This run measures the cached npm verdict API only. Live wheel downloads depend on upstream bandwidth and can take several minutes.
