"""Prove the pending and final decisions with both signatures and the hash chain."""

import httpx, time

client = httpx.Client(base_url="http://localhost:8000/v1/", timeout=30)
for name, expected, action in [
    ("pp-demo-trace", "completed", "allow"),
    ("pp-demo-failure", "failed", "quarantine"),
]:
    r = client.post("verdicts", json=dict(name=name, version="1.0.0"))
    r.raise_for_status()
    first = r.json()
    print(name, first["action"], first["sandbox"], first["risk_score"], flush=True)
    if first["sandbox"]["status"] == "pending":
        assert first["action"] == "quarantine"
        for _ in range(180):
            rows = client.get("verdicts").json()
            last = next(
                (v for v in rows if v.get("parent_verdict_id") == first["verdict_id"]),
                None,
            )
            if last:
                break
            time.sleep(0.5)
        assert last, "Sandbox did not return"
    else:
        last = first
        first = client.get("verdicts/" + last["parent_verdict_id"]).json()
    print(last["sandbox"], last["action"], flush=True)
    assert first["action"] == "quarantine" and first["sandbox"]["status"] == "pending"
    assert last["sandbox"]["status"] == expected and last["action"] == action
    assert last["sandbox"]["sb_exec_shell"]
    for v in (first, last):
        proof = client.post("verify", json=v).json()
        assert proof["chain_ok"] and proof["ed25519"] and proof["ml_dsa_65"]
