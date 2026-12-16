#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Train inside a disposable container, keeping the running model read-only.
docker compose run --rm -T --no-deps verdict sh -eu -c '
  mkdir /tmp/replay /tmp/replay/models
  cd /tmp/replay
  ln -s /app/ml ml
  export PYTHONPATH=/app
  unset PACKPAHRA_DATASET
  python -m ml.train
  python -m ml.evaluate
  python - <<PY
from pathlib import Path
from hashlib import sha256
for name in ("xgb.json", "feature_list.json"):
    data = (Path("models") / name).read_bytes()
    if data != (Path("/models") / name).read_bytes():
        raise SystemExit(f"Different artifact: {name}")
    print("MATCH", name, sha256(data).hexdigest())
PY
'
