# Part III Azure analytics execution evidence

- **Executed by:** Emily Wang
- **Workspace / subscription (non-secret identifiers):** Azure ML workspace `lotlink-ml`, resource group `lotlink`, region East US, Azure subscription 1
- **Azure ML job name / run ID:** `green_prune_lk40gwx00w` (display name `lotlink-batch-analytics-verified-models`, experiment `lotlink-part3-hybrid-analytics`)
- **UTC start and completion times:** submitted 2026-12-03 06:44:24 UTC; run started 06:55:58 UTC and ended 06:58:23 UTC (duration 2 min 25 s). Local time (PT): Dec 2, 2026, 10:44 to 10:58 PM.
- **Compute target / VM size / environment:** Azure ML compute cluster `cpu-cluster`, Standard_DS3_v2 (4 cores, 14 GB), min 0 / max 1 node, dedicated; environment image `mcr.microsoft.com/azureml/openmpi4.1.0-ubuntu22.04` with `conda_fast.yml` (Python 3.11, scikit-learn 1.8.0)
- **Job outcome / status:** Completed (job_metadata.json `status: Completed`; portal screenshot attached)
- **Submitted YAML / config version:** `cloud/azure_ml_job_fast.yml` from `lin_wang_sharma_p3_su26_v2.zip`; command `python code/run_cloud_analytics.py --root . --out ${{outputs.analytics_results}}`
- **Log file / job link:** `job_metadata.json`, `streamed_logs.txt`, `download_log.txt` (job link recorded in job_metadata.json, private to the workspace)
- **Original text classifier result artifacts:** not rerun (fast job applies the saved models; no retraining)
- **Upgraded 16-candidate benchmark result artifacts:** not rerun in Azure; results are from the local run
- **Selected SVM model and 26-campaign exploratory result:** recomputed in Azure: macro-F1 0.668, accuracy 0.769 (20 of 26); all 26 cloud predictions matched the saved local predictions (`nhtsa_26_holdout_recomputed.csv`). Exploratory: this holdout was inspected during development. 102-campaign predictions are in-sample demonstrations.
- **Service-note retrieval metrics:** 19 text notes; 5 same-vehicle history queries with 6 candidate pairs; top note shared the concern code in 4 of 5 (3 top results crossed dealerships); vehicle 8 query (service order 2) retrieved service order 1 (similarity 0.317). On the 17-query proxy, TF-IDF and Jaccard both scored 17/17 top-1, so no lift over lexical matching is claimed.
- **Local audit reproduced inside cloud job?** The job reproduced the saved holdout predictions and the headline metrics; it did not rerun the 26-check local audit.
- **Export path for metrics/models/figures:** job output `analytics_results` (data asset `azureml_green_prune_lk40gwx00w_output_data_analytics_results:1`), downloaded to `evidence/azure_20261203T064359Z/named-outputs/analytics_results/` (8 files)
- **Screenshot filenames and any execution errors/fixes:**
  - Screenshot: Azure ML studio job page showing status Completed (`azure_ml_job_completed.png`).
  - Cloud Shell was initially set to a different subscription (SPS Shared Services); switched with `az account set` to Azure subscription 1.
  - `02_RUN_AZURE.sh` exited while the job was still `Preparing`, because `az ml job stream` failed with `binascii.Error: Incorrect padding` (an Azure CLI log-streaming error, recorded in `streamed_logs.txt`). The job itself ran and completed. The remaining steps (job metadata, status, output download) were run manually with the same `az ml job show` and `az ml job download` commands the script uses, so `job_metadata.json`, `status.txt` and `download_log.txt` come from those manual commands.
  - The job runs on input snapshots packaged with the job (not a direct read from the Part II Blob lake).

`code/check_live_evidence.py --azure` result: PASS (remote job status Completed, service evaluation verified, saved predictions verified).
