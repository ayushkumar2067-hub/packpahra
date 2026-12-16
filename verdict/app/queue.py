"""Persist before publish. A durable result consumer retries until the signed follow-up commits."""

import asyncio, json, logging
import nats, psycopg


def pending(key):
    with psycopg.connect() as db:
        row = db.execute(
            "SELECT id FROM sandbox_jobs WHERE cache_key=%s AND final_id IS NULL",
            (key,),
        ).fetchone()
        return row[0] if row else None


def unsent():
    with psycopg.connect() as db:
        return db.execute("""SELECT id,name,version,tarball_sha256 FROM sandbox_jobs
        JOIN verdicts ON verdict_id=id WHERE final_id IS NULL AND
        (sent_at IS NULL OR sent_at < now()-interval '10 minutes') ORDER BY created_at LIMIT 20""").fetchall()


def mark(vid):
    with psycopg.connect() as db:
        db.execute("UPDATE sandbox_jobs SET sent_at=now() WHERE id=%s", (vid,))


def context(vid):
    with psycopg.connect() as db:
        return db.execute(
            "SELECT cache_key,features FROM sandbox_jobs WHERE id=%s AND final_id IS NULL",
            (vid,),
        ).fetchone()


async def publish(js):
    while True:
        for vid, n, v, h in await asyncio.to_thread(unsent):
            job = dict(id=str(vid), name=n, version=v, sha256=h)
            await js.publish(
                "packpahra.sandbox.jobs",
                json.dumps(job).encode(),
                headers={"Nats-Msg-Id": str(vid)},
            )
            await asyncio.to_thread(mark, vid)
        await asyncio.sleep(1)


async def serve(finalize):
    while True:
        nc = None
        try:
            nc = await nats.connect("nats://nats:4222", max_reconnect_attempts=3)
            js = nc.jetstream()
            await js.add_stream(
                name="PACKPAHRA",
                subjects=["packpahra.sandbox.*"],
                max_age=86400,
                max_bytes=67108864,
            )

            async def consume(msg):
                try:
                    body = json.loads(msg.data)
                    await asyncio.to_thread(finalize, body["job"], body["result"])
                    await msg.ack()
                except Exception:
                    logging.exception("sandbox result failed")
                    await msg.nak(delay=5)

            await js.subscribe(
                "packpahra.sandbox.results",
                durable="verdicts",
                manual_ack=True,
                cb=consume,
            )
            await publish(js)
        except Exception:
            logging.exception("retrying sandbox queue")
            await asyncio.sleep(3)
        finally:
            if nc:
                await nc.close()
