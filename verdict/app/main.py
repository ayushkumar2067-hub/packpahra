"""Registry verdict pipeline, signed evidence, and read-only inspection API."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from hashlib import sha256, sha512
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4
import re, json, asyncio, os, tarfile, zlib
from . import queue, watch, pypi
import threading
import time
import psycopg, redis, httpx
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from . import audit, intel
from .signer import Signer
from .scoring import score

cache = redis.Redis(host="redis", socket_timeout=2)
policy = sha256(Path("/policy/packpahra.rego").read_bytes()).hexdigest()
revision = sha256(Path("/models/xgb.json").read_bytes()).hexdigest()


@asynccontextmanager
async def lifespan(app):
    with psycopg.connect() as db:
        db.execute(Path("app/schema.sql").read_text())
        watch.load(db)
    app.state.signer = Signer()
    monitor = asyncio.create_task(watch.monitor())
    task = asyncio.create_task(queue.serve(finalize))
    try:
        yield
    finally:
        task.cancel()
        monitor.cancel()
        await asyncio.gather(task, monitor, return_exceptions=True)


app = FastAPI(title="PackPahra", lifespan=lifespan)
app.mount("/ui", StaticFiles(directory="app/ui"), name="ui")


@app.exception_handler(httpx.HTTPError)
def upstream_failure(request, exc):
    if (
        isinstance(exc, httpx.HTTPStatusError)
        and exc.response.status_code == 404
        and exc.request.url.host in (httpx.URL(intel.registry).host, "pypi.org")
    ):
        return JSONResponse(
            {"detail": "Release or comparison archive not found"}, status_code=404
        )
    return JSONResponse(
        {"detail": "Required upstream service unavailable"}, status_code=502
    )


def download_release(n, v):
    try:
        return intel.tarball(n, v)
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized archive") from exc


def analyze_release(n, v, blob):
    try:
        return intel.analyze(n, v, blob)
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        EOFError,
        tarfile.TarError,
        zlib.error,
        OSError,
    ) as exc:
        raise HTTPException(422, "Invalid registry metadata or archive") from exc


def cache_key(n, v, digest):
    settings = [
        intel.registry,
        os.getenv("OSV_ENABLED", "true").lower(),
        intel.hallucinated,
        intel.popular,
        intel.ages,
        ("npm", n) in watch.watched,
    ]
    fingerprint = sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    return f"verdict:npm:{n}@{v}:{digest}:{policy}:{revision}:{fingerprint}"


class Request(BaseModel):
    ecosystem: Literal["npm", "pypi"] = "npm"
    name: str = Field(max_length=214)
    version: str = Field(max_length=128)
    client: str | None = None

    @model_validator(mode="after")
    def validate_release(self):
        try:
            self.name = watch.normalize(self.ecosystem, self.name)
        except HTTPException as exc:
            raise ValueError(exc.detail) from exc
        if self.ecosystem == "pypi":
            self.version = pypi.version(self.version)
        elif not re.fullmatch(intel.VERSION, self.version):
            raise ValueError("Invalid npm version")
        return self


@app.post("/v1/suggestions")
def suggest(req: watch.Suggestion):
    return watch.check(req)


@app.get("/v1/suggestions")
def suggestions():
    return watch.listing()


@app.get("/simple/{name}/")
def simple(name: str):
    try:
        return Response(
            pypi.index(name),
            media_type="text/html",
            headers={"Cache-Control": "no-store"},
        )
    except pypi.INVALID as exc:
        raise HTTPException(502, "Invalid PyPI index") from exc


wheel_slots = threading.BoundedSemaphore(2)


def assess_wheel(name, version, filename=None):
    if not wheel_slots.acquire(timeout=10):
        raise HTTPException(503, "Wheel workers busy")
    try:
        name = watch.normalize("pypi", name)
        version = pypi.version(version)
        blob, f = pypi.fetch(name, version, filename)
        digest = sha256(blob).hexdigest()
        doc = decide(name, version, digest, None, f)
        return blob, doc
    except pypi.INVALID as exc:
        raise HTTPException(422, "Invalid PyPI release or wheel") from exc
    finally:
        wheel_slots.release()


@app.get("/wheels/{name}/{version}/{filename}")
def wheel(name: str, version: str, filename: str):
    blob, doc = assess_wheel(name, version, filename)
    headers = {"X-PackPahra-Verdict": doc["verdict_id"], "Cache-Control": "no-store"}
    if doc["action"] != "allow":
        return JSONResponse(
            {
                "action": doc["action"],
                "reasons": doc["reasons"],
                "verdict_id": doc["verdict_id"],
            },
            403,
            headers=headers,
        )
    if (
        doc["ecosystem"] != "pypi"
        or doc["filename"] != filename
        or doc["tarball_sha256"] != sha256(blob).hexdigest()
        or not all(app.state.signer.verify(doc).values())
    ):
        raise HTTPException(503, "Invalid wheel verdict")
    return Response(blob, media_type="application/octet-stream", headers=headers)


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/dashboard")
@app.get("/")
def dashboard():
    return FileResponse("app/dashboard.html")


@app.get("/v1/keys")
def keys():
    return app.state.signer.public


@app.get("/v1/audit/root")
def root():
    return audit.root()


@app.get("/v1/verdicts")
def recent(limit: int = Query(50, ge=1, le=200)):
    return audit.recent(limit)


@app.get("/v1/verdicts/{vid}")
def lookup(vid: UUID):
    rows = audit.recent(1, vid)
    if not rows:
        raise HTTPException(404, "Unknown verdict")
    return rows[0]


@app.post("/v1/verify")
def verify(body: dict):
    try:
        stored = lookup(UUID(body["verdict_id"]))
    except (KeyError, ValueError, TypeError, AttributeError):
        raise HTTPException(422, "Invalid verdict ID")
    v = stored if len(body) == 1 else body
    bad = audit.check()
    return dict(
        **app.state.signer.verify(v),
        chain_ok=bad is None and v == stored,
        broken_index=bad,
    )


@app.post("/v1/features")
def features(req: Request):
    if req.ecosystem == "pypi":
        raise HTTPException(422, "The feature model only supports npm")
    return analyze_release(
        req.name, req.version, download_release(req.name, req.version)
    )


# One short-lived response per stripe bounds memory and coalesces bursts.
# The gateway separately verifies every served archive against the signed digest.
locks = [threading.Lock() for _ in range(256)]
hot = {}


@app.post("/v1/verdicts")
def judge(req: Request):
    if req.client == "mcp":
        status = watch.check(watch.Suggestion(ecosystem=req.ecosystem, name=req.name))
        if status["status"] == "missing":
            raise HTTPException(
                404, "Project not found. Added to the local suggestion watchlist."
            )
    if req.ecosystem == "pypi":
        return assess_wheel(req.name, req.version)[1]
    stripe = hash((req.name, req.version)) % len(locks)
    with locks[stripe]:
        identity = (req.name, req.version, ("npm", req.name) in watch.watched)
        previous = hot.get(stripe)
        if previous and previous[0] == identity and previous[1] > time.monotonic():
            return Response(
                previous[2], media_type="application/json", headers={"X-Cache": "HIT"}
            )
        response = Response(media_type="application/json")
        doc = assess(req, response)
        payload = json.dumps(doc).encode()
        if doc["action"] in ("allow", "block"):
            hot[stripe] = (identity, time.monotonic() + 1, payload)
        return Response(
            payload,
            media_type="application/json",
            headers={"X-Cache": response.headers["X-Cache"]},
        )


def assess(req: Request, response: Response):
    n, v = req.name, req.version
    blob = download_release(n, v)
    digest = sha256(blob).hexdigest()
    key = cache_key(n, v, digest)
    cached = cache.get(key)
    if cached:
        try:
            doc = json.loads(cached)
        except (ValueError, TypeError):
            doc = None
        if (
            isinstance(doc, dict)
            and doc.get("action") in ("allow", "block")
            and doc.get("verdict_id")
            and (
                doc.get("name"),
                doc.get("version"),
                doc.get("tarball_sha256"),
                doc.get("policy_version"),
                doc.get("model_version"),
            )
            == (n, v, digest, policy, revision)
            and all(app.state.signer.verify(doc).values())
        ):
            if doc != lookup(UUID(doc["verdict_id"])):
                raise HTTPException(503, "Invalid audit reference")
            response.headers["X-Cache"] = "HIT"
            return doc
    response.headers["X-Cache"] = "MISS"
    active = queue.pending(key)
    if active:
        return lookup(active)
    f = analyze_release(n, v, blob)
    f.pop("scripts", None)
    f.pop("secret_reads", None)
    f["sha512"] = sha512(blob).hexdigest()
    return decide(n, v, digest, key, f)


def finalize(parent, result):
    job = queue.context(parent)
    if not job:
        return
    key, f = job
    previous = lookup(UUID(parent))
    n, v = previous["name"], previous["version"]
    if key != cache_key(n, v, previous["tarball_sha256"]):
        # The pending job used a previous configuration. Never approve it with stale inputs.
        result = {"status": "configuration_changed"}
        f.setdefault("advisories", [])
        f.setdefault("implicit_native_build", False)
    with locks[hash((n, v)) % len(locks)]:
        if queue.context(parent):
            decide(n, v, previous["tarball_sha256"], key, f, parent, result)


def decide(n, v, digest, key, f, parent=None, result=None):
    eco = f.get("ecosystem", "npm")
    missing = (eco, n) in watch.watched
    risk, top = score(f) if eco == "npm" else (None, [])
    inputs = {
        k: f[k]
        for k in (
            "age_days",
            "osv_malicious",
            "osv_status",
            "advisories",
            "implicit_native_build",
            "hallucinated_name",
            "install_script_network",
            "install_script_reads_secrets",
            "new_hosts",
            "new_email_addresses",
        )
    }
    inputs.update(
        previously_missing=missing,
        wheel_review=f.get("wheel_review", False),
        yanked=f.get("yanked", False),
    )
    needs_trace = not parent and f["has_install_script"]
    if parent:
        if result.get("status") == "completed" and not (
            result.get("sb_exec_shell") is True
            and all(
                type(result.get(k)) is bool
                for k in ("sb_secret_reads", "sb_connect_attempts")
            )
        ):
            result = {"status": "trace_failed"}
        inputs.update(
            sb_secret_reads=result.get("sb_secret_reads", False),
            sb_connect_attempts=result.get("sb_connect_attempts", False),
            sb_failed=result.get("status") != "completed"
            or result.get("sb_exec_shell") is not True,
        )
    trace = result or {"status": "not_needed"}
    res = intel.client.post(
        "http://opa:8181/v1/data/packpahra/decision",
        json={"input": dict(inputs, risk_score=risk, sandbox_pending=needs_trace)},
    )
    res.raise_for_status()
    result = res.json()["result"]
    pending = needs_trace and result["action"] != "block"
    if pending:
        trace = {"status": "pending"}
    elif needs_trace:
        result["reasons"] = [
            r for r in result["reasons"] if r != "sandbox result pending"
        ]
    reasons = result["reasons"]
    explanation = (
        ". ".join(reasons) or "No block or quarantine rule matched this release."
    )

    verdict = dict(
        verdict_id=str(uuid4()),
        ecosystem=eco,
        previously_missing=missing,
        filename=f.get("filename"),
        name=n,
        version=v,
        tarball_sha256=digest,
        action=result["action"],
        risk_score=risk,
        reasons=reasons,
        top_features=top,
        explanation=explanation,
        tiers_run=[1, 2] if eco == "pypi" else [0, 1, 2] + ([3] if parent else []),
        tarball_sha512=f["sha512"],
        crypto_indicators=f.get("crypto_indicators", []),
        parent_verdict_id=parent,
        sandbox=trace,
        policy_version=policy,
        model_version=revision if eco == "npm" else None,
        osv_status=f["osv_status"],
        advisories=f["advisories"],
        implicit_native_build=f["implicit_native_build"],
        age_days=f["age_days"],
        simulated_age=digest in intel.ages,
        previous_version=f["previous_version"],
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    doc = audit.append(
        app.state.signer.sign(verdict), job=(key, f) if pending else None, parent=parent
    )
    if key is not None and doc["action"] in ("allow", "block"):
        cache.setex(key, 300, json.dumps(doc))
    return doc


@app.get("/v1/verdicts/{vid}/followup")
def followup(vid: UUID):
    with psycopg.connect() as db:
        row = db.execute(
            "SELECT final_id FROM sandbox_jobs WHERE id=%s", (vid,)
        ).fetchone()
    if not row:
        raise HTTPException(404, "No sandbox job")
    return lookup(row[0] or vid)


@app.get("/v1/inventory")
def inventory():
    """Snapshot of recent signed decisions for the dashboard, one per release."""
    from cli.sbom import build
    import base64

    rows = audit.recent(100)
    releases = {}
    for doc in rows:
        key = (doc["ecosystem"], doc["name"], doc["version"], doc.get("filename"))
        if key in releases or not doc.get("tarball_sha512"):
            continue
        if not all(app.state.signer.verify(doc).values()):
            raise HTTPException(409, "Signature verification failed")
        releases[key] = doc
    if audit.check() is not None:
        raise HTTPException(409, "Audit chain verification failed")
    data = build({"lockfileVersion": 3, "packages": {}}, None)
    for (eco, n, v, filename), doc in releases.items():
        item = dict(
            name=n,
            version=v,
            integrity="sha512-"
            + base64.b64encode(bytes.fromhex(doc["tarball_sha512"])).decode(),
        )
        component = build(
            {"lockfileVersion": 3, "packages": {"item": item}}, lambda *_: doc
        )["components"][0]
        if eco == "pypi":
            from urllib.parse import quote

            component["purl"] = f"pkg:pypi/{n}@{quote(v, safe='')}"
            component["bom-ref"] = doc["verdict_id"]
            component["properties"].append(
                {"name": "packpahra:filename", "value": filename}
            )
        data["components"].append(component)
    return Response(
        json.dumps(data, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": "attachment; filename=packpahra-reviewed.cdx.json"
        },
    )
