# LotLink Part III — Quickstart

See `SUBMISSION_README.md` for where everything is. This file explains how to rerun the work.

## Execution status

- **Machine learning:** trained and evaluated locally. `python code/audit_project.py` passes 26 of 26 offline checks.
- **PostgreSQL physical design:** deployed and verified on PostgreSQL 16.15 on 3 December 2026. Logs: `evidence/postgres_20261203T050603Z/`.
- **Azure Machine Learning job:** completed on 3 December 2026 (job `green_prune_lk40gwx00w`). Outputs: `evidence/azure_20261203T064359Z/`.

Check both evidence folders with:

```bash
python code/check_live_evidence.py --postgres evidence/postgres_20261203T050603Z --azure evidence/azure_20261203T064359Z
```

## 1. Rerun the machine learning work (Python)

From the package root in a clean Python environment:

```bash
python -m pip install -r requirements.txt
python code/train_evaluate.py --root .
python code/evaluate_service_history.py --root . --write-import
python code/benchmark_classifiers_extended.py --root .
python code/render_classifier_upgrade_figures.py --root .
python code/build_operational_analysis.py
python code/build_physical_sql.py
python code/audit_project.py
```

Expected results: 923 NHTSA rows → 102 distinct campaigns (76 training, 26 holdout); selected Linear SVM exploratory holdout accuracy 76.9% (20/26) and macro-F1 0.668, versus the logistic baseline's 0.476. The 26-campaign holdout was examined during development, so it is exploratory, not a fresh test. Service-note retrieval uses 19 text notes; 5 same-vehicle queries produce 6 source-linked candidates.

## 2. Deploy the PostgreSQL database

With Docker installed and port 5433 free:

```bash
export LOTLINK_DB_PASSWORD='choose-a-local-demo-password'
bash handoff/01_RUN_POSTGRES.sh
```

This starts PostgreSQL 17 from `docker-compose.yml`, loads the 675 records, runs the verification checks, the seven use-case queries (`sql/04_use_case_queries.sql`) and the index benchmark (`sql/05_benchmark_explain.sql`), and saves logs to a dated `evidence/` folder. The submitted evidence came from running the same SQL scripts on a local PostgreSQL 16.15 server.

To reset the local demo database (deletes its volume): `docker compose down -v`.

## 3. Run the Azure Machine Learning job

With an existing Azure ML workspace and compute cluster:

```bash
AZ_RESOURCE_GROUP=YOUR_RG AZ_ML_WORKSPACE=YOUR_WS bash handoff/02_RUN_AZURE.sh
```

This submits `cloud/azure_ml_job_fast.yml`, which applies the saved models with `code/run_cloud_analytics.py` and downloads the outputs. Manual steps are in `cloud/RUN_IN_AZURE.md`.

All operational records are synthetic; the NHTSA recall text is real public data. Benchmark timings come from a synthetic 127,000-row table and are not production measurements.
