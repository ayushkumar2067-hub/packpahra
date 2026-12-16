"""Check the local pip index and gateway without installing any Python packages."""

from hashlib import sha256
from html.parser import HTMLParser
import json, sys
from urllib.parse import urldefrag, unquote
import httpx


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.urls.append(dict(attrs)["href"])


cases = [
    ("idna", "3.10", "allow"),
    ("urllib3", "1.26.4", "quarantine"),
    ("django", "2.2.1", "block"),
]
results = []
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=90, trust_env=False) as c:
    for name, version, expected in cases:
        links = Links()
        links.feed(c.get(f"/simple/{name}/").raise_for_status().text)
        assert links.urls and all(
            url.startswith(f"/wheels/{name}/") for url in links.urls
        )
        url = next(
            url for url in links.urls if url.startswith(f"/wheels/{name}/{version}/")
        )
        path, digest = urldefrag(url)
        # A large wheel may still be streaming upstream while the gate checks it.
        response = c.get(path, timeout=420)
        if "X-PackPahra-Verdict" not in response.headers:
            raise SystemExit(
                f"No signed decision for {name} {version} (HTTP {response.status_code}). Check the verdict service and registry connectivity."
            )
        vid = response.headers["X-PackPahra-Verdict"]
        doc = c.get("/v1/verdicts/" + vid).raise_for_status().json()
        assert (doc["ecosystem"], doc["name"], doc["version"], doc["filename"]) == (
            "pypi",
            name,
            version,
            unquote(path.split("/")[-1]),
        )
        assert doc["osv_status"] == "checked" and doc["action"] == expected
        assert digest == "sha256=" + doc["tarball_sha256"]
        proof = c.post("/v1/verify", json=doc).raise_for_status().json()
        assert all(proof[k] is True for k in ("chain_ok", "ed25519", "ml_dsa_65"))
        if expected == "allow":
            assert (
                response.status_code == 200
                and sha256(response.content).hexdigest() == doc["tarball_sha256"]
            )
        else:
            assert response.status_code == 403 and response.json() == dict(
                action=expected, reasons=doc["reasons"], verdict_id=vid
            )
        print(name, version, expected, response.status_code, file=sys.stderr)
        results.append(
            dict(
                name=name,
                version=version,
                filename=doc["filename"],
                action=expected,
                http=response.status_code,
                sha256=doc["tarball_sha256"],
                created_at=doc["created_at"],
                proof=proof,
                verdict_id=vid,
                reasons=doc["reasons"],
            )
        )
    inventory = c.get("/v1/inventory").raise_for_status().json()
    assert all(
        any(item["purl"] == f"pkg:pypi/{n}@{v}" for item in inventory["components"])
        for n, v, _ in cases
    )
print(json.dumps(results, indent=2))
