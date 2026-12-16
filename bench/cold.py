"""Time 20 distinct, exact releases without clearing any existing cache."""

import time, httpx

specs = "ms@2.1.3 debug@4.3.4 uuid@9.0.1 express@4.18.2 chalk@4.1.2 dotenv@16.4.5 commander@11.1.0 minimist@1.2.8 semver@7.6.3 react@18.2.0 axios@1.7.9 cors@2.8.5 cookie@0.6.0 glob@10.3.10 mime@3.0.0 ajv@8.12.0 async@3.2.5 nanoid@3.3.7 colors@1.4.0 lodash.debounce@4.0.8"
samples = []
with httpx.Client(timeout=60) as client:
    for spec in specs.split():
        n, v = spec.split("@")
        start = time.perf_counter()
        r = client.post(
            "http://localhost:8000/v1/verdicts", json=dict(name=n, version=v)
        )
        elapsed = time.perf_counter() - start
        print(
            spec, r.status_code, r.headers.get("X-Cache"), round(elapsed, 3), flush=True
        )
        if r.status_code == 200 and r.headers.get("X-Cache") == "MISS":
            samples.append(elapsed)
samples.sort()
if len(samples) == 20:
    print("p50", samples[9], "p95", samples[18])
