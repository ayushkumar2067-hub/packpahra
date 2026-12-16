"""Sequential in-network latency smoke test for a warm verdict."""

import httpx, time, statistics

with httpx.Client(timeout=60) as client:

    def ask():
        response = client.post(
            "http://localhost:8000/v1/verdicts",
            json=dict(name="lodash", version="4.17.21"),
        )
        response.raise_for_status()
        return response

    ask()
    samples = []
    for i in range(100):
        start = time.perf_counter()
        assert ask().headers["X-Cache"] == "HIT"
        samples.append((time.perf_counter() - start) * 1000)
    samples.sort()
    print("100 warm sequential requests, milliseconds")
    for p in [50, 95, 99]:
        print(f"p{p} {samples[p - 1]:.2f}")
