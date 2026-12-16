# LotLink | Part IV integrated dealership application

 
**Quick start** — Use Python 3.12 or 3.13. Install requirements-local.txt inside a virtual environment, then run `bash scripts/demo.sh` from this folder. Open http://127.0.0.1:8501 after the replay finishes. The local FastAPI application includes its image, CSS and JavaScript. No cloud account is needed. Search #8, open its vehicle history, or filter the queue using the chart legend.
**Status: final project submission (Parts I–IV), Fall 2026.** Team: James Lin, Emily Wang, Himanjal Sharma. This package contains the complete Part IV implementation, the consolidated Word report, local evidence and the unchanged Part III baseline. The classroom prototype integrates synthetic dealership operations with separately maintained real NHTSA source data. It is not a VIN recall lookup, mechanical diagnosis, vehicle valuation or production authorization system.

## Project parts

| Part | Where it lives |
|---|---|
| I. Data modeling (individual) | `history/part1/` |
| II. Logical schema and data lake | `history/part2/` |
| III. Physical database and ML model | `history/part3/` |
| IV. End-to-end application (this folder) | `lotlink/`, `sql/`, `scripts/`, `diagrams/`, `docs/`, `evidence/` |

## Navigation

| Location | Contents |
|---|---|
| `LotLink_Final_Report.docx` | Consolidated report; PDF companion |
| `lotlink/` | Web application, ORM mappings, workflows, storage adapters, ML and independent ingestion worker |
| `sql/` | Original PostgreSQL DDL and optimization; generated Part IV physical extension |
| `diagrams/` | Editable BPMN, DOT/SVG and PNG architecture, ERD views and data dictionary |
| `data/`, `models/` | Synthetic operations, real external snapshot, original and replay model artifacts |
| `evidence/postgres/`, `evidence/sqlite/` | Current checks, plans and browser evidence. The local subfolder is historical. |
| `history/part1/` | Part I individual data-modeling submissions (report and ERD), one folder per team member |
| `history/part2/` | Part II team submission: report, reference architecture, data lake sample and models |
| `history/part3/` | Part III team submission: PostgreSQL physical design, ML training and Azure ML evidence |
| `docs/` | Deployment, decisions, requirement traceability and audit boundaries |

## Local reproducibility (Python 3.13)

Run in a clean virtual environment from the project root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-local.txt
python -m pytest -q
bash scripts/run_local.sh
```

The last command starts the web server and an independent polling worker, stages two batches from the original real NHTSA snapshot, executes HTTP requests and database assertions, exports evidence, and stops the processes. It prints the runtime directory and evidence path. The replay is intentionally historical, not a fresh external collection. For the same post-test UI, set `LOTLINK_STATE` to the printed path, `DATABASE_URL=sqlite:///$LOTLINK_STATE/lotlink.db`, `BLOB_BACKEND=local`, `LOTLINK_REPLAY=1`, and run `python -m uvicorn lotlink.web:app --host 127.0.0.1 --port 8501`. Open http://127.0.0.1:8501. Use fresh state for acceptance reruns; do not re-run the mutating acceptance script on a populated run.

## Interactive decision demo

After installing requirements-local.txt, run `bash scripts/demo.sh` instead of run_local.sh for a fresh, populated demo that stays open. Use a free port 8501. When the readiness message appears, visit http://127.0.0.1:8501/effectiveness and stop the demo with Ctrl+C.

1. Confirm four eligible decisions and two ratings. Filter to Includes ML and open request 2. Compare the corrected routing suggestion with the manager's deferral and later rationale.
2. Reset the filters. Open unrated request 3 and rate usefulness 5 and decision suitability 4. Both averages become 3.67. Until later evidence is recorded the supported share remains 1/1.
3. For a fictional negative example, record an unsupported outcome and describe the basis. The dashboard now shows 1/2 supported. See docs/AUDIT_AND_LIMITATIONS.md for interpretation.

4. Under Management review, open request 1 and assign a data review to a named owner. Record what was done, then record impact when comparison evidence is available. The two original decisions average 3.50/5 for suitability and 3.00/5 for usefulness before step 2.
5. A flag is a prompt to investigate. See Appendix A for demo thresholds. No action retrains the model or sends a notification. Names are simulated and local demo state is temporary.

## PostgreSQL and report

For a fresh PostgreSQL database see docs/DEPLOYMENT.md. Local storage works without Azure by setting BLOB_BACKEND=local and leaving cloud credentials empty. A previously initialized Part IV PostgreSQL database can use sql/09_upgrade_feedback.sql before restarting the updated app. The upgrade preserves prior requests. Do not replay acceptance into existing data.

The report uses evidence/postgres. Run `python -m scripts.build_report --github-url https://github.com/OWNER/REPOSITORY` with the actual repository to insert the link, then export the Word file to PDF again. The report also reads the verified Azure replay from evidence/team_live. Diagram regeneration requires Graphviz and CairoSVG in addition to local requirements.

The requirement audit is in docs/REQUIREMENT_TRACEABILITY.md. Never commit private credentials or .env files.

## Part IV cloud evidence

The two evidence directories correspond to separate runs. The PostgreSQL 16.16 and Azure Blob Storage replay passed 68 checks. The subsequent live fetch published 221 rows and 119 campaign predictions after a zero-result lookup initially stopped the run. See Appendix B and evidence/team_live_fetch/OUTCOME.txt. The portal images omit the account header for privacy.

The bundled fetcher implements the behavior described by Emily Wang. The uploaded evidence contained the diagnostic and runtime logs but no source patch. The repository version was tested offline against the captured responses. The cloud run used the teammate's copy. Keep both evidence folders when rebuilding the report.
