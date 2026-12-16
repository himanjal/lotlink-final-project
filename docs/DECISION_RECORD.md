# Architectural decision record

| Choice | Alternatives | Rationale / tradeoff |
|---|---|---|
| Safety-informed transactions and service | Standalone recall dashboard; pricing pivot | Existing proposal and previous models retained; external model affects an actionable review. Pricing is useful but a new structured regression lifecycle and commercially established. |
| External SVM fallback | Label-only rules, other classifier, risk scoring | Official labels take precedence; text-only inputs obtain suggested category. Prior 16-model comparison selected SVM by training CV. Risk scoring has no outcome labels. Rule baseline sufficient for already-labeled rows; no claim of ML superiority over official data. |
| TF-IDF same-vehicle retrieval | Semantic embeddings, Jaccard, LLM | Retain prior model, inspectable sources and chronological constraint. Part III Jaccard tied on synthetic proxy; no independently established superiority. |
| EDA centralized ODS | ETDS replacement, federated queries | Source preservation, consistent identities, aligns EDA slide 3; real source sync outside scope. |
| Additive schema | Replace operational tables; mix real campaigns into fictional recall tables | Preserve 675 records and historical evidence; distinct external revisions and workflow state. |
| PostgreSQL plus blob storage | All files in DB, only blob files | Relational integrity and queryability plus raw provenance. |
| SQLAlchemy | Raw SQL only, Django ORM, Hibernate | Real mappings and transactions, existing Python stack, extra-credit opportunity. |
| FastAPI + server-rendered HTML | Streamlit (earlier plan), Django, React | FastAPI installed in test environment; actual HTTP workflow tests possible without adding frontend build or unavailable framework. Same assignment objective; no need for JS SPA. |
| PostgreSQL 16 and SQLite | Single runtime | PostgreSQL 16.2 verified the target SQL and transactions. SQLite supports a portable demo. |
| Independent polling worker | Synchronous retraining, Kafka, Airflow | Meets asynchronous requirement with minimal complexity. PostgreSQL advisory transaction lock and immutable inputs; no distributed production queue. |
| Conditional retraining, versioned gate | Retrain on every file; overwrite previous model | Avoid learning from missing/predicted labels, duplicate updates and performance regression. Replay gate is small and previously inspected. |
| Historical replay and optional live producer | Invent new labels; claim replay is live collection | Demonstrates actual new-arrival integration with a known original dataset, while separating genuine external updates. |
| Human review state | Automatic sale rejection/approval, VIN confirmation | Model classification does not establish mechanical risk or applicability. Record source evidence and human correction; stale completion guard. |
| BPMN descriptive XML | Workflow engine | Lecture describes graphical notation and programming each activity; engine complexity unnecessary. |
| Indexed joins, no partitioning | Partition/cluster small dataset, per-campaign ORM queries | Actual plan evidence and seven SELECT detail request. Preserve prior benchmark, do not extrapolate production speed. |
| One rating per decision | One rating per campaign | A single decision can rely on 19 campaigns. Request-level scoring prevents disproportionate weight. Model version denotes exposure, not causation. |
| Optional documented follow-up | Treat a deferral or lack of correction as success | The decision and its later assessment have different timestamps and reviewers. An unresolved case contributes no outcome. |
