"""Remember public project-level misses separately from version or transport failures."""

import asyncio, logging, re
from urllib.parse import quote
import httpx, psycopg
from fastapi import HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from . import intel

# One verdict service process per local stack. A restart reloads the durable set.
watched = set()


class Suggestion(BaseModel):
    ecosystem: Literal["npm", "pypi"]
    name: str = Field(max_length=214)


def normalize(ecosystem, name):
    if ecosystem == "pypi":
        if len(name) > 128 or not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", name
        ):
            raise HTTPException(422, "Invalid PyPI name")
        return re.sub(r"[-_.]+", "-", name).lower()
    if not re.fullmatch(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9_][a-z0-9._-]*", name):
        raise HTTPException(422, "Invalid npm name")
    return name


def exists(eco, name):
    url = (
        "https://pypi.org/pypi/" + name + "/json"
        if eco == "pypi"
        else "https://registry.npmjs.org/" + quote(name, safe="@")
    )
    # Stream only headers and the small not-found body. A transient outage cannot add a name.
    with intel.client.stream("GET", url, timeout=6) as response:
        if response.status_code == 200:
            return True
        if response.status_code == 404:
            import json

            raw = next(response.iter_bytes(chunk_size=512), b"")
            try:
                if json.loads(raw) in (
                    {"error": "Not found"},
                    {"message": "Not Found"},
                ):
                    return False
            except ValueError:
                pass
        raise HTTPException(502, "Registry did not confirm project availability")


def load(db):
    watched.clear()
    watched.update(
        db.execute("SELECT ecosystem,name FROM missing_suggestions").fetchall()
    )


def check(req):
    eco = req.ecosystem
    name = normalize(eco, req.name)
    if eco == "npm" and (name.startswith("pp-demo-") or name in intel.hallucinated):
        return dict(ecosystem=eco, name=name, status="local_fixture")
    present = exists(eco, name)
    key = (eco, name)
    if not present or key in watched:
        with psycopg.connect() as db:
            if not present:
                db.execute("LOCK TABLE missing_suggestions IN EXCLUSIVE MODE")
                if (
                    key not in watched
                    and db.execute(
                        "SELECT count(*) FROM missing_suggestions"
                    ).fetchone()[0]
                    >= 1000
                ):
                    raise HTTPException(503, "Local watchlist full")
                db.execute(
                    "INSERT INTO missing_suggestions(ecosystem,name) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                    key,
                )
            db.execute(
                """UPDATE missing_suggestions SET checked_at=now(),
              appeared_at=CASE WHEN %s THEN COALESCE(appeared_at,now()) ELSE appeared_at END
              WHERE ecosystem=%s AND name=%s""",
                (present, *key),
            )
        watched.add(key)
    return dict(
        ecosystem=eco,
        name=name,
        status="missing"
        if not present
        else "appeared"
        if key in watched
        else "present",
    )


def listing():
    with psycopg.connect(row_factory=psycopg.rows.dict_row) as db:
        return db.execute(
            "SELECT * FROM missing_suggestions ORDER BY first_missing DESC"
        ).fetchall()


def refresh():
    with psycopg.connect() as db:
        rows = db.execute("""SELECT ecosystem,name FROM missing_suggestions
          WHERE appeared_at IS NULL AND checked_at < now()-interval '15 minutes'
          ORDER BY checked_at LIMIT 10""").fetchall()
    for eco, name in rows:
        try:
            check(Suggestion(ecosystem=eco, name=name))
        except (httpx.HTTPError, HTTPException):
            with psycopg.connect() as db:
                db.execute(
                    "UPDATE missing_suggestions SET checked_at=now() WHERE ecosystem=%s AND name=%s",
                    (eco, name),
                )


async def monitor():
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(refresh)
        except Exception:
            logging.exception("Suggestion refresh failed")
