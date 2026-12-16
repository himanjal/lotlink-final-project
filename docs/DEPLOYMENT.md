# Reproducible PostgreSQL and Azure deployment

Use only authorized private resources, a clean runtime, and a **new** replay namespace. The previous Azure ML run is Part III evidence, not proof of this new integration. PostgreSQL 16 is chosen to align the runtime major version with the measured 16.15 Part III run; record the actual patch release. Docker must be running; ports 8501 and 5433 must be available. Confirm the exact private Azure container holding the original lake paths. Use an authorized, narrowly scoped, temporary credential with list/read/create/write permissions. No secrets in reports, chats, shell output or GitHub. Azure storage or compute can incur costs.

## A. Verify the integrated replay on the target stack

From the project root, copy `.env.example` to `.env`. Set a fresh alphanumeric database password, `LOTLINK_REPLAY=1`, a unique `LOTLINK_RUN_NAMESPACE`, `BLOB_BACKEND=azure`, actual `AZURE_CONTAINER`, and actual Azure account URL plus credential (SAS, connection string or supported service principal environment variables). Verify the source snapshot exists at `raw/external/nhtsa_recalls_sample.csv` and the original note paths exist as recorded in `data/raw/synthetic/documents.csv`. Never replace the original source blobs. Use a new Compose project name if a previous demo exists.

```bash
mkdir -p evidence/team_live
docker compose -p lotlink_p4_demo up -d --build
docker compose -p lotlink_p4_demo ps
# Wait until app and worker are running and init has exited successfully.
docker compose -p lotlink_p4_demo exec -T app python -m scripts.acceptance --out /app/evidence/team_live | tee evidence/team_live/acceptance.log
docker compose -p lotlink_p4_demo exec -T app python -m scripts.optimization --out /app/evidence/team_live/optimization.json
docker compose -p lotlink_p4_demo exec -T db psql -U lotlink -d lotlink -c 'select version();' > evidence/team_live/postgres_version.txt
docker compose -p lotlink_p4_demo logs --no-color app worker > evidence/team_live/runtime.log
```

Inspect acceptance.json: database PostgreSQL, storage azure, historical_replay true, 68/68 checks. This tests direct reads from the private lake, publication and note storage on Azure, PostgreSQL transactions and an independent worker. Review logs privately for secrets before sharing. The local evidence demonstrates expected behavior, not guaranteed PostgreSQL/Azure results; fix any failure rather than mark a check passed. Use a new Compose project and namespace for clean retries. Do not delete original data or existing volumes. `docker compose -p lotlink_p4_demo stop` stops the run without deleting its database.

## B. Direct application captures

While the run remains active, open http://127.0.0.1:8501. The forms change persistent state; the acceptance script has already created completed examples. Capture the actual pages using your browser or Python with the local dev requirements:

```bash
python -m playwright install chromium
python -m scripts.capture_browser --evidence evidence/team_live
```

If browser automation is unavailable, manually capture the overview, vehicle 8 history, service request, external review, trade request, pipeline, queue and uploaded note; use actual request IDs in acceptance.json. Preserve these images and the exact environment/version. No mock screenshots.

## C. Genuine ongoing external updates (separate from replay)

The optional producer fetches official NHTSA year/make/model campaign data for the synthetic roster, retains the original API response and publishes validated CSV to Azure. It does not verify VINs. Do not run it in replay mode. The original 102-campaign refit artifact is the live-mode bootstrap; the gate excludes new evaluation campaigns from training. A new source batch may legitimately produce no new eligible labeled data, so retraining can be deferred. Never claim a new independently evaluated model from replay data.

Stop the demo without deleting it. Change `.env` to `LOTLINK_REPLAY=0`, keep authorized Azure settings, and use a fresh project with an authorized isolated lake prefix or a clean dedicated container with the original source data copied by the authorized steward. `part4/live/incoming` is intentionally separate from replay; existing live input there can be picked up by the worker. Seed the baseline and execute the fetcher:

```bash
docker compose -p lotlink_p4_live up -d --build
docker compose -p lotlink_p4_live exec -T app python -m lotlink.pipeline --path raw/external/nhtsa_recalls_sample.csv
docker compose -p lotlink_p4_live exec -T app python -m lotlink.fetch_nhtsa
```

Inspect the pipeline page and logs; save actual source response lineage, counts and outcome (new data, unchanged data, rejected or deferred retraining). If network/API access fails, document that limitation. For recurring daily collection, `docker compose -p lotlink_p4_live --profile live-fetch up -d fetcher`. The independent worker polls on a short interval for classroom demonstration. Keep these results in a separate evidence directory; do not overwrite replay results. See Appendix B for the separate team run.

## D. Repository and final report

Create an authorized GitHub repository and ensure the professor/grader can access it. Inspect historical artifacts and logs for identifiers or sensitive information before publication; keep private if needed. `.gitignore` excludes `.env` and runtime files, but inspect staged files independently. Include source, diagrams, prior-stage artifacts, data/model evidence, docs and final report, subject to access/licensing and course rules. The available Part I individual example is included; confirm whether other individual Part I submissions should also be added.

Once A and B pass and the URL is accessible, run on the host (not inside the app image):

```bash
python -m scripts.build_report --github-url https://github.com/OWNER/REPOSITORY --live-evidence evidence/team_live
```

Use the real URL. Add actual live-fetch results and direct deployment screenshots to the report where appropriate; do not silently replace historical local evidence. Review all Word pages and regenerate PDF. The builder includes a supplementary live paragraph only after a complete passing PostgreSQL/Azure acceptance file and version/plan evidence exist. Recheck any claims that changed after deployment. Rebuild the package manifest after all changes; verify the GitHub link with grader access. Submit only then under `lin_wang_sharma_final-project_fa26.zip` for the approved three-person team. Keep internal team task instructions out of the professor-facing report.
