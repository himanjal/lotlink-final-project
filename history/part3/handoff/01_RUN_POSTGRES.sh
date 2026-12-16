#!/usr/bin/env bash
# One-command, non-destructive local PostgreSQL launch + evidence collection.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  echo 'Docker with Docker Compose is required. Install/start Docker Desktop, then rerun this file.' >&2
  exit 2
fi
if ! docker info >/dev/null 2>&1; then
  echo 'Docker engine is not running. Open Docker Desktop and retry.' >&2
  exit 2
fi
# Never use default weak demo password on a fresh volume.
if [[ -z "${LOTLINK_DB_PASSWORD:-}" ]]; then
  export LOTLINK_DB_PASSWORD="$(python3 -c 'import secrets;print(secrets.token_urlsafe(28))')"
  echo 'Generated an ephemeral LOCAL-ONLY PostgreSQL demo password (not written to logs).'
fi
NOW="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$ROOT/evidence/postgres_$NOW"
mkdir -p "$OUT"
echo "Evidence directory: $OUT"
echo 'Starting PostgreSQL 17 container; existing volume will NOT be deleted.'
docker compose up -d db >"$OUT/docker_start.txt" 2>&1 || { cat "$OUT/docker_start.txt";exit 1; }
# PostgreSQL's init entrypoint temporarily accepts connections *while* it loads SQL;
# pg_isready alone can race the last COPY and analytics-extension scripts.
ready=0
for i in $(seq 1 90); do
  if ! docker compose exec -T db pg_isready -h 127.0.0.1 -U lotlink -d lotlink >/dev/null 2>&1; then
    sleep 2
    continue
  fi
  ready_value="$(docker compose exec -T db psql -X -Atq -U lotlink -d lotlink \
    -c "SELECT CASE WHEN (SELECT count(*) FROM lotlink.documents)=42 AND \
      (SELECT count(*) FROM lotlink_analytics.nhtsa_defect_predictions)=26 \
      THEN 'ready' ELSE 'loading' END" 2>/dev/null || true)"
  if [[ "$ready_value" == 'ready' ]]; then ready=1;break;fi
  sleep 2
done
docker compose logs --no-color db >"$OUT/docker_init_logs.txt" 2>&1 || true
if [[ "$ready" != 1 ]];then
 echo 'Database did not complete initialization/loading. See docker_init_logs.txt; DO NOT reset volume automatically.' >&2
 exit 1
fi
psql_cmd=(docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U lotlink -d lotlink)
# Avoid team rework when an older version already initialized this DEMO volume.
# Only the new analytical suggestion table is refreshed; source rows are untouched.
if ! "${psql_cmd[@]}" < sql/07_refresh_service_analytics.sql >"$OUT/service_analytics_refresh.txt" 2>&1; then
 cat "$OUT/service_analytics_refresh.txt"; echo 'Failed to refresh six proposed service notes.' >&2; exit 1
fi
echo 'Verifying actual PostgreSQL schema, data counts, analytics and four constraints...'
if ! "${psql_cmd[@]}" < sql/06_database_verify.sql >"$OUT/database_verification.txt" 2>&1; then
 cat "$OUT/database_verification.txt";echo 'Database verification failed; inspect logs.' >&2;exit 1
fi
echo 'Running seven cross-location/use-case queries...'
if ! "${psql_cmd[@]}" < sql/04_use_case_queries.sql >"$OUT/use_case_queries.txt" 2>&1; then
 cat "$OUT/use_case_queries.txt";exit 1
fi
echo 'Running EXPLAIN benchmark on an isolated synthetic 127,000-row TEMP table...'
if ! "${psql_cmd[@]}" < sql/05_benchmark_explain.sql >"$OUT/index_benchmark_explain.txt" 2>&1; then
 cat "$OUT/index_benchmark_explain.txt";exit 1
fi
"${psql_cmd[@]}" -At -c 'SELECT version()' >"$OUT/postgres_version.txt"
echo 'PASS: PostgreSQL is running. Execution evidence saved in:'
echo "$OUT"
echo 'Send the folder back for integration into the final report.'
echo 'The timings are for a synthetic benchmark, not actual dealership performance.'
