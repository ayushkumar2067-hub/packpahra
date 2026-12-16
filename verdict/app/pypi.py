"""Read-only PyPI adapter. Never invoke pip, extract a wheel or run its contents."""

import hashlib, html, io, json, re, stat, time, zipfile, zlib
import httpx
from datetime import datetime, timezone
from email.parser import BytesParser
from pathlib import PurePosixPath
from urllib.parse import urlsplit, quote
from fastapi import HTTPException
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version
from . import intel, watch

LIMIT = intel.LIMIT


def version(value):
    if len(value) > 128 or not re.fullmatch(r"[A-Za-z0-9.+!_-]+", value):
        raise ValueError("Invalid Python version")
    return str(Version(value))


def eligible(name, v, item):
    try:
        filename = item["filename"]
        if not re.fullmatch(r"[A-Za-z0-9_.+!-]+\.whl", filename):
            return False
        project, release, _, tags = parse_wheel_filename(filename)
        return (
            project == name
            and release == Version(v)
            and any(tag.interpreter.startswith("py3") for tag in tags)
            and all(tag.platform == "any" and tag.abi == "none" for tag in tags)
            and re.fullmatch("[0-9a-f]{64}", item["digests"]["sha256"]) is not None
            and 0 < item["size"] <= LIMIT
        )
    except (ValueError, KeyError, TypeError):
        return False


def download(url):
    """Retry one transient public GET before parsing, hashing or making any decision."""
    try:
        return intel.fetch(url)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code not in (502, 503, 504):
            raise
    except (httpx.NetworkError, httpx.TimeoutException, httpx.RemoteProtocolError):
        pass
    time.sleep(0.5)
    return intel.fetch(url)


def project(name, v=None):
    suffix = ("/" + quote(v, safe="")) if v else ""
    data = json.loads(download(f"https://pypi.org/pypi/{name}{suffix}/json"))
    if canonicalize_name(data["info"]["name"]) != name or (
        v and Version(data["info"]["version"]) != Version(v)
    ):
        raise ValueError("Registry identity mismatch")
    return data


def index(name):
    name = watch.normalize("pypi", name)
    lines = ["<!doctype html><html><body>"]
    for release, items in project(name)["releases"].items():
        for item in items:
            if not eligible(name, release, item) or item.get("yanked"):
                continue
            filename = item["filename"]
            py = html.escape(item.get("requires_python") or "", quote=True)
            sha = item["digests"]["sha256"]
            path = f"/wheels/{name}/{quote(version(release), safe='')}/{quote(filename, safe='')}"
            lines.append(
                f'<a href="{path}#sha256={sha}" data-requires-python="{py}">{filename}</a><br>'
            )
    return "\n".join(lines + ["</body></html>"])


def inspect(blob, name, v):
    seen = set()
    metadata = []
    review = False
    total = 0
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        if len(archive.infolist()) > 10000:
            raise ValueError("Too many files")
        for member in archive.infolist():
            path = PurePosixPath(member.filename)
            total += member.file_size
            if (
                total > LIMIT
                or path.is_absolute()
                or ".." in path.parts
                or "\\" in member.filename
                or path in seen
                or member.flag_bits & 1
                or stat.S_ISLNK(member.external_attr >> 16)
                or member.compress_type
                not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            ):
                raise ValueError("Invalid wheel member")
            seen.add(path)
            if member.is_dir():
                continue
            data = archive.read(member)
            if len(data) != member.file_size:
                raise ValueError("Truncated wheel")
            if (
                len(path.parts) == 2
                and path.parent.name.endswith(".dist-info")
                and path.name == "METADATA"
            ):
                if len(data) > 2**20:
                    raise ValueError("Oversized metadata")
                metadata.append(BytesParser().parsebytes(data, headersonly=True))
            if (
                path.suffix.lower() in {".pth", ".so", ".pyd", ".dll", ".exe", ".dylib"}
                or path.name.lower() in {"sitecustomize.py", "usercustomize.py"}
                or any(part.endswith(".data") for part in path.parts)
                and "scripts" in path.parts
                or data.startswith((b"\x7fELF", b"MZ"))
            ):
                review = True
    if len(metadata) != 1:
        raise ValueError("Invalid wheel metadata")
    meta = metadata[0]
    if (
        len(meta.get_all("Name", [])) != 1
        or len(meta.get_all("Version", [])) != 1
        or canonicalize_name(meta["Name"]) != name
        or Version(meta["Version"]) != Version(v)
    ):
        raise ValueError("Wheel identity mismatch")
    return review


def fetch(name, v, filename=None):
    items = [
        item
        for item in project(name, v)["urls"]
        if eligible(name, v, item)
        and (filename is None or item["filename"] == filename)
    ]
    if not items:
        raise HTTPException(404, "No supported Python 3 wheel for this release")
    if len(items) != 1:
        raise HTTPException(
            409,
            "Multiple wheels available. Select an exact file through the simple index.",
        )
    item = items[0]
    origin = urlsplit(item["url"])
    if (
        origin.scheme != "https"
        or origin.netloc != "files.pythonhosted.org"
        or not origin.path.startswith("/packages/")
    ):
        raise ValueError("Unexpected file origin")
    blob = download(item["url"])
    if (
        len(blob) != item["size"]
        or hashlib.sha256(blob).hexdigest() != item["digests"]["sha256"]
    ):
        raise ValueError("Wheel integrity mismatch")
    review = inspect(blob, name, v)
    then = datetime.fromisoformat(item["upload_time_iso_8601"])
    advisories, status = intel.osv(name, v, "PyPI")
    return blob, dict(
        ecosystem="pypi",
        filename=item["filename"],
        wheel_review=review,
        yanked=bool(item.get("yanked")),
        age_days=(datetime.now(timezone.utc) - then).days,
        osv_status=status,
        advisories=advisories,
        osv_malicious=any(a["malicious"] for a in advisories),
        implicit_native_build=False,
        hallucinated_name=False,
        install_script_network=False,
        install_script_reads_secrets=False,
        new_hosts=[],
        new_email_addresses=[],
        has_install_script=False,
        sha512=hashlib.sha512(blob).hexdigest(),
        previous_version=None,
    )


INVALID = (
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    zipfile.BadZipFile,
    zlib.error,
    EOFError,
    OverflowError,
)
