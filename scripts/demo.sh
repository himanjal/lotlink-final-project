#!/usr/bin/env bash
# Start an isolated local replay with AP2 populated. Stop with Ctrl+C.
set -euo pipefail
cd "$(dirname "$0")/.."
export LOTLINK_STATE="$(mktemp -d)" LOTLINK_REPLAY=1 BLOB_BACKEND=local
export DATABASE_URL="sqlite:///$LOTLINK_STATE/lotlink.db" LOTLINK_RUN_NAMESPACE=demo
python -c 'from lotlink import db'
python -m uvicorn lotlink.web:app --host 127.0.0.1 --port 8501 >"$LOTLINK_STATE/app.log" 2>&1 & APP=$!
python -m lotlink.pipeline --watch 2 >"$LOTLINK_STATE/worker.log" 2>&1 & WORKER=$!
trap 'kill "$APP" "$WORKER" 2>/dev/null || true' EXIT
for _ in $(seq 1 40); do
    kill -0 "$APP" "$WORKER"
    if curl -fsS http://127.0.0.1:8501/ >/dev/null 2>&1; then break; fi
    sleep 1
done
kill -0 "$APP" "$WORKER"
python -m scripts.acceptance --out "$LOTLINK_STATE/evidence"
echo "Ready at http://127.0.0.1:8501/effectiveness • temporary state: $LOTLINK_STATE"
wait "$APP"
