"""Build CycloneDX from a local npm lockfile. Never send lockfile names upstream."""

import base64, json, re, uuid
from datetime import datetime, timezone
from urllib.parse import quote


def components(lock, lookup):
    seen = set()
    for path, item in lock.get("packages", {}).items():
        if not path or item.get("link"):
            continue
        name = item.get("name") or path.split("node_modules/")[-1]
        version = item.get("version", "")
        if not name or not version:
            raise ValueError(f"Missing package name or version at {path}")
        purl = f"pkg:npm/{quote(name, safe='/')}@{quote(version, safe='')}"
        sri = item.get("integrity", "")
        if (purl, sri) in seen:
            continue
        seen.add((purl, sri))
        ref = str(uuid.uuid5(uuid.NAMESPACE_URL, purl + " " + sri))
        comp = {
            "type": "library",
            "name": name.split("/")[-1],
            "version": version,
            "purl": purl,
            "bom-ref": ref,
        }
        if name.startswith("@"):
            comp["group"] = name.split("/")[0]
        hashes = {}
        ambiguous = False
        for token in sri.split():
            algo, _, encoded = token.partition("-")
            if algo in ("sha512", "sha256"):
                raw = base64.b64decode(encoded, validate=True)
                if len(raw) * 8 != int(algo[3:]):
                    raise ValueError("Invalid integrity length")
                if algo in hashes and hashes[algo] != raw.hex():
                    ambiguous = True
                hashes[algo] = raw.hex()
        if ambiguous:
            hashes.clear()
        if hashes:
            comp["hashes"] = [
                {"alg": "SHA-" + k[3:], "content": v} for k, v in hashes.items()
            ]
        verdict = lookup(name, version)
        props = {"status": "unassessed"}
        if verdict:
            if ambiguous:
                props["status"] = "ambiguous-integrity"
            elif not hashes:
                props["status"] = "missing-integrity"
            elif any(verdict.get("tarball_" + k) != v for k, v in hashes.items()):
                props["status"] = "integrity-mismatch"
            else:
                props = dict(
                    status=verdict["action"],
                    verdict_id=verdict["verdict_id"],
                    sha256=verdict["tarball_sha256"],
                    sandbox=verdict["sandbox"]["status"],
                )
                if verdict.get("crypto_indicators"):
                    props["crypto_indicators"] = ",".join(verdict["crypto_indicators"])
        comp["properties"] = [
            dict(name="packpahra:" + k, value=v) for k, v in props.items()
        ]
        yield comp


def build(lock, lookup):
    if not isinstance(lock.get("packages"), dict) or lock.get(
        "lockfileVersion"
    ) not in (2, 3):
        raise ValueError("Expected npm package-lock v2 or v3")
    return dict(
        bomFormat="CycloneDX",
        specVersion="1.6",
        serialNumber="urn:uuid:" + str(uuid.uuid4()),
        version=1,
        metadata={"timestamp": datetime.now(timezone.utc).isoformat()},
        components=list(components(lock, lookup)),
    )
