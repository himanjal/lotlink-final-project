"""Cloud-compatible batch analytics job using independently saved LotLink artifacts.

No retraining or hyperparameter search on the cloud: applies already-trained
prototype classifiers and recalculates the small holdout evaluation. This is
real batch compute, not a claim of real VIN verification or production utility.

Run locally to preflight: python code/run_cloud_analytics.py --root . --out cloud_artifacts
Azure ML CLI job mounts --out to its named job output.
"""
from __future__ import annotations
import argparse, json, os, hashlib
from pathlib import Path
import joblib
import pandas as pd
from sklearn.metrics import classification_report, accuracy_score, f1_score
from sklearn.metrics.pairwise import cosine_similarity


def main(root: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(root/'data/raw/external/nhtsa_recalls_sample.csv', dtype=str, keep_default_na=False)
    assert len(raw) == 923, 'NHTSA input changed; inspect before running'
    assert raw.groupby('CAMPNO').DESC_DEFECT.nunique().max() == 1, 'Repeated campaign text differs'
    campaigns = raw.drop_duplicates('CAMPNO').copy()
    assert len(campaigns) == 102 and campaigns.CAMPNO.is_unique

    evaluated = joblib.load(root/'models/recall_component_classifier_extended.joblib')
    deployed = joblib.load(root/'models/recall_component_classifier_refit_102.joblib')
    assert evaluated['input'] == deployed['input'] == 'defect_consequence_action'
    train_ids = set(evaluated['train_CAMPNO'])
    test_ids = set(evaluated['test_CAMPNO'])
    assert len(train_ids) == 76 and len(test_ids) == 26 and not train_ids & test_ids
    assert set(deployed['train_CAMPNO']) == set(campaigns.CAMPNO)

    text = (campaigns.DESC_DEFECT+' '+campaigns.CONEQUENCE_DEFECT+' '+campaigns.CORRECTIVE_ACTION).to_numpy(dtype=str)
    # The full refit sees all 102 campaigns, so these are in-sample demonstrations.
    full_labels = deployed['classes'][deployed['pipeline'].predict(text)]
    in_sample = campaigns[['CAMPNO','COMPNAME']].copy()
    in_sample['predicted_category'] = full_labels
    in_sample['model_version'] = 'lotlink-nhtsa-v2-full-refit'
    in_sample['evaluation_partition'] = 'IN_SAMPLE_DEMO_NOT_VALIDATION'
    in_sample.to_csv(out/'nhtsa_102_in_sample_predictions.csv',index=False)

    # This model was fit using 76 campaign IDs; 26 IDs are out of training.
    hold = campaigns[campaigns.CAMPNO.isin(test_ids)].copy()
    htext = (hold.DESC_DEFECT+' '+hold.CONEQUENCE_DEFECT+' '+hold.CORRECTIVE_ACTION).to_numpy(dtype=str)
    yh = evaluated['classes'][evaluated['pipeline'].predict(htext)]
    saved = pd.read_csv(root/'outputs/recall_classifier_extended_holdout.csv',dtype=str)
    chk = hold[['CAMPNO']].copy(); chk['cloud_prediction']=yh
    matched = chk.merge(saved[['CAMPNO','selected_prediction','category']],on='CAMPNO',validate='one_to_one')
    assert len(matched)==26 and (matched.cloud_prediction==matched.selected_prediction).all(), 'Saved holdout predictions diverge'
    score = float(f1_score(matched.category, matched.cloud_prediction, average='macro',zero_division=0))
    acc = float(accuracy_score(matched.category,matched.cloud_prediction))
    assert abs(score - 0.668) < 0.002 and abs(acc - 0.769) < 0.002
    matched['evaluation_partition']='PREVIOUSLY_INSPECTED_HOLDOUT_EXPLORATORY'
    matched.to_csv(out/'nhtsa_26_holdout_recomputed.csv',index=False)

    # Synthetic historical service-note retrieval for one real project use case.
    retr = joblib.load(root/'models/service_note_retriever.joblib')
    docs = retr['documents']
    target = next(d for d in docs if str(d['service_order_id'])=='2')
    prior = [d for d in docs if d['vehicle_id']==target['vehicle_id'] and d['opened_on']<target['opened_on']]
    assert len(docs) == 19 and prior, 'Service-note corpus changed'
    candidate_ids=[docs.index(d) for d in prior]
    query_vec=retr['vectorizer'].transform([target['text']])
    cosine=cosine_similarity(query_vec,retr['matrix'][candidate_ids]).ravel()
    neighbors=[{'query_service_order_id':str(target['service_order_id']), 'prior_service_order_id':str(d['service_order_id']),
                'vehicle_id':str(d['vehicle_id']),'similarity':float(s), 'blob_path':d['blob_path'], 'review_required':True}
               for d,s in zip(prior,cosine)]
    neighbors.sort(key=lambda x:x['similarity'],reverse=True)
    assert neighbors[0]['prior_service_order_id']=='1', 'CR-V prior service retrieval changed'
    (out/'vehicle8_service_note_retrieval.json').write_text(json.dumps(neighbors,indent=2))

    # Primary LotLink use case: reproducibly evaluate ALL historical same-vehicle
    # technician-note candidates (including explicit lexical baseline). These are
    # NOT independently technician-labeled or proof of field effectiveness.
    from evaluate_service_history import evaluate
    service_eval=evaluate(root,out,write_import=False)
    assert service_eval['strict_same_vehicle_history']['queries_with_earlier_notes']==5

    report={
      'analysis':'LotLink Part III cloud batch analytics (real NHTSA reference + fictional dealership notes)',
      'original_nhtsa_rows':len(raw), 'unique_nhtsa_campaigns':len(campaigns),
      'nhtsa_in_sample_prediction_count':len(in_sample),
      'nhtsa_in_sample_category_counts':{str(k):int(v) for k,v in in_sample.predicted_category.value_counts().items()},
      'upgraded_selected_model':'word + character TF-IDF, Linear SVM, full defect+consequence+action text',
      'holdout_size':len(matched),'holdout_macro_f1_exploratory':score,'holdout_accuracy_exploratory':acc,
      'service_note_corpus':len(docs),'example_query_service_order_id':'2',
      'strict_vehicle_history_queries':service_eval['strict_same_vehicle_history']['queries_with_earlier_notes'],
      'prior_same_vehicle_note_pairs':service_eval['strict_same_vehicle_history']['candidate_note_pairs'],
      'cross_dealership_same_concern_top_results':service_eval['strict_same_vehicle_history']['same_concern_top_results_across_dealerships'],
      'proxy_tfidf_top1_rate':service_eval['all_corpus_proxy']['tfidf_top1_same_concern_rate'],
      'proxy_simple_jaccard_top1_rate':service_eval['all_corpus_proxy']['lexical_jaccard_top1_same_concern_rate'],
      'most_similar_prior_service_order_id':neighbors[0]['prior_service_order_id'],
      'most_similar_prior_service_score':neighbors[0]['similarity'],
      'disclaimers':[
        '26-campaign holdout has been examined during earlier development; not a fresh unbiased test.',
        '102-campaign predictions come from a model fit to all 102: in-sample demo, not independent evaluation.',
        'Service-note retrieval uses a small formulaic synthetic corpus and proxy labels, not technician validation.',
        'TF-IDF did not improve top-1 proxy agreement over Jaccard word overlap on this dataset.',
        'No real NHTSA recall determination is joined to any fictional VIN.',
        'This cloud run demonstrates batch analytics only, not model serving or an interactive application.'
      ]
    }
    (out/'cloud_analytics_summary.json').write_text(json.dumps(report,indent=2))
    print('LOTLINK ANALYTICS SUCCEEDED locally/cloud: 102 campaigns, 26 prior holdout, 19 text notes, 5 historical queries')
    print('macro-F1 (exploratory):',round(score,3),'top previous service:',neighbors[0]['prior_service_order_id'])
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--out',type=Path,default=Path('cloud_artifacts'))
    a=p.parse_args()
    main(a.root.resolve(),a.out.resolve())
