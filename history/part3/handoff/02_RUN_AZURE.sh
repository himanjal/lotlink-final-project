#!/usr/bin/env bash
# One-command Azure ML submission + execution-evidence download.
# Prereqs: installed 'az' CLI + ml extension, signed-in Azure account,
#         existing workspace and cpu-cluster compute (may incur cloud charges).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if ! command -v az >/dev/null 2>&1; then
  echo 'Azure CLI is not installed. Install Azure CLI, sign in with az login, and rerun.' >&2;exit 2
fi
if ! az account show --query name -o tsv >/dev/null 2>&1; then
  echo 'Azure is not authenticated. Run az login in your OWN account and rerun.' >&2;exit 2
fi
if [[ -z "${AZ_RESOURCE_GROUP:-}" || -z "${AZ_ML_WORKSPACE:-}" ]]; then
 echo 'Before running, set AZ_RESOURCE_GROUP and AZ_ML_WORKSPACE for your existing workspace.' >&2
 echo "Example: AZ_RESOURCE_GROUP='my-group' AZ_ML_WORKSPACE='my-workspace' bash handoff/02_RUN_AZURE.sh" >&2
 exit 2
fi
AZ_ML_COMPUTE="${AZ_ML_COMPUTE:-cpu-cluster}"
if ! az ml compute show --name "$AZ_ML_COMPUTE" -g "$AZ_RESOURCE_GROUP" -w "$AZ_ML_WORKSPACE" >/dev/null 2>&1; then
 echo "Compute '$AZ_ML_COMPUTE' not found or inaccessible. Ask workspace owner to choose/create a small CPU cluster." >&2
 exit 2
fi
NOW="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$ROOT/evidence/azure_$NOW"
mkdir -p "$OUT"
echo "Submitting small cloud BATCH job on $AZ_ML_COMPUTE (cloud compute may incur cost)."
job_name="$(az ml job create --file cloud/azure_ml_job_fast.yml -g "$AZ_RESOURCE_GROUP" -w "$AZ_ML_WORKSPACE" --set "compute=azureml:$AZ_ML_COMPUTE" --query name -o tsv)"
if [[ -z "$job_name" ]]; then echo 'Submission did not return a job name' >&2;exit 1;fi
printf '%s\n' "$job_name" >"$OUT/job_name.txt"
echo "Cloud job: $job_name"
# Job logs, run metadata and artifacts are evidence that cloud processing occurred.
az ml job stream -n "$job_name" -g "$AZ_RESOURCE_GROUP" -w "$AZ_ML_WORKSPACE" >"$OUT/streamed_logs.txt" 2>&1 || true
az ml job show -n "$job_name" -g "$AZ_RESOURCE_GROUP" -w "$AZ_ML_WORKSPACE" -o json >"$OUT/job_metadata.json"
status="$(az ml job show -n "$job_name" -g "$AZ_RESOURCE_GROUP" -w "$AZ_ML_WORKSPACE" --query status -o tsv)"
printf '%s\n' "$status" >"$OUT/status.txt"
if [[ "$status" != 'Completed' && "$status" != 'Succeeded' ]]; then
 echo "Azure job status is '$status'. Review $OUT/streamed_logs.txt and portal logs before claiming completion." >&2
 exit 1
fi
az ml job download -n "$job_name" -g "$AZ_RESOURCE_GROUP" -w "$AZ_ML_WORKSPACE" \
 --output-name analytics_results --download-path "$OUT" >"$OUT/download_log.txt" 2>&1 || {
   echo "Azure run completed but artifact download failed. See $OUT/download_log.txt" >&2;exit 1;
 }
echo "PASS: Azure cloud analytics execution completed; evidence saved at $OUT"
echo 'Send this evidence folder (and a portal screenshot if possible) for final report integration.'
