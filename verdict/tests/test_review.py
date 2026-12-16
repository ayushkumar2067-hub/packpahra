"""Regression cases from the repository review."""

import base64
import httpx
import pytest
from fastapi import HTTPException, Response
from pydantic import ValidationError
from typer.testing import CliRunner
from cli.packpahra import app as cli
from cli.sbom import build
from app import main, intel
from app.diff import diff
from test_core import archive


@pytest.mark.parametrize(
    "version", ["1.0.0-01", "1.2.3+abc+xyz", "01.0.0", "1.0.0-beta..3"]
)
def test_bad_version(version):
    with pytest.raises(ValidationError):
        main.Request(name="x", version=version)


def test_scoped_release():
    assert main.Request(name="@scope/a", version="1.0.0-rc.1+build.2")


def test_advisories(monkeypatch):
    monkeypatch.setenv("OSV_ENABLED", "true")
    records = [
        dict(id="a", database_specific=dict(severity="critical")),
        dict(id="b", aliases=["MAL-test"]),
        dict(id="old", withdrawn="2020"),
    ]
    res = httpx.Response(
        200,
        json=dict(vulns=records),
        request=httpx.Request("POST", "https://example.invalid"),
    )
    monkeypatch.setattr(intel.client, "post", lambda *a, **kw: res)
    findings, status = intel.osv("pp-demo-untrusted", "1.0.0")
    assert status == "checked" and len(findings) == 2
    assert findings[0]["severity"] == "CRITICAL" and findings[1]["malicious"]


@pytest.mark.parametrize(
    "payload",
    [
        {"vulns": None},
        {"vulns": [{}]},
        {"next_page_token": "more"},
        {"error": "failed"},
    ],
)
def test_incomplete_osv(monkeypatch, payload):
    monkeypatch.setenv("OSV_ENABLED", "true")
    res = httpx.Response(
        200, json=payload, request=httpx.Request("POST", "https://example.invalid")
    )
    monkeypatch.setattr(intel.client, "post", lambda *a, **kw: res)
    assert intel.osv("test", "1.0.0") == ([], "osv_unavailable")


def test_cache_configuration(monkeypatch):
    monkeypatch.setenv("OSV_ENABLED", "true")
    old = main.cache_key("x", "1.0.0", "a")
    monkeypatch.setenv("OSV_ENABLED", "false")
    assert old != main.cache_key("x", "1.0.0", "a")


def test_cached_audit_reference(monkeypatch, tmp_path):
    from app.signer import Signer
    import json, uuid

    s = Signer(tmp_path / "k")
    monkeypatch.setattr(main.app.state, "signer", s, raising=False)
    monkeypatch.setattr(intel, "tarball", lambda n, v: b"data")
    req = main.Request(name="x", version="1.0.0")
    doc = s.sign(
        dict(
            name=req.name,
            version=req.version,
            action="allow",
            verdict_id=str(uuid.uuid4()),
            tarball_sha256=main.sha256(b"data").hexdigest(),
            policy_version=main.policy,
            model_version=main.revision,
        )
    )
    monkeypatch.setattr(main, "lookup", lambda _: dict(doc, audit={"index": 1}))
    monkeypatch.setattr(
        main.cache, "get", lambda _: json.dumps(dict(doc, audit={"index": 2}))
    )
    with pytest.raises(HTTPException) as e:
        main.assess(req, Response())
    assert e.value.status_code == 503


def test_bad_archive(monkeypatch):
    monkeypatch.setattr(intel, "fetch", lambda _: b'{"versions":{"1.0.0":{}}}')
    with pytest.raises(HTTPException) as e:
        main.analyze_release("x", "1.0.0", b"broken")
    assert e.value.status_code == 422


def test_manifest_root_and_native():
    from app.static_scan import scan

    with pytest.raises(ValueError):
        scan(archive("other/x.js"), "x", "1.0.0")
    assert scan(archive("package/binding.gyp"), "x", "1.0.0")["implicit_native_build"]


def test_script_diff():
    old = dict(
        hosts=[],
        email_addresses=[],
        secret_reads=[],
        scripts=dict(install="first\nlast"),
    )
    new = dict(old, scripts=dict(install="first\nnew\nlast"))
    assert diff(new, old)["lines_added_in_scripts"] == 1


def test_cli_bad_spec():
    r = CliRunner().invoke(cli, ["check", "npm", "lodash"])
    assert r.exit_code == 2 and "exact version" in r.output


def test_conflicting_sri():
    tokens = ["sha512-" + base64.b64encode(bytes([i]) * 64).decode() for i in (1, 0)]
    lock = {
        "lockfileVersion": 3,
        "packages": {
            "node_modules/x": {"version": "1.0.0", "integrity": " ".join(tokens)}
        },
    }
    doc = build(lock, lambda *args: {"tarball_sha512": "00" * 64})
    assert doc["components"][0]["properties"][0]["value"] == "ambiguous-integrity"


def test_missing_release(monkeypatch):
    from fastapi.testclient import TestClient

    def missing(*args):
        request = httpx.Request("GET", intel.registry + "/missing")
        httpx.Response(404, request=request).raise_for_status()

    monkeypatch.setattr(intel, "tarball", missing)
    r = TestClient(main.app).post(
        "/v1/verdicts", json=dict(name="missing", version="1.0.0")
    )
    assert r.status_code == 404


@pytest.mark.parametrize(
    "parent,trace,expected",
    [
        (None, None, "not_needed"),
        ("parent", {"status": "completed", "sb_exec_shell": True}, "trace_failed"),
        (
            "parent",
            {
                "status": "completed",
                "sb_exec_shell": True,
                "sb_secret_reads": False,
                "sb_connect_attempts": False,
            },
            "completed",
        ),
    ],
)
def test_trace_decisions(monkeypatch, tmp_path, parent, trace, expected):
    from app.signer import Signer

    monkeypatch.setattr(
        main.app.state, "signer", Signer(tmp_path / "key"), raising=False
    )
    monkeypatch.setattr(main, "score", lambda f: (0.65, []))
    monkeypatch.setattr(main.audit, "append", lambda doc, **kwargs: doc)

    def evaluate(url, json):
        inputs = json["input"]
        assert not inputs["sandbox_pending"]
        if parent:
            assert inputs["sb_failed"] == (expected == "trace_failed")
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"result": {"action": "quarantine", "reasons": ["midrange"]}},
        )

    monkeypatch.setattr(intel.client, "post", evaluate)
    f = dict(
        age_days=50,
        osv_malicious=False,
        osv_status="checked",
        advisories=[],
        implicit_native_build=False,
        hallucinated_name=False,
        install_script_network=False,
        install_script_reads_secrets=False,
        new_hosts=[],
        new_email_addresses=[],
        has_install_script=bool(parent),
        sha512="0" * 128,
        previous_version=None,
    )
    result = main.decide("x", "1.0.0", "0" * 64, "key", f, parent, trace)
    assert result["sandbox"]["status"] == expected


def test_stale_pending(monkeypatch):
    import uuid

    monkeypatch.setattr(main.queue, "context", lambda _: ("old-key", {}))
    monkeypatch.setattr(
        main, "lookup", lambda _: dict(name="x", version="1.0.0", tarball_sha256="00")
    )
    received = []
    monkeypatch.setattr(main, "decide", lambda *args: received.append(args[-1]))
    main.finalize(str(uuid.uuid4()), {"status": "completed"})
    assert received == [{"status": "configuration_changed"}]
