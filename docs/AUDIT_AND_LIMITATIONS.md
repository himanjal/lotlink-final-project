# Verification record

- PostgreSQL 16.2 ran SQL files 00–03 with the bundled CSV locations, followed by the ORM schema, web application and separate polling worker. See evidence/postgres for the 68 passing checks, browser images, server version, migration check and plans. Evidence uses local file storage.
- SQLite passed the same scenario plus a foreign key audit (69 checks). See evidence/sqlite and evidence/pytest.log for the 14 additional unit checks. The test runner emitted a plugin deprecation warning.
- The earlier run in evidence/local predates feedback. Its exported rows, images, query counts and 54 checks are historical only. Equal sale dates can change the selected trade example across database engines. The current report follows the PostgreSQL run.
- The main replay ends with four eligible decisions, two ratings, one pending follow-up and one supported decision. The separate browser continuation in scripts/check_feedback_ui.py changes disposable data after screenshot capture. Never run either scenario against actual business records.
- The two safety decisions concern vehicle 74. The text-only route used a deliberately masked label and was corrected. The model version identifies the screening run even when a source label governed routing. Comparing versions cannot isolate ML impact.
- A manager can assess a decision once. The follow-up requires evidence and may be submitted once. Reviewer names are simulated. Staff authentication, independent validation and production audit privileges remain future work.
- The Azure replay passed 68/68 checks. A separate live run published dataset 2. See Appendix B. No VIN eligibility, mechanical clearance, financial benefit, or real-world effectiveness is inferred.
- See REQUIREMENT_TRACEABILITY.md for outstanding GitHub and prior materials checks.

## Manager review extension

See Appendix A and evidence/management for the current replay. Earlier evidence/postgres and evidence/sqlite folders preserve the baseline. Two new tables reference decision_feedback.request_id. The ORM creates both on startup with DDL privileges. Each new assessment records separate decision and usefulness scores atomically. Older decisions without a decision score are excluded from that mean. One corrective action per rated case can be assigned, completed and assessed once, with free-text evidence. A later impact assessment concerns the corrective action, separately from the original decision outcome. These assessments are self-reported and never used as classifier labels.

The illustrative cutoffs are in lotlink/assessment.py (case flags) and lotlink/web.py (workflow trends). To repeat the browser checks, run python -m scripts.check_management --out evidence/recheck then python -m scripts.check_feedback_ui --out evidence/recheck on a fresh, disposable post-acceptance demo with Playwright Chromium installed. They change requests 1 and 3. The PostgreSQL run used local storage. The verified Azure replay is separate from the local checks.
