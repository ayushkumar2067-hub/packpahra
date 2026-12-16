"""JetStream consumer. Pass only digest-verified bytes to the offline runtime."""

import asyncio, hashlib, json, os, re, uuid
from pathlib import Path
import httpx, nats
from nats.js.api import ConsumerConfig

spool = Path("/spool")
base = os.environ["UPSTREAM_REGISTRY"].rstrip("/")


async def analyze(job):
    n, v = job["name"], job["version"]
    if not re.fullmatch(
        r"(@[a-z0-9._-]+/)?[a-z0-9_][a-z0-9._-]*", n
    ) or not re.fullmatch(r"[0-9][a-zA-Z0-9.+-]*", v):
        raise ValueError("bad identity")
    stem = spool / uuid.uuid4().hex
    try:
        h = hashlib.sha256()
        async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
            async with client.stream(
                "GET", f"{base}/{n}/-/{n.split('/')[-1]}-{v}.tgz"
            ) as res:
                res.raise_for_status()
                with stem.open("xb") as out:
                    async for b in res.aiter_bytes():
                        if out.tell() + len(b) > 50 * 1024**2:
                            raise ValueError("oversized")
                        h.update(b)
                        out.write(b)
        if h.hexdigest() != job["sha256"]:
            return {"status": "digest_mismatch"}
        stem.rename(stem.with_suffix(".tgz"))
        reply = stem.with_suffix(".json")
        for _ in range(360):
            if reply.exists():
                return json.loads(reply.read_bytes())
            await asyncio.sleep(0.2)
        return {"status": "timeout"}
    finally:
        for suffix in ("", ".json", ".tgz", ".running"):
            stem.with_suffix(suffix).unlink(missing_ok=True)


async def main():
    nc = await nats.connect("nats://nats:4222", max_reconnect_attempts=-1)
    js = nc.jetstream()
    while True:
        try:
            await js.stream_info("PACKPAHRA")
            break
        except nats.js.errors.NotFoundError:
            await asyncio.sleep(1)
    sub = await js.pull_subscribe(
        "packpahra.sandbox.jobs",
        durable="runners",
        config=ConsumerConfig(ack_wait=150, max_ack_pending=1),
    )
    while True:
        try:
            (msg,) = await sub.fetch(1, timeout=5)
        except nats.errors.TimeoutError:
            continue
        job = json.loads(msg.data)
        try:
            result = await asyncio.wait_for(analyze(job), 100)
        except Exception as exc:
            print(type(exc).__name__)
            result = {"status": "failed"}
        await js.publish(
            "packpahra.sandbox.results",
            json.dumps(dict(job=job["id"], result=result)).encode(),
            headers={"Nats-Msg-Id": "result-" + job["id"]},
        )
        await msg.ack()
        print(job["id"], result)


asyncio.run(main())
