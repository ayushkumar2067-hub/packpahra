"""Query registry metadata and OSV without following package-supplied URLs."""

import os, json, hashlib, re
from datetime import datetime, timezone
from pathlib import Path
import httpx
from rapidfuzz.distance import Levenshtein
from .static_scan import scan, LIMIT
from .diff import diff

popular = Path("/data/popular_npm.txt").read_text().splitlines()
hallucinated = Path("/data/hallucinated_names.txt").read_text().splitlines()
ages = json.loads(Path("/data/fixture_ages.json").read_text())
registry = os.environ["UPSTREAM_REGISTRY"].rstrip("/")
client = httpx.Client(timeout=12, trust_env=False)
VERSION = r"^[0-9]+\.[0-9]+\.[0-9]+([-+][a-zA-Z0-9.+-]+)?$"


def fetch(url):
    data = bytearray()
    with client.stream("GET", url) as res:
        res.raise_for_status()
        for chunk in res.iter_bytes():
            data.extend(chunk)
            if len(data) > LIMIT:
                raise ValueError("download too large")
    return bytes(data)


def tarball(n, v):
    if not re.fullmatch(VERSION, v):
        raise ValueError("bad version")
    return fetch(f"{registry}/{n}/-/{n.split('/')[-1]}-{v}.tgz")


def osv(n, v):
    if (
        os.getenv("OSV_ENABLED") != "true"
        or n.startswith("pp-demo-")
        or n in hallucinated
    ):
        return False, "skipped"
    try:
        res = client.post(
            "https://api.osv.dev/v1/query",
            json={"package": {"name": n, "ecosystem": "npm"}, "version": v},
            timeout=3,
        )
        res.raise_for_status()
        return any(
            x["id"].startswith("MAL-") for x in res.json().get("vulns", [])
        ), "checked"
    except (httpx.HTTPError, ValueError, KeyError):
        return False, "osv_unavailable"


def analyze(n, v, blob):
    doc = json.loads(fetch(registry + "/" + n.replace("/", "%2f")))
    versions = doc["versions"]
    current = versions[v]
    times = doc.get("time", {})
    order = sorted(versions, key=lambda k: times.get(k, ""))
    i = order.index(v)
    prev = order[i - 1] if i else None
    age = ages.get(hashlib.sha256(blob).hexdigest())
    if age is None and times.get(v):
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(times[v])).days

    def owners(item):
        return sorted(
            m["name"] for m in item.get("maintainers", doc.get("maintainers", []))
        )

    now = scan(blob, n, v)
    old = scan(tarball(n, prev), n, prev) if prev else None
    malicious, status = osv(n, v)
    distance = min(Levenshtein.distance(n, s) for s in popular)
    return dict(
        **now,
        **diff(now, old),
        previous_version=prev,
        age_days=age,
        maintainers=len(owners(current)),
        total_versions=len(versions),
        maintainer_changed=bool(prev and owners(current) != owners(versions[prev])),
        distance=distance,
        typosquat=0 < distance <= 2,
        hallucinated_name=n in hallucinated,
        osv_malicious=malicious,
        osv_status=status,
    )
