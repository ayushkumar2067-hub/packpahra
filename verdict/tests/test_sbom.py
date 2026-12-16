"""Check inventory completeness, identity and hash binding."""

import base64, pytest
from cli.sbom import build


def test_inventory():
    sri = "sha512-" + base64.b64encode(bytes(64)).decode()
    lock = {
        "lockfileVersion": 3,
        "packages": {
            "": {},
            "node_modules/@org/test": {"version": "1.0.0", "integrity": sri},
            "node_modules/other": {"version": "2.0.0"},
        },
    }
    v = dict(
        action="allow",
        tarball_sha512="00" * 64,
        tarball_sha256="00" * 32,
        verdict_id="id",
        sandbox={"status": "completed"},
    )
    a, b = build(lock, lambda n, ver: v)["components"]
    assert a["purl"] == "pkg:npm/%40org/test@1.0.0"
    assert a["properties"][0]["value"] == "allow"
    assert b["properties"][0]["value"] == "missing-integrity"
    v["tarball_sha512"] = "ab" * 64
    assert (
        build(lock, lambda n, ver: v)["components"][0]["properties"][0]["value"]
        == "integrity-mismatch"
    )
    assert (
        build(lock, lambda n, ver: None)["components"][0]["properties"][0]["value"]
        == "unassessed"
    )


def test_old_lock():
    with pytest.raises(ValueError):
        build({"lockfileVersion": 1}, None)
