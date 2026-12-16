"""Independent Part III local artifact audit; does not claim a live PostgreSQL or Azure job."""
from pathlib import Path
import csv,hashlib,json,sys
import joblib
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'
checks=[]
def verify(label,ok,details=''):
    checks.append({'name':label,'passed':bool(ok),'details':str(details)})
    if not ok:print('FAIL:',label,details)

def main():
    srcs=list((DATA/'raw/synthetic').glob('*.csv'))
    verify('13 operational source tables',len(srcs)==13,len(srcs))
    tbls={p.stem:pd.read_csv(p,dtype=str,keep_default_na=False) for p in srcs}
    verify('675 synthetic records',sum(len(x) for x in tbls.values())==675,sum(len(x) for x in tbls.values()))
    verify('112 total source attributes',sum(len(x.columns) for x in tbls.values())==112,sum(len(x.columns) for x in tbls.values()))
    sql=(ROOT/'sql/00_lotlink_schema.sql').read_text()
    verify('13 operational CREATE TABLE statements',sql.count('CREATE TABLE ')==13,sql.count('CREATE TABLE '))
    verify('25 foreign key roles in proposed PostgreSQL model',sql.count('CONSTRAINT fk_')==25,sql.count('CONSTRAINT fk_'))
    order=(ROOT/'sql/01_load_data.sql').read_text()
    verify('13 local PostgreSQL COPY statements',order.count('COPY lotlink.')==13,order.count('COPY lotlink.'))
    catalog=pd.read_csv(DATA/'metadata/dataset_catalog.csv',dtype=str,keep_default_na=False)
    bad=[]
    for _,r in catalog.iterrows():
        p=DATA/r['azure_blob_path']
        if not p.exists():bad.append(('missing',str(p)))
        else:
            b=p.read_bytes()
            if hashlib.sha256(b).hexdigest()!=r['sha256']:bad.append(('hash',str(p)))
            if len(b)!=int(r['size_bytes']):bad.append(('size',str(p)))
    verify('59 catalogued files exist and match SHA-256+size',len(catalog)==59 and not bad, f'{len(catalog)} files; errors={bad[:3]}')
    doc=tbls['documents']; invalid=[]
    for _,r in doc.iterrows():
        p=DATA/r.blob_path
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=r.sha256:invalid.append(r.document_id)
    verify('42 linked documents found and checksummed',len(doc)==42 and not invalid,invalid)
    nhtsa=pd.read_csv(DATA/'raw/external/nhtsa_recalls_sample.csv',dtype=str,keep_default_na=False)
    verify('NHTSA 923 variant rows and 102 independent campaigns',len(nhtsa)==923 and nhtsa.CAMPNO.nunique()==102,f'{len(nhtsa)} rows, {nhtsa.CAMPNO.nunique()} campaigns')
    result=json.loads((ROOT/'outputs/recall_classifier_metrics.json').read_text())
    verify('Trained model artifact exists', (ROOT/'models/recall_component_classifier.joblib').exists())
    obj=joblib.load(ROOT/'models/recall_component_classifier.joblib')
    verify('No overlap in train/holdout campaign IDs',not(set(obj['train_campaigns'])&set(obj['test_campaigns'])))
    hold=pd.read_csv(ROOT/'outputs/recall_classifier_holdout_predictions.csv',dtype=str)
    verify('Holdout contains 26 unique CAMPNO',len(hold)==26 and hold.CAMPNO.is_unique, len(hold))
    verify('Model holdout predictions agree with stored result',float((hold['category']==hold['predicted_category']).mean())==result['holdout_accuracy'])
    # Upgraded classifier is the default Part III analytical result, not the old baseline.
    benchmark=json.loads((ROOT/'outputs/recall_classifier_extended_benchmark.json').read_text())
    verify('Selected model is campaign-level word+char SVM',benchmark['selected']=='wordchar_svc' and benchmark['selected_input']=='defect_consequence_action')
    modern=joblib.load(ROOT/'models/recall_component_classifier_extended.joblib')
    train_ids=set(map(str,modern['train_CAMPNO'])); test_ids=set(map(str,modern['test_CAMPNO']))
    verify('Upgraded training and holdout campaign IDs disjoint',not train_ids.intersection(test_ids) and len(train_ids)==76 and len(test_ids)==26)
    h2=pd.read_csv(ROOT/'outputs/recall_classifier_extended_holdout.csv',dtype=str)
    rate=float((h2.category==h2.selected_prediction).mean())
    verify('SVM exploratory holdout agrees with recorded accuracy',len(h2)==26 and abs(rate-benchmark['selected_holdout_exploratory']['accuracy'])<1e-12)
    deployed=pd.read_csv(ROOT/'data/analytics_holdout_predictions.csv',dtype=str)
    joined=deployed.merge(h2,left_on='nhtsa_campaign_number',right_on='CAMPNO',how='outer')
    verify('SQL analytics import matches 26 SVM predictions',len(joined)==26 and joined.predicted_category.equals(joined.selected_prediction) and set(deployed.model_version)=={'lotlink-nhtsa-v2'})
    verify('Refit inference model exists, unevaluated on fresh holdout', (ROOT/'models/recall_component_classifier_refit_102.joblib').exists())
    retr=json.loads((ROOT/'outputs/service_similarity_metrics.json').read_text())
    verify('Recorded earlier same-VIN CR-V service note',any(x['prior_service_order_id']=='1' for x in retr['vehicle8_prior_service_matches']))
    lineart=(ROOT/'models/service_note_retriever.joblib')
    verify('Retrieval model and index exist',lineart.exists())
    sg=pd.read_csv(ROOT/'data/analytics_service_suggestions.csv',dtype=str)
    verify('Exported service matching suggestions for import',len(sg)>=1 and (sg['review_status']=='PENDING').all() and '2' in sg.query_service_order_id.astype(str).tolist())
    business=json.loads((ROOT/'outputs/service_business_evaluation.json').read_text())
    verify('Historic service: five earlier-note queries, six same-VIN candidate pairs',
           business['strict_same_vehicle_history']['queries_with_earlier_notes']==5 and
           business['strict_same_vehicle_history']['candidate_note_pairs']==6)
    verify('Service proxy: 17 eligible, TF-IDF and lexical baseline both 17 correct',
           business['all_corpus_proxy']['eligible_queries']==17 and
           business['all_corpus_proxy']['tfidf_top1_same_concern_count']==17 and
           business['all_corpus_proxy']['lexical_jaccard_top1_same_concern_count']==17)
    hist=pd.read_csv(ROOT/'outputs/service_history_candidates.csv',dtype=str)
    service_orders=tbls['service_orders'].set_index('service_order_id')
    valid=[]
    for _,r in hist.iterrows():
        q=service_orders.loc[r.query_service_order_id]; old=service_orders.loc[r.prior_service_order_id]
        valid.append(q.vehicle_id==old.vehicle_id and old.opened_on<q.opened_on and r.prior_blob_path.startswith('unstructured/service_notes/'))
    verify('Service suggestion lineage: all six prior notes share vehicle and predate query',len(hist)==6 and all(valid))
    lookup=sg.merge(hist,on=['query_service_order_id','prior_service_order_id'],validate='one_to_one')
    verify('PostgreSQL CSV imports exactly six evaluated historical note pairs',len(sg)==len(lookup)==len(hist)==6 and
           all(abs(lookup.similarity_score.astype(float)-lookup.tfidf_similarity.astype(float)) < 0.000011))
    verify('Vehicle 8 CR-V earlier Brooklyn note represented once',len(hist[(hist.query_service_order_id=='2') & (hist.prior_service_order_id=='1')])==1)
    output={'local_artifact_checks':len(checks),'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks),
            'important_unverified':['PostgreSQL physical deployment and EXPLAIN execution (no local Postgres runtime)','Azure ML job and cloud analytics execution (no Azure credentials provided)','real dealership adoption or field evaluation'],
            'results':checks}
    (ROOT/'outputs/part3_local_audit.json').write_text(json.dumps(output,indent=2))
    print('PART III LOCAL AUDIT:',output['passed'],'/',len(checks),'passed (offline artifact audit; live PostgreSQL and Azure runs are verified by code/check_live_evidence.py)')
    return 0 if not output['failed'] else 1
if __name__=='__main__':sys.exit(main())
