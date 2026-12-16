"""Exercise archive boundaries, policy inputs, signature integrity and audit continuity."""

import tarfile, io, json
from hashlib import sha256
import pytest
from app import audit, intel
from app.static_scan import scan
from app.signer import Signer
from app.diff import diff


def archive(path="package/index.js", kind=tarfile.REGTYPE):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for filename, data in [
            (
                "package/package.json",
                b'{"name":"x","version":"1.0.0","scripts":{"postinstall":"node index.js"}}',
            ),
            (
                path,
                b"// .npmrc https.request('https://sink.invalid') test@sink.invalid child_process eval( "
                + b"A" * 201,
            ),
        ]:
            info = tarfile.TarInfo(filename)
            info.size = len(data)
            if filename == path:
                info.type = kind
            t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


@pytest.mark.parametrize(
    "path,kind",
    [
        ("../bad", tarfile.REGTYPE),
        ("/bad", tarfile.REGTYPE),
        ("package/link", tarfile.SYMTYPE),
        ("hard", tarfile.LNKTYPE),
    ],
)
def test_reject(path, kind):
    with pytest.raises(ValueError):
        scan(archive(path, kind), "x", "1.0.0")


def test_sign(tmp_path):
    path = tmp_path / "keys"
    s = Signer(path)
    doc = s.sign({"action": "block"})
    assert all(Signer(path).verify(doc).values())
    assert path.stat().st_mode & 0o777 == 0o600
    assert not any(s.verify(dict(doc, action="allow")).values())


def test_chain():
    a, b = {"n": 1}, {"n": 2}
    h = audit.digest(audit.ZERO, a)
    rows = [(1, audit.ZERO, h, a), (2, h, audit.digest(h, b), b)]
    assert audit.broken(rows) is None
    b["n"] = 3
    assert audit.broken(rows) == 2


def test_indicators():
    f = scan(archive(), "x", "1.0.0")
    for key in (
        "install_script_network",
        "install_script_reads_secrets",
        "child_process",
        "long_base64",
        "dynamic_eval",
        "entropy_mean",
    ):
        assert f[key]
    assert diff(f, None)["new_hosts"] == []
    changes = diff(f, dict(f, hosts=[], email_addresses=[]))
    assert changes["new_hosts"] == ["sink.invalid"]
    assert changes["new_email_addresses"] == ["test@sink.invalid"]


def test_intel(monkeypatch):
    monkeypatch.setattr(
        intel,
        "fetch",
        lambda url: b'{"versions":{"1.0.0":{"maintainers":[{"name":"a"}]}}}',
    )
    monkeypatch.setattr(
        intel, "osv", lambda n, v: ([dict(id="MAL-fixture", malicious=True)], "checked")
    )
    f = intel.analyze("x", "1.0.0", archive())
    assert f["maintainers"] == 1 and f["osv_malicious"] and f["age_days"] is None


def test_mismatch():
    with pytest.raises(ValueError):
        scan(archive(), "y", "1.0.0")
