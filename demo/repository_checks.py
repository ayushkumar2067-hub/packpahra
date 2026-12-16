"""Cross-check tagged GitHub manifests against the local npm gateway. No installation."""

import argparse
from datetime import datetime, timezone
import hashlib, json, sys
import httpx

# Repository, release tag, Git blob SHA of package.json, expected decision at review.
CASES = [
    ["chalk/chalk", "v5.4.1", "23b4ce33dc6677d5a21c9f7e76ab3803d1402344", "allow"],
    [
        "sindresorhus/escape-string-regexp",
        "v5.0.0",
        "9390a6bd22f04aa58ca46e7bca09a7e47f49f179",
        "allow",
    ],
    [
        "sindresorhus/p-limit",
        "v6.2.0",
        "0f90bcb4e46d5aafd84f7fff3ef4b8ee9defb3a1",
        "allow",
    ],
    ["vercel/ms", "2.1.3", "49971890df8e2b9a4a5f4909fbd6678b862d8a50", "allow"],
    ["uuidjs/uuid", "v11.1.1", "d0af3f8595ce70be126bd42434f55da07fc36205", "allow"],
    ["tj/commander.js", "v12.1.0", "668e31179dd750ebd9b98279497b2ab1cdb2d994", "allow"],
    [
        "lodash/lodash",
        "4.17.20",
        "3671d5266448a92427f278b1f9f5df4657df5468",
        "quarantine",
    ],
    [
        "minimistjs/minimist",
        "v1.2.5",
        "c091d41375f9aa3eae87016f11dea7f53786365b",
        "block",
    ],
    [
        "minimistjs/minimist",
        "v1.2.8",
        "c10a3344411197a716883caad07f0319f5d69b89",
        "allow",
    ],
    [
        "lodash/lodash",
        "4.17.21",
        "83080d4381ebe92e1a6ac5d254dd3fb5bc6fd452",
        "quarantine",
    ],
    ["lodash/lodash", "4.18.1", "bd63a6e4f9c93994d2df936efd07e8766fe16896", "allow"],
]


def run(client, repo, tag, blob, expected):
    src = f"https://raw.githubusercontent.com/{repo}/{tag}/package.json"
    raw = client.get(src).raise_for_status()
    digest = hashlib.sha1(
        f"blob {len(raw.content)}\0".encode() + raw.content
    ).hexdigest()
    assert digest == blob, "GitHub manifest changed"
    manifest = raw.json()
    n, v = manifest["name"], manifest["version"]
    assert v == tag.removeprefix("v")
    hooks = {"preinstall", "install", "postinstall"}
    assert not hooks.intersection(manifest.get("scripts", {}))
    api = "http://localhost:8000/v1/"
    features = (
        client.post(api + "features", json=dict(name=n, version=v))
        .raise_for_status()
        .json()
    )
    assert not features["has_install_script"] and not features["implicit_native_build"]
    assert features["osv_status"] == "checked"
    gateway = "http://gateway:8081/"
    meta = client.get(gateway + n).raise_for_status().json()
    path = f"{n}/-/{n}-{v}.tgz"
    assert meta["versions"][v]["dist"]["tarball"].endswith("/" + path)
    r = client.get(gateway + path)
    vid = r.headers["X-PackPahra-Verdict"]
    doc = client.get(api + "verdicts/" + vid).raise_for_status().json()
    assert (doc["name"], doc["version"]) == (n, v)
    assert doc["osv_status"] == "checked"
    proof = client.post(api + "verify", json=doc).raise_for_status().json()
    assert proof["ed25519"] and proof["ml_dsa_65"] and proof["chain_ok"]
    if doc["action"] == "allow":
        assert (
            r.status_code == 200
            and hashlib.sha256(r.content).hexdigest() == doc["tarball_sha256"]
        )
    else:
        assert r.status_code == 403 and r.json()["verdict_id"] == vid
    return dict(
        repo=repo,
        tag=tag,
        manifest_blob=blob,
        release=n + "@" + v,
        expected=expected,
        action=doc["action"],
        http=r.status_code,
        advisories=doc["advisories"],
        reasons=doc["reasons"],
        sha256=doc["tarball_sha256"],
        verdict_id=vid,
        proof=proof,
        match=doc["action"] == expected,
    )


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--screenshots", action="store_true", help="Check the three README releases")
cases = CASES
if parser.parse_args().screenshots:
    by_tag = {(case[0], case[1]): case for case in CASES}
    cases = [
        by_tag["lodash/lodash", "4.18.1"],
        by_tag["lodash/lodash", "4.17.21"],
        by_tag["minimistjs/minimist", "v1.2.5"],
    ]

with httpx.Client(timeout=60, trust_env=False) as client:
    results = []
    for case in cases:
        try:
            row = run(client, *case)
            print(
                row["release"],
                row["action"],
                row["http"],
                row["reasons"],
                file=sys.stderr,
            )
        except Exception as e:
            row = dict(repo=case[0], tag=case[1], error=repr(e), match=False)
            print(row, file=sys.stderr)
        results.append(row)
    print(
        json.dumps(
            dict(date=datetime.now(timezone.utc).isoformat(), results=results), indent=2
        )
    )
    if not all(row["match"] for row in results):
        sys.exit(1)
