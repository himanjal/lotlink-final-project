#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export LOTLINK_REPLAY=1 BLOB_BACKEND=local
export LOTLINK_STATE="${LOTLINK_STATE:-$(mktemp -d)}"
export DATABASE_URL="sqlite:///$LOTLINK_STATE/lotlink.db"
export LOTLINK_RUN_NAMESPACE="local-$(date -u +%Y%m%dT%H%M%S)"
OUT="${1:-evidence/local_$(date -u +%Y%m%dT%H%M%S)}"; mkdir -p "$OUT"
python -c 'from lotlink import db; print("SQLite fixture initialized")'
python -m uvicorn lotlink.web:app --host 127.0.0.1 --port 8501 > "$OUT/app.log" 2>&1 & APP=$!
python -m lotlink.pipeline --watch 2 > "$OUT/worker.log" 2>&1 & WORKER=$!
trap 'kill "$APP" "$WORKER" 2>/dev/null || true' EXIT
for _ in $(seq 1 30); do curl -fsS http://127.0.0.1:8501/ >/dev/null 2>&1 && break; sleep 1; done
python -m scripts.acceptance --out "$OUT" | tee "$OUT/acceptance.log"
python -m scripts.optimization --out "$OUT/optimization.json"
echo "Evidence: $OUT. Runtime: $LOTLINK_STATE. To view app after this script, start uvicorn again with the same LOTLINK_STATE and LOTLINK_REPLAY=1."
