"""Serialize appends in PostgreSQL and recompute chain and Merkle commitments."""

from hashlib import sha256
import psycopg
from psycopg.types.json import Jsonb
from .signer import canonical

ZERO = "0" * 64


def digest(prev, v):
    return sha256(prev.encode() + canonical(v)).hexdigest()


def append(v, job=None, parent=None):
    with psycopg.connect() as db:
        db.execute("LOCK TABLE audit_entries IN EXCLUSIVE MODE")
        last = db.execute(
            "SELECT entry_hash FROM audit_entries ORDER BY index DESC LIMIT 1"
        ).fetchone()
        prev = last[0] if last else ZERO
        h = digest(prev, v)
        db.execute(
            "INSERT INTO verdicts(verdict_id,ecosystem,name,version,tarball_sha256,action,risk_score,body) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                *[
                    v[k]
                    for k in (
                        "verdict_id",
                        "ecosystem",
                        "name",
                        "version",
                        "tarball_sha256",
                        "action",
                        "risk_score",
                    )
                ],
                Jsonb(v),
            ),
        )
        idx = db.execute(
            "INSERT INTO audit_entries(verdict_id,prev_hash,entry_hash) VALUES (%s,%s,%s) RETURNING index",
            (v["verdict_id"], prev, h),
        ).fetchone()[0]
        if job:
            key, features = job
            db.execute(
                "INSERT INTO sandbox_jobs(id,cache_key,features) VALUES (%s,%s,%s)",
                (v["verdict_id"], key, Jsonb(features)),
            )
        if parent:
            updated = db.execute(
                "UPDATE sandbox_jobs SET final_id=%s WHERE id=%s AND final_id IS NULL",
                (v["verdict_id"], parent),
            )
            if updated.rowcount != 1:
                raise ValueError("job already completed")
    return dict(v, audit=dict(index=idx, prev_hash=prev, entry_hash=h))


def recent(limit=50, vid=None):
    with psycopg.connect() as db:
        rows = db.execute(
            """SELECT body,index,prev_hash,entry_hash FROM verdicts JOIN audit_entries USING(verdict_id)
            WHERE (%s::uuid IS NULL OR verdict_id=%s) ORDER BY index DESC LIMIT %s""",
            (vid, vid, limit),
        )
        return [
            dict(v, audit=dict(index=i, prev_hash=p, entry_hash=h))
            for v, i, p, h in rows
        ]


def broken(rows):
    prev = ZERO
    for i, p, h, v in rows:
        if p != prev or digest(prev, v) != h:
            return i
        prev = h
    return None


def check():
    with psycopg.connect() as db:
        return broken(
            db.execute(
                "SELECT index,prev_hash,entry_hash,body FROM audit_entries JOIN verdicts USING(verdict_id) ORDER BY index"
            )
        )


def root():
    with psycopg.connect() as db:
        hashes = [
            bytes.fromhex(r[0])
            for r in db.execute("SELECT entry_hash FROM audit_entries ORDER BY index")
        ]
    count = len(hashes)
    while len(hashes) > 1:
        if len(hashes) % 2:
            hashes.append(hashes[-1])
        hashes = [sha256(a + b).digest() for a, b in zip(hashes[::2], hashes[1::2])]
    return dict(count=count, root=hashes[0].hex() if count else None)
