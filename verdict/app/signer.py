"""Hybrid Ed25519 and ML-DSA-65 signatures over canonical JSON."""

import json, os
from base64 import b64encode, b64decode
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pqcrypto.sign import ml_dsa_65 as pq


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def encode(b):
    return b64encode(b).decode()


class Signer:
    def __init__(self, path=Path("/keys/keypair.json")):
        if not path.exists():
            pub, secret = pq.generate_keypair()
            ed = Ed25519PrivateKey.generate().private_bytes_raw()
            with os.fdopen(
                os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
            ) as stream:
                json.dump(list(map(encode, [ed, pub, secret])), stream)
        ed, self.pub, self.secret = map(b64decode, json.loads(path.read_bytes()))
        self.ed = Ed25519PrivateKey.from_private_bytes(ed)
        self.public = dict(
            ed25519=encode(self.ed.public_key().public_bytes_raw()),
            ml_dsa_65=encode(self.pub),
        )

    def sign(self, v):
        msg = canonical(v)
        return dict(
            v,
            signatures=dict(
                ed25519=encode(self.ed.sign(msg)),
                ml_dsa_65=encode(pq.sign(self.secret, msg)),
            ),
        )

    def verify(self, v):
        msg = canonical(
            {k: x for k, x in v.items() if k not in ("audit", "signatures")}
        )
        result = dict(ed25519=False, ml_dsa_65=False)
        try:
            self.ed.public_key().verify(
                b64decode(v["signatures"]["ed25519"], validate=True), msg
            )
            result["ed25519"] = True
        except Exception:
            pass
        try:
            result["ml_dsa_65"] = pq.verify(
                self.pub, msg, b64decode(v["signatures"]["ml_dsa_65"], validate=True)
            )
        except Exception:
            pass
        return result
