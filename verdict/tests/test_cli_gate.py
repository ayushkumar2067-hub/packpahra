"""The CLI must stop automation unless a matching, verified release is allowed."""

import httpx
import pytest
from typer.testing import CliRunner
from cli import packpahra
from cli.sbom import build


@pytest.mark.parametrize("action,code", [("allow", 0), ("quarantine", 3), ("block", 4)])
def test_check_exit(monkeypatch, action, code):
    verdict = dict(
        ecosystem="npm",
        name="x",
        version="1.0.0",
        action=action,
        risk_score=0.002,
        verdict_id="id",
        reasons=[],
    )

    def post(path, body):
        if path == "verdicts":
            return verdict
        assert path == "verify" and body == verdict
        return dict(ed25519=True, ml_dsa_65=True, chain_ok=True)

    monkeypatch.setattr(packpahra, "post", post)
    result = CliRunner().invoke(packpahra.app, ["check", "npm", "x@1.0.0"])
    assert result.exit_code == code and action.upper() in result.output


@pytest.mark.parametrize("name,chain", [("other", True), ("x", False), ("x", "false")])
def test_reject_unverified(monkeypatch, name, chain):
    def post(path, body):
        if path == "verdicts":
            return dict(ecosystem="npm", name=name, version="1.0.0", action="allow")
        return dict(ed25519=True, ml_dsa_65=True, chain_ok=chain)

    monkeypatch.setattr(packpahra, "post", post)
    result = CliRunner().invoke(packpahra.app, ["check", "npm", "x@1.0.0"])
    assert result.exit_code == 1 and "ALLOW" not in result.output
    assert isinstance(result.exception, SystemExit)


def test_cli_offline(monkeypatch):
    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "post", offline)
    result = CliRunner().invoke(packpahra.app, ["check", "npm", "x@1.0.0"])
    assert result.exit_code == 1 and isinstance(result.exception, SystemExit)


@pytest.mark.parametrize(
    "lock",
    [
        [],
        {"lockfileVersion": 3, "packages": {"node_modules/x": None}},
        {"lockfileVersion": 3, "packages": {"node_modules/x": {"version": 3}}},
        {
            "lockfileVersion": 3,
            "packages": {"node_modules/x": {"version": "1.0.0", "integrity": []}},
        },
    ],
)
def test_bad_lock(lock):
    with pytest.raises(ValueError):
        build(lock, None)


def test_invalid_json():
    result = CliRunner().invoke(packpahra.app, ["sbom", "-"], input="{")
    assert result.exit_code == 2 and isinstance(result.exception, SystemExit)


@pytest.mark.parametrize(
    "name,status,code",
    [
        ("x", "present", 0),
        ("other", "present", 1),
        ("x", "unknown", 1),
        ("x", "missing", 3),
        ("x", "appeared", 3),
        ("x", "local_fixture", 3),
    ],
)
def test_suggestion_result(monkeypatch, name, status, code):
    monkeypatch.setattr(
        packpahra, "post", lambda *args: dict(ecosystem="npm", name=name, status=status)
    )
    result = CliRunner().invoke(packpahra.app, ["suggest", "npm", "x"])
    assert result.exit_code == code and isinstance(
        result.exception, (SystemExit, type(None))
    )
