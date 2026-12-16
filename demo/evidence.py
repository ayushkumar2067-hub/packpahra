"""Replay local checks and record compact, verifiable evidence for the walkthrough."""

import json, httpx

c = httpx.Client(base_url="http://127.0.0.1:8000/v1/", timeout=30)
rows = c.get("verdicts?limit=200").json()
proofs = []
for name, v, status in [
    ("lodash", "4.18.1", "allow"),
    ("pp-demo-tokengrab", "1.0.0", "block"),
    ("pp-demo-mailer", "1.0.15", "allow"),
    ("pp-demo-mailer", "1.0.16", "quarantine"),
    ("react-form-guard-pro", "0.0.1", "block"),
    ("pp-demo-trace", "1.0.0", "allow"),
    ("pp-demo-failure", "1.0.0", "quarantine"),
]:
    doc = next(
        (
            r
            for r in rows
            if (r["ecosystem"], r["name"], r["version"]) == ("npm", name, v)
        ),
        None,
    )
    if doc is None:
        raise SystemExit(
            f"No recent npm decision for {name}@{v}. Run the README optional extended demo first."
        )
    if doc["action"] != status or doc["sandbox"]["status"] == "pending":
        raise SystemExit(
            f"Latest npm decision for {name}@{v} is {doc['action']} ({doc['sandbox']['status']}). Expected a final {status}."
        )
    proof = c.post("verify", json=doc).json()
    assert proof["ed25519"] and proof["ml_dsa_65"] and proof["chain_ok"]
    proofs.append(
        dict(
            package=name + "@" + v,
            action=status,
            score=round(doc["risk_score"], 4),
            reasons=doc["reasons"],
            sandbox=doc["sandbox"],
            id=doc["verdict_id"],
            proof=proof,
        )
    )
tamper = c.post("verify", json=dict(doc, version="edited")).json()
assert not any(tamper.values())
print(
    json.dumps(
        dict(verdicts=proofs, edited_copy=tamper, audit=c.get("audit/root").json()),
        indent=2,
    )
)
