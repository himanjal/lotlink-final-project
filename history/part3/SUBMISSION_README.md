# LotLink – Database Systems Project Part III submission

**Team:** James Lin, Emily Wang, Himanjal Sharma · CSCI-GA.2433-001 · Prof. Jean-Claude Franchitti

## Start here

| What | Where |
|---|---|
| Report (Word and PDF) | `LotLink_PartIII_Team_Report.docx`, `LotLink_PartIII_Team_Report.pdf` |
| Physical database model (PostgreSQL DDL, load, physical design, queries, benchmark) | `sql/00_lotlink_schema.sql` … `sql/07_refresh_service_analytics.sql` |
| Live database run evidence | `evidence/postgres_20261203T050603Z/` |
| Azure Machine Learning run evidence | `evidence/azure_20261203T064359Z/`, `figures/azure_ml_job_completed.png` |
| Trained ML models | `models/` (fitted artifacts), `code/train_evaluate.py`, `code/benchmark_classifiers_extended.py`, `code/evaluate_service_history.py` |
| Model results | `outputs/` (metrics JSON, predictions, candidate notes) |
| Workflow and architecture diagrams | `figures/` (PNG), `workflow/` (Graphviz `.dot` and draw.io sources) |
| Cloud analytics job definition | `cloud/azure_ml_job_fast.yml`, `code/run_cloud_analytics.py` |
| Data used | `data/` (synthetic operational CSVs, NHTSA extract, service notes) |

## Execution status

- **Machine learning:** trained and evaluated locally; `code/audit_project.py` passes 26 of 26 checks.
- **PostgreSQL physical design:** deployed and verified on a local PostgreSQL 16.15 server on 3 December 2026 with the SQL scripts in `sql/`. All 675 operational records loaded; every verification check passed; the seven use-case queries and the index benchmark ran. `python code/check_live_evidence.py --postgres evidence/postgres_20261203T050603Z` returns PASS. The `docker-compose.yml` file runs the same scripts on PostgreSQL 17.
- **Azure Machine Learning job:** completed on 3 December 2026 (job `green_prune_lk40gwx00w`, workspace `lotlink-ml`, compute `cpu-cluster`). All 26 holdout predictions matched the saved local predictions. `python code/check_live_evidence.py --azure evidence/azure_20261203T064359Z` returns PASS.

All operational records are synthetic. The NHTSA recall text is real public data. Benchmark timings come from a synthetic 127,000-row table and are not production measurements.
