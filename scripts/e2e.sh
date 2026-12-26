#!/usr/bin/env bash
# End-to-end test of the documented Docker deployment: `docker compose up`,
# wait for health, upload the sample CSV in a real browser, run a live fetch
# through the real Azure SDK against a fake network, then tear everything down
# (also on failure). Needs Docker with Compose v2 on Linux. No credentials.
#
#   E2E_PORT=18501         host port to publish on (loopback only)
#   E2E_SCREENSHOTS=<dir>  also save the README screenshots into <dir>
set -euo pipefail

cd "$(dirname "$0")/.."
playwright_version="1.66.1"
project="rbac-e2e-$$"
export RBAC_PORT="${E2E_PORT:-18501}"
# Never hand real credentials from the caller's shell or .env to the test.
export AZURE_CLIENT_ID="" AZURE_CLIENT_SECRET="" AZURE_TENANT_ID=""

compose() { docker compose -p "$project" "$@"; }

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then
    echo "==> FAILED (exit $status); container logs:"
    compose logs --tail 60 2>&1 || true
  fi
  echo "==> tear down"
  compose down --volumes --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "==> deploy with docker compose"
compose up --build --detach
cid="$(compose ps --quiet azrbac-insight)"

echo "==> wait for health endpoint"
ok=0
for _ in $(seq 1 40); do
  if [ "$(curl -s --max-time 3 "http://127.0.0.1:$RBAC_PORT/_stcore/health" || true)" = "ok" ]; then ok=1; break; fi
  [ "$(docker inspect -f '{{.State.Running}}' "$cid")" = "true" ] || { echo "FAIL: container exited"; exit 1; }
  sleep 2
done
[ "$ok" -eq 1 ] || { echo "FAIL: health endpoint never returned ok"; exit 1; }

echo "==> port is published on loopback only"
published="$(docker port "$cid" 8501)"
[ "$published" = "127.0.0.1:$RBAC_PORT" ] || { echo "FAIL: published on $published"; exit 1; }

echo "==> no public-IP lookup at startup"
if compose logs 2>&1 | grep -q "External URL"; then echo "FAIL: app looked up its public IP"; exit 1; fi

echo "==> upload the sample CSV in a real browser"
shot_args=()
if [ -n "${E2E_SCREENSHOTS:-}" ]; then
  mkdir -p "$E2E_SCREENSHOTS"
  shot_args=(-v "$(cd "$E2E_SCREENSHOTS" && pwd):/shots" -e SCREENSHOT_DIR=/shots)
fi
docker run --rm --network host --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/tests/e2e:/e2e:ro" -v "$PWD/samples:/samples:ro" "${shot_args[@]}" \
  -e APP_URL="http://127.0.0.1:$RBAC_PORT" -e SAMPLE_CSV=/samples/sample-rbac-export.csv \
  "mcr.microsoft.com/playwright/python:v$playwright_version-noble" \
  bash -c "pip install -q --user playwright==$playwright_version && python /e2e/browser.py"

echo "==> live fetch inside the container"
docker exec -i "$cid" python - < tests/e2e/live_fetch.py

echo "OK: end-to-end checks passed"
