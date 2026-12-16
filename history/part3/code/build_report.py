# ARCHIVED GENERATOR: source for an earlier report draft, NOT the current professor-verified report.
# The current hand-edited DOCX is LotLink_PartIII_Team_Report.docx; do not regenerate it with this script.
"""Author LotLink Part III technical report with source-based, reproducible results."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parents[1]
read=lambda n:json.loads((ROOT/'outputs'/n).read_text())
clf=read('recall_classifier_metrics.json')
ret=read('service_similarity_metrics.json')
ops=read('synthetic_operational_summary.json')
audit=read('part3_local_audit.json')
D=Document(); sec=D.sections[0];sec.top_margin=Inches(.67);sec.bottom_margin=Inches(.64);sec.left_margin=Inches(.72);sec.right_margin=Inches(.72)
styles=D.styles
normal=styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(11)
normal.paragraph_format.space_after=Pt(5);normal.paragraph_format.line_spacing=1.13
for name in ['Title','Subtitle','Heading 1','Heading 2','Heading 3']:
 s=styles[name];s.font.name='Times New Roman';s.font.size=Pt(11);s.font.bold=True
 s.paragraph_format.space_before=Pt(10 if name!='Heading 3' else 5);s.paragraph_format.space_after=Pt(4)
# footer with running page
footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=footer.add_run('LotLink Part III  |  Lin, Wang, Sharma  |  Page ');r.font.name='Times New Roman';r.font.size=Pt(9)
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)

def p(text='', boldlead=None):
 x=D.add_paragraph()
 if boldlead and text.startswith(boldlead):x.add_run(boldlead).bold=True;x.add_run(text[len(boldlead):])
 else:x.add_run(text)
 return x

def heading(t, level=1):return D.add_heading(t,level=level)

def bullet(t):return D.add_paragraph(t,style='List Bullet')

def numbered(t):return D.add_paragraph(t,style='List Number')

def table(headers,rows,widths=None):
 t=D.add_table(rows=1,cols=len(headers));t.style='Table Grid';t.alignment=WD_TABLE_ALIGNMENT.CENTER
 for i,h in enumerate(headers):
  cell=t.rows[0].cells[i];cell.text=str(h)
  for rr in cell.paragraphs[0].runs:rr.bold=True
 for row in rows:
  cells=t.add_row().cells
  for i,v in enumerate(row):cells[i].text=str(v)
 for row in t.rows:
  for cell in row.cells:
   cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP
   for pg in cell.paragraphs:
    pg.paragraph_format.space_after=Pt(1)
    for run in pg.runs:run.font.name='Times New Roman';run.font.size=Pt(9.5)
 if widths:
  for i,w in enumerate(widths):
   for row in t.rows:row.cells[i].width=Inches(w)
 D.add_paragraph('')
 return t

def fig(file, caption, width=6.5):
 pp=D.add_paragraph();pp.alignment=WD_ALIGN_PARAGRAPH.CENTER
 pp.add_run().add_picture(str(ROOT/'figures'/file),width=Inches(width))
 c=D.add_paragraph(caption);c.alignment=WD_ALIGN_PARAGRAPH.CENTER
 for rr in c.runs:rr.italic=True;rr.font.size=Pt(9)

def pagebreak():D.add_page_break()

heading('LotLink – Database Systems Project Part III',1)
p('Logical Schema Optimization and Machine Learning Model Creation')
p('CSCI-GA 2433-001  |  Prof. Jean-Claude Franchitti  |  Lin, Wang, Sharma')
p('Working implementation draft for team review  |  30 November 2026  |  Assignment deadline: 3 December 2026')
p('Evidence status: ML models were trained and evaluated locally; PostgreSQL deployment and Azure cloud analytics execution remain pending and must be completed and verified before final submission.')

heading('1. Executive overview')
p('LotLink remains the same solution established in the original proposal: it connects customer and vehicle histories that originated in separate systems across three dealerships, without removing the underlying source records. Our Part II design separated vehicle identities from inventory stays, consolidated customer profiles from source entries, and operational records from the original invoices and technician notes in Azure. Part III takes this existing hybrid model into physical database design and adds analytics on unstructured text. This project is not a new standalone recall application or an automated diagnosis system.')
p('The current package contains a deployment-ready PostgreSQL 17 setup for the existing 13-table operational model, a selectively materialized inventory reporting view, a separate analytical-results schema for NHTSA categories and service suggestions, a trained NHTSA text classifier, a service-note retrieval experiment, and diagrams showing how technicians might use these outputs. The two machine learning workflows were run on the supplied datasets, with evaluation files and saved model artifacts. The database and cloud services cannot be reported as deployed until the team actually runs them.')

heading('2. Direct mapping to the Part III requirements')
table(['Requirement in specification','LotLink deliverable','Evidence status'],[
 ('§2.1 Physical database design and deployment','PostgreSQL 17 schema, 13-table data load, indices, materialized view; Docker Compose; SQL benchmark','Design ready; live deployment pending'),
 ('§2.2 Workflow-based application use cases','Service-history workflow, vehicle transfer/customer/recall SQL uses, proposed application responsibilities','Documented; app not required'),
 ('§3.1 Refine use cases and assess time horizons','Preserved cross-lot history, duplicate customers, inventory aging, recurring maintenance, recall screening','Documented'),
 ('§3.2 Select and train ML on unstructured data','Campaign-level NHTSA component classifier and synthetic technician-note text similarity','Both trained locally; metrics included'),
 ('§3.3 Develop data lake / feed results into EDA','Proposed analytics schema for NHTSA classifier results, hashes, lineage, output CSVs','Local artifact generated; Azure analytics upload pending'),
 ('§3.4 Extend reference architecture','Updated architecture diagram, DIKW, privacy, human review','Documented'),
 ('§3.5 Use public cloud analytics services','Azure Machine Learning command-job template, conda env and runbook','Job prepared; actual Azure ML execution pending'),
 ('§4 One ZIP with physical model, ML model(s), report','Project package with SQL, trained joblib files, datasets, scripts, figures, report','Packaged as draft')
],[1.9,3.0,1.6])
p('The assignment continues to use an insurance quotation example. For the professor-approved dealership topic, we replace that workflow with comparable dealership operations: returning-customer review, cross-location servicing, transfers, and recall screening. A user-facing application is not required by the specification.')

heading('3. Continuity with the Part II solution')
table(['Project foundation','Part II established'],[
 ('Operations','3 fictional dealerships; 6 modeled source systems; 7 core requirements; 15 business rules (BR1–BR15)'),
 ('Operational data','13 tables; 112 mapped attributes; 25 foreign-key roles; 675 synthetic records'),
 ('Unstructured data','42 supporting documents; NHTSA real external extract of 923 rows from 102 campaigns'),
 ('Validation','106 checks in the team validator; 722 schema-conformance checks in the integration audit'),
 ('Cloud storage','Private Azure data lake, separate raw/unstructured/metadata zones, 59 catalogued file SHA-256 validations'),
 ('Implementation boundary','Azure data lake implemented; PostgreSQL operational database was designed but not deployed in Part II')
],[1.6,4.9])
p('Part III preserves the original operational model. The new NHTSA prediction and prior-service suggestion tables belong to a separate lotlink_analytics schema; it does not change the 13 operational tables or imply real recall matches against fictional vehicle VINs.')

heading('4. Physical PostgreSQL design')
heading('4.1 Implementation artifacts',2)
p('The same aligned DDL from Part II is provided as sql/00_lotlink_schema.sql. The load file sql/01_load_data.sql performs PostgreSQL COPY imports in foreign-key-safe order and resets identity sequences after importing explicit identifiers. The Docker Compose file provides a reproducible PostgreSQL 17 server bootstrap, binding only to localhost on port 5433. Running this bootstrap is still a separate required execution step.')
p('The physical extension in sql/02_physical_extensions.sql adds a materialized inventory-stay reporting view and an analytics results table. The inventory view records days per stay using the frozen sample as-of date, 15 November 2026; it is not a current-day operational measure. Model predictions from the independent test set have an import file in sql/03_load_analytics.sql.')
heading('4.2 Index, materialization, partitioning and clustering decisions',2)
table(['Physical technique','Decision and rationale'],[
 ('Composite B-tree indexes','Retain existing indices on service_orders(vehicle_id, opened_on), inventory_records(dealership_id, arrival_date) and sales(customer_id, sale_date). These correspond to vehicle history, inventory, and customer lookup.'),
 ('Partial unique indexes','Retain one open inventory stay per VIN-based vehicle and at most one pending/completed sale per inventory stay. These enforce BR2 and the sale-uniqueness aspect of BR5.'),
 ('Selective materialization','Materialize inventory days by dealership and stay for the frozen sample, avoiding repeated date calculations for illustrative management reports. Refreshing and as-of date handling must be redesigned for live data.'),
 ('Partitioning','Not used: 675 total synthetic operational rows are too small to justify partitions or maintenance overhead. Would reconsider for much larger historical service/order volumes.'),
 ('CLUSTER','Not used: one-time table reordering has little demonstrated benefit with this small dataset. No physical access pattern justifies a claim yet.'),
 ('Performance tests','sql/05_benchmark_explain.sql tests a 127,000-row temporary synthetic expansion of service_orders before/after an index; output must be collected from a real PostgreSQL run.')
],[1.7,4.8])
heading('4.3 Business rules and integrity boundaries',2)
p('The proposed DDL retains the foreign keys, VIN uniqueness, permissible states, departure date constraints, and partial unique indexes already reconciled with the Part II dataset. BR4 vehicle transfer matching and BR15 odometer chronology still need validation across multiple rows; foreign keys do not enforce these rules by themselves. BR8 customer matching requires human review, BR11 checks actual Azure object existence and hashes, and BR13 prevents a make/model/year match from being treated as verified VIN evidence. The MERGED customer status still lacks merged_into_customer_id and should not be presented as a completed merge workflow.')

heading('5. Workflow-based application design')
p('The original proposal already included the central example of a vehicle receiving service at different locations, where staff may not realize a problem has recurred. The workflow below translates that existing requirement into database, document retrieval, and decision-support steps. It does not require a deployed user interface in Part III.')
fig('service_concern_review_workflow.png','Figure 1. Proposed cross-lot recurring service concern review. The final judgment remains with dealership staff.',width=3.6)
p('To adapt the professor’s insurance-quotation example to the approved dealership project, a second workflow follows a customer requesting a vehicle purchase with a trade-in appraisal. Staff verify or separately maintain the customer identity, check the vehicle’s InventoryRecord, present terms, and create a Sale and optional TradeIn only if the offer is accepted. The schema does not currently contain a standalone Quote table, so the pre-sale offer is described as a business process rather than falsely claimed as a persisted quote.')
fig('trade_in_quote_to_sale_workflow.png','Figure 2. Customer trade-in offer and sale workflow, consistent with the existing customer, sale, trade-in and inventory tables.',width=3.45)
p('A comparable inventory workflow records the departure from the sending lot and the new stay at the receiving lot. Customer review preserves source entries until a match decision is made. Recall screening maintains a POTENTIAL status until a legitimate VIN-specific check occurs. Those operations remain in the same 15-rule business framework from Part II.')

heading('6. ML experiment A: automotive defect text classification')
heading('6.1 Data preparation and evaluation safeguards',2)
p('The real NHTSA reference extract contains 923 affected make/model/year rows, but only 102 distinct recall campaign numbers and 102 distinct defect descriptions. Training and testing on all 923 rows with a random record-level split would leak repeated campaign descriptions into both partitions. We therefore deduplicated by CAMPNO before training and reserved a stratified 26-campaign holdout, leaving 76 unique campaigns for model selection and training.')
p('The target is a five-category, explicitly defined aggregation of the NHTSA COMPNAME taxonomy: POWERTRAIN_FUEL, OCCUPANT_SAFETY, EQUIPMENT_BODY_VISIBILITY, CHASSIS_BRAKES, and ELECTRONICS_ASSISTANCE. Only the free-text DESC_DEFECT was used as model input. The COMPNAME label was not included as an input feature, and no synthetic vehicle VINs were used as training labels.')
table(['Category','Independent campaigns'],[(k,v) for k,v in clf['label_counts'].items()],[3.8,2.7])
heading('6.2 Models and selection',2)
p('All candidate models use a term-frequency/inverse-document-frequency (TF-IDF) representation with English stopword removal and unigrams/bigrams. Candidates were the majority-class baseline, multinomial Naive Bayes, class-balanced logistic regression, and a class-balanced linear support vector classifier. We compared mean macro-F1 from five stratified folds on the 76 training campaigns only. The holdout set was used once to evaluate the selected model. This reduces, but does not remove, uncertainty caused by the small dataset.')
table(['Candidate','Mean training-CV macro-F1','CV standard deviation'],[
 (name,format(val['cv_macro_f1_mean'],'.3f'),format(val['cv_macro_f1_std'],'.3f')) for name,val in clf['cv_by_model'].items()],[2.7,2,1.8])
fig('recall_cv_model_comparison.png','Figure 3. Five-fold training-set cross-validation only; no holdout tuning.',width=5.7)
heading('6.3 Actual held-out results',2)
p(f"Class-balanced logistic regression was selected. On {clf['holdout_campaigns']} independent held-out campaigns, accuracy was {clf['holdout_accuracy']:.3f} and macro-F1 was {clf['holdout_macro_f1']:.3f}, versus {clf['dummy_holdout_macro_f1']:.3f} macro-F1 for the majority-class baseline. These are actual locally executed results, not anticipated scores. The holdout is small and results should not be used to infer production performance on arbitrary recall data or service notes.")
rows=[]
for k in sorted(clf['label_counts']):
 r=clf['classification_report'][k]
 rows.append((k,f"{r['precision']:.2f}",f"{r['recall']:.2f}",f"{r['f1-score']:.2f}",int(r['support'])))
table(['Category','Precision','Recall','F1','Holdout n'],rows,[2.7,1,1,0.9,0.9])
fig('recall_confusion_matrix.png','Figure 4. Holdout confusion matrix. Electronics/assistance recall performance is especially weak.',width=6.2)
p('The model performs poorly on ELECTRONICS_ASSISTANCE (F1 of 0 on three independent holdout campaigns). Therefore, it should not be used to make autonomous safety judgments or decide whether a specific VIN is affected. At most it provides preliminary component categorization for human inspection; real recall applicability requires a separate authoritative VIN-level source.')

heading('7. ML experiment B: recurring technician-note retrieval')
heading('7.1 Why this task fits LotLink',2)
p('The proposal described a recurring maintenance problem being treated as routine because the earlier repair was recorded at another dealership. The relational model solves identity and document location, but not the problem of different free-text wording. The additional retrieval model tries to rank relevant older notes for a staff member to inspect.')
p('From 20 service-related documents, 19 are usable text notes and one is a PDF technician report. To avoid obvious answer leakage, the retrieval text includes only Inspection, Observations, and Work performed / recommendation fields; record headers, the explicit concern label, and cross-location “repeat” clues were excluded. We fit TF-IDF on those 19 synthetic notes and compared their cosine similarities.')
heading('7.2 Proxy evaluation and vehicle example',2)
p(f"Of the 19 notes, {ret['eligible_queries_with_same_category_peer']} have at least one other note with the same structured concern_code. Leave-one-out top-one agreement with that code was {ret['proxy_precision_at_1']:.3f}; average Precision@3 was {ret['proxy_precision_at_3']:.3f}; the corresponding random-peer same-category probability was {ret['random_peer_same_category_probability']:.3f}. This is a weak proxy rather than a manually labeled retrieval benchmark, and the generated notes reuse formulaic language, so the result is not a reliable estimate for real dealership text.")
m=ret['vehicle8_prior_service_matches'][0]
p(f"For the existing fictional Honda CR-V example, the note for service order 2 at Jersey City (15 January 2026) retrieves an earlier note from service order {m['prior_service_order_id']} at Brooklyn (4 October 2025). Its TF-IDF cosine similarity is {m['similarity']:.3f}. The system only surfaces prior evidence; it cannot determine whether the same defect truly recurred or prescribe a repair.")
fig('service_note_category_counts.png','Figure 5. Synthetic technician-note sample by structured concern category.',width=5.7)

heading('8. Illustrative operational analytics')
p('The database also supports descriptive questions without machine learning. For the fictional sample, inventory time in stock can be computed from arrival and departure dates; an open stay is measured up to the snapshot date of 15 November 2026. Values should not be generalized beyond the generated dataset.')
table(['Dealership','Inventory stays','Mean days','Median days'],[(r['dealership_name'],r['inventory_stays'],r['mean_days'],r['median_days']) for r in ops['inventory_summary']],[2.5,1.2,1.3,1.5])
fig('synthetic_inventory_aging.png','Figure 6. Synthetic inventory aging by dealership (not a live business KPI).',width=5.8)
p('The same event history supports the original service scenario, customer source-record investigation, and recall screening. The SQL file sql/04_use_case_queries.sql contains examples of those queries. Additional analytical tables are not evidence of a production deployment.')

heading('9. Analytics integration, reference architecture, and DIKW')
fig('part3_reference_architecture.png','Figure 7. LotLink Part III architecture, explicitly distinguishing implemented and pending components.',width=6.55)
p('Data remains in original Azure raw and unstructured zones. PostgreSQL is intended to provide validated, structured identities and transaction joins. The new analytical outputs may be recorded under lotlink_analytics, with NHTSA categories attributed to source_system_id=6 and earlier-service suggestions linked to their two ServiceOrder IDs, model version and review status. The 26-record holdout prediction file demonstrates this design while maintaining separation from synthetic recall applicability. The source document and original campaign remain traceable.')
p('The DIKW progression is: raw technician observations and NHTSA defect descriptions (data); joined vehicle histories and provisional issue categories (information); human-reviewed understanding of recurring concerns or recall relevance (knowledge); and service or inventory decisions by authorized staff (wisdom). The final decision is intentionally not stored as an unreviewed model verdict.')
heading('9.1 Short-, medium-, and long-term use cases',2)
table(['Horizon','Business value','How it would be evaluated'],[
 ('Short','Retrieve prior vehicle history and document paths with SQL; surface likely relevant prior notes','Query correctness, missing-document rate, expert review of retrieved notes'),
 ('Medium','Classify incoming automotive descriptions, support prioritized service follow-up, improve inventory-age summaries','Macro-F1 and per-class F1, retrieval relevance labels, human review burden'),
 ('Long','Scale ingestion across additional dealerships; monitor drift; incorporate real VIN recall verification; improve stocking decisions','Historical holdout validity, drift measures, measured decision outcomes, audit logs')
],[1.0,3.1,2.4])
heading('9.2 Governance and constraints',2)
p('Provenance from Part II, private Azure storage, integrity hashes, source-aware records, and review queues remain in force. Added model governance should include campaign-level data-splitting, versioned models, human review for uncertain output, retention of ground-truth labels separately from predictions, and explicit monitoring for drift. This class project does not use real customer information. Our synthetic VINs must never be submitted for actual NHTSA VIN verification.')

heading('10. Public-cloud analytics implementation boundary')
p('The Part II team previously demonstrated Azure Blob Storage uploads and private access. That is cloud storage, not cloud ML processing. For Part III, cloud/azure_ml_job.yml provides a command-job template using the local training script and a separate conda environment, together with cloud/RUN_IN_AZURE.md. The job has not run in an Azure Machine Learning workspace because no Azure workspace/credentials or compute target are connected to this environment. It should only be labeled complete after the team executes it, captures run logs, and exports the metrics and artifacts. The templates use a CPU compute target named cpu-cluster that must be created or replaced by an existing permitted target.')

heading('11. Reproducibility and audit trail')
numbered('Run python code/train_evaluate.py --root . and compare recall_classifier_metrics.json and service_similarity_metrics.json against this report. The fixed random seed is 42.')
numbered('Run python code/build_operational_analysis.py to reproduce synthetic inventory and service summaries and plots.')
numbered('Run python code/build_physical_sql.py to regenerate CSV-import SQL and the independent holdout-prediction import file.')
numbered('Run python code/audit_project.py to verify source counts, model artifacts, holdout separation, document SHA-256 hashes, and the SQL definition inventory.')
numbered('On a machine with Docker and available PostgreSQL images, run docker compose up -d, inspect logs and execute sql/04_use_case_queries.sql and sql/05_benchmark_explain.sql with psql. Save the actual output as evidence. No execution was performed in this environment.')
numbered('With access to an authorized Azure workspace, execute the documented Azure ML job; add the run ID, completed screenshot, and metrics to the report.')
p(f"The local artifact audit currently reports {audit['passed']} of {audit['local_artifact_checks']} checks passing. This audit covers provided files and locally generated ML experiments only. It does not test actual SQL execution, cloud identity permissions, compute provisioning, or production behavior.")

heading('12. Remaining steps before final submission')
table(['Required remaining action','Evidence to add'],[
 ('Deploy PostgreSQL and load the 13 operational datasets','PostgreSQL server/version, successful COPY counts, schema introspection, executed query screenshots/logs'),
 ('Measure real physical-model performance','EXPLAIN (ANALYZE, BUFFERS) before/after results, hardware/context, repeat runs'),
 ('Execute cloud analytics through a public cloud service','Completed Azure ML or equivalent job and output artifact evidence'),
 ('Confirm ML workflow with the team','Agree whether text retrieval or classification is the primary business demo; keep both as documented if desired'),
 ('Review final document and submit one ZIP','Recheck file paths, internal model names, model results, and professor-specific Part III archive naming')
],[2.8,3.7])
p('No actual dealership adoption, business savings, live VIN safety determination, or production database performance improvement has been measured. The existing results should be described only as a documented synthetic-data and real-reference-text prototype until those remaining steps are performed.')

heading('Appendix A. Files in the working package')
p('sql/: original aligned operational DDL, COPY load script, materialized view/analytics extension, sample queries, and EXPLAIN benchmark. models/: trained joblib classification and retrieval artifacts. code/: training, physical SQL generation, operational summaries, and audit scripts. data/: frozen Part II operational CSVs, the real NHTSA extract, associated source files and catalog. outputs/: model metrics, holdout predictions, similarity results, synthetic summary charts and audit JSON. workflow/: editable Graphviz source diagrams. cloud/: Azure ML job template and execution runbook. review/: Part II report and ERDs for source comparison.')

out=ROOT/'LotLink_PartIII_Technical_Report_DRAFT.docx';D.save(out);print(out)
