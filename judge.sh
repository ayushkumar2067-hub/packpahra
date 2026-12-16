#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! docker compose version >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
  echo "Start Docker with Compose v2 or later, then rerun bash judge.sh." >&2
  exit 1
fi

echo "[1/3] Building and starting PackPahra"
if ! docker compose up -d --build; then
  echo "Startup failed. Check the build output and local ports 4873, 8000 and 8081." >&2
  exit 1
fi

echo "[2/3] Waiting for the dashboard, registry, gateway and policy service"
if ! docker compose exec -T verdict python - <<'PY'
import time
import httpx

urls = [
    "http://localhost:8000/dashboard",
    "http://verdaccio:4873/-/ping",
    "http://gateway:8081/-/ping",
    "http://opa:8181/health",
]
deadline = time.monotonic() + 120
with httpx.Client(timeout=3, trust_env=False) as client:
    for url in urls:
        while True:
            try:
                client.get(url).raise_for_status()
                break
            except httpx.HTTPError as exc:
                if time.monotonic() >= deadline:
                    raise SystemExit(f"Service unavailable at {url} ({exc})")
                time.sleep(1)
PY
then
  echo "Inspect the services with docker compose ps and docker compose logs --tail 30." >&2
  exit 1
fi

echo "[3/3] Checking three live npm releases through the gateway"
report=$(mktemp ./screenshot-checks.json.XXXXXX)
trap 'unlink "$report"' EXIT
if ! docker compose exec -T verdict python - --screenshots < demo/repository_checks.py > "$report"; then
  echo "Verification failed. Check GitHub, npm and OSV connectivity and the decisions above. Previous reports are unchanged." >&2
  exit 1
fi
mv "$report" screenshot-checks.json
trap - EXIT
echo "PASS 3/3 — HTTP responses, signatures and audit chain verified."
echo "Report     screenshot-checks.json"
echo "Dashboard  http://localhost:8000/dashboard"
echo "Stop       docker compose down"
