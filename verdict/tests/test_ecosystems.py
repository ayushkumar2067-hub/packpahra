"""Offline registry and wheel checks. All package bytes are generated locally."""

from contextlib import nullcontext
from hashlib import sha256
import io, zipfile
import httpx, pytest, psycopg
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app import intel, main, pypi, watch


@pytest.mark.parametrize("status", [502, 503, 504])
def test_pypi_retry_once(monkeypatch, status):
    calls = []

    def fetch(url):
        calls.append(url)
        if len(calls) == 1:
            httpx.Response(status, request=httpx.Request("GET", url)).raise_for_status()
        return b"ok"

    monkeypatch.setattr(intel, "fetch", fetch)
    monkeypatch.setattr(pypi.time, "sleep", lambda _: None)
    url = "https://pypi.org/pypi/idna/json"
    assert pypi.download(url) == b"ok" and calls == [url, url]


@pytest.mark.parametrize("status", [403, 404, 429])
def test_pypi_no_retry_on_client_error(monkeypatch, status):
    calls = []

    def fetch(url):
        calls.append(url)
        httpx.Response(status, request=httpx.Request("GET", url)).raise_for_status()

    monkeypatch.setattr(intel, "fetch", fetch)
    with pytest.raises(httpx.HTTPStatusError):
        pypi.download("https://pypi.org/pypi/idna/json")
    assert len(calls) == 1


def test_pypi_timeout_stays_closed(monkeypatch):
    calls = []

    def fetch(url):
        calls.append(url)
        raise httpx.ReadTimeout("offline")

    monkeypatch.setattr(intel, "fetch", fetch)
    monkeypatch.setattr(pypi.time, "sleep", lambda _: None)
    with pytest.raises(httpx.ReadTimeout):
        pypi.download("https://pypi.org/pypi/idna/json")
    assert len(calls) == 2


def wheel(extra=None, identity="demo"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("demo-1.0.dist-info/METADATA", f"Name: {identity}\nVersion: 1.0\n")
        if extra:
            z.writestr(extra, b"")
    return stream.getvalue()


def test_python_identity():
    r = main.Request(ecosystem="pypi", name="Demo_pkg.X", version="v1.0")
    assert (r.name, r.version) == ("demo-pkg-x", "1.0")
    assert not pypi.inspect(wheel(), "demo", "1.0")


@pytest.mark.parametrize("name", ["../test", "demo@org", "_bad", "a/b", "-bad"])
def test_no_path_names(name):
    with pytest.raises(ValidationError):
        main.Request(ecosystem="pypi", name=name, version="1.0")


@pytest.mark.parametrize(
    "path", ["x.pth", "sitecustomize.py", "demo.data/scripts/foo", "x.pyd"]
)
def test_wheel_review(path):
    assert pypi.inspect(wheel(path), "demo", "1.0")


@pytest.mark.parametrize(
    "blob", [wheel("../x"), wheel("/x"), wheel(identity="other"), b"not a zip"]
)
def test_invalid_wheel(blob):
    with pytest.raises(pypi.INVALID):
        pypi.inspect(blob, "demo", "1.0")


def info():
    return dict(
        filename="demo-1.0-py3-none-any.whl",
        digests=dict(sha256=sha256(wheel()).hexdigest()),
        size=len(wheel()),
        url="https://files.pythonhosted.org/packages/test/demo.whl",
    )


@pytest.mark.parametrize(
    "filename",
    [
        "other-1.0-py3-none-any.whl",
        "demo-1.0.tar.gz",
        "demo-1.0-cp311-cp311-linux_x86_64.whl",
        "demo-1.2-py3-none-any.whl",
    ],
)
def test_ineligible(filename):
    assert not pypi.eligible("demo", "1.0", dict(info(), filename=filename))


def test_origin_and_checksum(monkeypatch):
    record = info()
    monkeypatch.setattr(pypi, "project", lambda *args: dict(urls=[record]))
    monkeypatch.setattr(intel, "fetch", lambda url: b"x" * record["size"])
    with pytest.raises(ValueError, match="integrity"):
        pypi.fetch("demo", "1.0")
    record["url"] = "https://example.invalid/packages/test"
    with pytest.raises(ValueError, match="origin"):
        pypi.fetch("demo", "1.0")


def test_index_no_external_urls(monkeypatch):
    monkeypatch.setattr(
        pypi,
        "project",
        lambda *_: dict(releases={"1.0": [info(), dict(info(), yanked=True)]}),
    )
    html = pypi.index("Demo")
    assert (
        html.count("href=") == 1
        and "/wheels/demo/1.0/" in html
        and "https:" not in html
    )


def test_block_response(monkeypatch):
    monkeypatch.setattr(
        main,
        "assess_wheel",
        lambda *_: (
            b"private wheel",
            dict(action="block", reasons=["critical"], verdict_id="v"),
        ),
    )
    r = TestClient(main.app).get("/wheels/demo/1.0/file.whl")
    assert (
        r.status_code == 403
        and b"private wheel" not in r.content
        and r.headers["X-PackPahra-Verdict"] == "v"
    )


@pytest.mark.parametrize("status", [401, 403, 429, 500, 404])
def test_no_false_miss(monkeypatch, status):
    monkeypatch.setattr(
        intel,
        "client",
        httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(status, json={"error": "bad proxy"})
            )
        ),
    )
    with pytest.raises(HTTPException):
        watch.exists("npm", "demo")


@pytest.mark.parametrize("eco", ["npm", "pypi"])
def test_watch_lifecycle(monkeypatch, eco):
    # Use a session-local table with the production schema. No durable user rows change.
    with psycopg.connect() as db:
        db.execute(
            "CREATE TEMP TABLE missing_suggestions (LIKE public.missing_suggestions INCLUDING ALL)"
        )
        monkeypatch.setattr(watch.psycopg, "connect", lambda *a, **k: nullcontext(db))
        monkeypatch.setattr(watch, "watched", set())
        monkeypatch.setattr(watch, "exists", lambda *args: False)
        req = watch.Suggestion(ecosystem=eco, name="demo")
        original = main.cache_key("demo", "1.0.0", "hash")
        assert watch.check(req)["status"] == "missing"
        assert watch.check(req)["status"] == "missing"
        watch.watched.clear()
        watch.load(db)
        assert watch.watched == {(eco, "demo")}
        assert (original != main.cache_key("demo", "1.0.0", "hash")) == (eco == "npm")
        db.execute("UPDATE missing_suggestions SET checked_at=now()-interval '1 hour'")
        monkeypatch.setattr(watch, "exists", lambda *args: True)
        watch.refresh()
        assert db.execute(
            "SELECT appeared_at IS NOT NULL FROM missing_suggestions"
        ).fetchall() == [(True,)]
        assert watch.check(req)["status"] == "appeared"


def test_mcp_auto_watch(monkeypatch):
    monkeypatch.setattr(watch, "check", lambda req: dict(status="missing"))
    r = TestClient(main.app).post(
        "/v1/verdicts", json=dict(name="demo", version="2.0.0", client="mcp")
    )
    assert r.status_code == 404 and "watchlist" in r.json()["detail"]


@pytest.mark.parametrize("eco", ["npm", "pypi"])
@pytest.mark.parametrize("age,expected", [(10, "block"), (40, "quarantine")])
def test_active_watch_policy(monkeypatch, tmp_path, eco, age, expected):
    """Exercise the running OPA service without writing fictitious releases into the audit."""
    from app.signer import Signer

    monkeypatch.setattr(watch, "watched", {(eco, "example")})
    monkeypatch.setattr(
        main.app.state, "signer", Signer(tmp_path / "key"), raising=False
    )
    monkeypatch.setattr(main.audit, "append", lambda doc, **kwargs: doc)
    monkeypatch.setattr(main, "score", lambda _: (0.01, []))
    features = dict(
        ecosystem=eco,
        age_days=age,
        osv_malicious=False,
        osv_status="checked",
        advisories=[],
        implicit_native_build=False,
        hallucinated_name=False,
        install_script_network=False,
        install_script_reads_secrets=False,
        new_hosts=[],
        new_email_addresses=[],
        has_install_script=False,
        sha512="0" * 128,
        previous_version=None,
    )
    doc = main.decide("example", "1.0.0", "0" * 64, None, features)
    assert doc["action"] == expected and doc["previously_missing"]
    assert all(main.app.state.signer.verify(doc).values())
