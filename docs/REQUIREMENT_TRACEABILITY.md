# Part IV audit against ProjectPart4.pdf

The assignment is due December 18, 2026, end of day. The following checks cover the six items in Section 2, deliverables in Section 4 and team arrangements in Section 6.

| Requirement | Finding | Evidence |
|---|---|---|
| 2.1 Business cases | Implemented | Report 1, 6–7, 11–12. Service order 128, external campaign screening and sale 64 with trade 10. |
| 2.2 Modeling and application design | Documented | Report 2–7, 10, 14–16. Editable conceptual and logical models, data dictionary, five BPMN processes and application architecture. |
| 2.3 Prior ML module and ongoing source updates | Implemented and tested with historical arrivals | Report 8–9. Independent polling, source validation, SVM inference and actual retraining after the second batch. Candidate tied the baseline. The live fetch published 119 predictions. See Appendix B. |
| 2.4 End-to-end database application | Verified on PostgreSQL 16.2 | FastAPI, SQLAlchemy mappings and transactions, published inference, technician override, manager disposition, trade and service updates. ORM extra credit is at instructor discretion. |
| 2.5 Screenshots, database and ORM optimization | Verified | Report 9–12, 14–16. Direct Chromium captures and PostgreSQL EXPLAIN ANALYZE with buffers in evidence/postgres. Seven SELECTs for request 2 with 19 campaign rows. |
| 2.6 Reference architecture | Documented | Report 2–5, 10 and 13. Business, application, DIKW, infrastructure, delivery approach, accountability, data quality, bias and security. Future controls are distinguished from prototype behavior. |
| Instructor follow-up | Implemented and tested | Report 14–16. Manager ratings, influence, coverage, suitability, outcome with evidence, corrections and cohort filters. See 09_effectiveness.png, focus_feedback.png and ui_check.txt. |
| 4 Word report and one named ZIP | Prepared | Word and companion PDF included. Archive name follows the three authors in the prior report as approved. |
| 4 GitHub link and final materials for Parts I–IV | Open | No confirmed repository URL. Include the correct instructor-accessible link on page 1. history contains one individual Part I example, Part II archive and Part III work. Check the intended final Part I files against the repository. |
| 6 Team and submission | Team approved | The instructor approved Lin, Wang and Sharma as a three-person team. Submit one archive. |

## Section 5 grading review

The report connects the business problem to the data design and includes executed examples. The technical evidence covers the relational store, source files, ORM, retraining gate and transaction handling. The working prototype was tested on two database engines and in a browser. The supporting documentation includes reproduction steps, limitations, design decisions and field definitions. The additional monitoring loop is offered for the instructor’s assessment. No grade or extra credit is assumed.

Neither a fresh live API harvest nor an Azure deployment is specified as an independent Section 2 requirement. The demonstration updates real archived source data in two arrivals. It does not establish commercial benefit.

## Manager review extension

See Appendix A and evidence/management for the current replay. Earlier evidence/postgres and evidence/sqlite folders preserve the baseline. Two new tables reference decision_feedback.request_id. The ORM creates both on startup with DDL privileges. Each new assessment records separate decision and usefulness scores atomically. Older decisions without a decision score are excluded from that mean. One corrective action per rated case can be assigned, completed and assessed once, with free-text evidence. A later impact assessment concerns the corrective action, separately from the original decision outcome. These assessments are self-reported and never used as classifier labels.

The illustrative cutoffs are in lotlink/assessment.py (case flags) and lotlink/web.py (workflow trends). To repeat the browser checks, run python -m scripts.check_management --out evidence/recheck then python -m scripts.check_feedback_ui --out evidence/recheck on a fresh, disposable post-acceptance demo with Playwright Chromium installed. They change requests 1 and 3. The PostgreSQL run used local storage. The verified Azure replay is separate from the local checks.
