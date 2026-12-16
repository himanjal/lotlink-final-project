"""Evaluate LotLink's original cross-dealership recurring-service business case.

Reuses the Part III fitted technician-note TF-IDF model, with no new model selection.
Two separate measurements, never conflated:
(1) 17-query ALL-CORPUS synthetic same-concern-code proxy with fair lexical baseline;
(2) 5 queries with historical notes for the SAME vehicle and a strict date filter.
The original records are simulated. This does NOT measure real technician relevance.

Run: python code/evaluate_service_history.py --root .
"""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import joblib
from sklearn.metrics.pairwise import cosine_similarity

STOP={'the','and','for','was','with','test','service','replaced','inspected','vehicle','performed','confirmed','noted','check'}

def lex_tokens(s):
    return set(re.findall(r'[a-z]{3,}',str(s).lower())) - STOP

def evaluate(root:Path, out:Path, *, write_import=False):
    out.mkdir(parents=True,exist_ok=True)
    artifact=joblib.load(root/'models/service_note_retriever.joblib')
    records=artifact['documents']; n=len(records)
    assert n==19, f'Unexpected number of original text notes: {n}'
    ids=[str(x['service_order_id']) for x in records]
    assert len(set(ids))==n
    codes=[str(x['concern_code']) for x in records]
    docs=pd.read_csv(root/'data/raw/synthetic/documents.csv',dtype=str,keep_default_na=False)
    service=pd.read_csv(root/'data/raw/synthetic/service_orders.csv',dtype=str,keep_default_na=False)
    docpaths=dict(zip(docs.blob_path,docs.sha256))
    for r in records:
        blob=str(r['blob_path'])
        assert blob in docpaths and (root/'data'/blob).exists(), f'Unlinked note: {blob}'
    sims=cosine_similarity(artifact['matrix'])
    np.fill_diagonal(sims,-1)
    tok=[lex_tokens(d['text']) for d in records]
    jacc=np.zeros((n,n))
    for i in range(n):
        for j in range(n):
            a,b=tok[i],tok[j]
            jacc[i,j]=(-1 if i==j else len(a&b)/len(a|b) if a|b else 0.0)

    proxy=[]
    for i,q in enumerate(records):
        num=sum(codes[j]==codes[i] for j in range(n) if j!=i)
        if not num: continue
        idx_s=sorted(range(n),key=lambda j:(-sims[i,j],ids[j]))
        idx_j=sorted(range(n),key=lambda j:(-jacc[i,j],ids[j]))
        proxy.append({
            'query_service_order_id':ids[i],'known_concern_code':codes[i],
            'tfidf_top1_id':ids[idx_s[0]],'tfidf_top1_same_concern':int(codes[idx_s[0]]==codes[i]),
            'jaccard_top1_id':ids[idx_j[0]],'jaccard_top1_same_concern':int(codes[idx_j[0]]==codes[i]),
            'tfidf_precision_at_3':float(np.mean([codes[j]==codes[i] for j in idx_s[:3]])),
            'jaccard_precision_at_3':float(np.mean([codes[j]==codes[i] for j in idx_j[:3]])),
            'random_same_concern_rate':num/(n-1),
        })
    assert len(proxy)==17
    hist=[]; perquery=[]
    for i,q in enumerate(records):
        earlier=[j for j,p in enumerate(records)
                 if str(p['vehicle_id'])==str(q['vehicle_id']) and str(p['opened_on'])<str(q['opened_on'])]
        if not earlier: continue
        # Ranking ONLY earlier notes for this same vehicle, no future documents.
        ranks=sorted(earlier,key=lambda j:(-sims[i,j],ids[j]))
        first=records[ranks[0]]
        perquery.append({
            'query_service_order_id':ids[i], 'vehicle_id':str(q['vehicle_id']),
            'query_dealership_id':str(q['dealership_id']), 'query_opened_on':str(q['opened_on']),
            'prior_note_candidates':len(earlier), 'top_prior_service_order_id':str(first['service_order_id']),
            'top_prior_same_concern_proxy':int(str(first['concern_code'])==str(q['concern_code'])),
            'top_prior_cross_dealership':int(str(first['dealership_id'])!=str(q['dealership_id'])),
            'top_prior_similarity':float(sims[i,ranks[0]]),
        })
        for j in ranks:
            p=records[j]
            hist.append({
              'query_service_order_id':ids[i], 'prior_service_order_id':ids[j],
              'vehicle_id':str(q['vehicle_id']), 'query_dealership_id':str(q['dealership_id']),
              'prior_dealership_id':str(p['dealership_id']),
              'query_opened_on':str(q['opened_on']), 'prior_opened_on':str(p['opened_on']),
              'query_concern_code':str(q['concern_code']), 'prior_concern_code':str(p['concern_code']),
              'same_concern_proxy':int(str(q['concern_code'])==str(p['concern_code'])),
              'cross_dealership':int(str(q['dealership_id'])!=str(p['dealership_id'])),
              'tfidf_similarity':float(sims[i,j]), 'jaccard_similarity':float(jacc[i,j]),
              'prior_blob_path':str(p['blob_path']), 'prior_document_sha256':docpaths[str(p['blob_path'])],
              'review_status':'PENDING','interpretation':'RETRIEVAL_CANDIDATE_NOT_DIAGNOSIS'
            })
    assert len(perquery)==5 and len(hist)==6, 'Review changed synthetic operational corpus'
    p=pd.DataFrame(proxy); h=pd.DataFrame(hist); q=pd.DataFrame(perquery)
    p.to_csv(out/'service_proxy_baseline_comparison.csv',index=False)
    h.to_csv(out/'service_history_candidates.csv',index=False)
    q.to_csv(out/'service_history_query_summary.csv',index=False)
    same=q.top_prior_same_concern_proxy.sum()
    # Historical candidate score is NOT a precision estimate for real-world retrieval:
    # most historical candidates are the only eligible prior note.
    metrics={
      'dataset':'19 synthetic text notes, 1 supplemental PDF excluded',
      'business_question':'Can an advisor retrieve earlier notes for the same VIN across locations and inspect potential recurrence?',
      'all_corpus_proxy':{'eligible_queries':len(p),'tfidf_top1_same_concern_count':int(p.tfidf_top1_same_concern.sum()),
        'tfidf_top1_same_concern_rate':float(p.tfidf_top1_same_concern.mean()),
        'tfidf_mean_precision_at_3':float(p.tfidf_precision_at_3.mean()),
        'lexical_jaccard_top1_same_concern_count':int(p.jaccard_top1_same_concern.sum()),
        'lexical_jaccard_top1_same_concern_rate':float(p.jaccard_top1_same_concern.mean()),
        'lexical_jaccard_mean_precision_at_3':float(p.jaccard_precision_at_3.mean()),
        'random_peer_same_concern_expectation':float(p.random_same_concern_rate.mean()),
        'label_warning':'Concern code is a weak structured proxy, not technician-reviewed relevance. Corpus includes notes from other vehicles and later dates; it is NOT a real historic VIN-retrieval test.'},
      'strict_same_vehicle_history':{'queries_with_earlier_notes':len(q),'candidate_note_pairs':len(h),
        'top_history_note_same_concern_proxy_count':int(same),
        'top_history_note_same_concern_proxy_rate':float(same/len(q)),
        'same_concern_top_results_across_dealerships':int(((q.top_prior_same_concern_proxy==1)&(q.top_prior_cross_dealership==1)).sum()),
        'note_count_for_vehicle_8_query':int((h.query_service_order_id=='2').sum()),
        'vehicle_8_expected_brooklyn_prior_id':'1',
        'warning':'Five illustrative history-bearing queries; four have same-code prior. With just one prior note for four queries, retrieval does NOT establish improvement over SQL history lookup.'},
      'recall_classifier_independence':'This technician-note experiment is distinct from the 5-class NHTSA SVM classifier; classifier accuracy does not measure maintenance retrieval accuracy.',
      'caveats':['Synthetic formulaic notes, no independent human relevance labels',
        'The Jaccard baseline ties TF-IDF on top-1 proxy; no demonstrated ML lift over simple lexical matching',
        'Similar concern codes do not establish identical underlying mechanical fault',
        'No service-time, customer-safety, warranty-cost or adoption impact measured',
        'Model suggestions must be reviewed by an authorized service advisor.']
    }
    (out/'service_business_evaluation.json').write_text(json.dumps(metrics,indent=2)+'\n',encoding='utf-8')
    if write_import:
        imp=root/'data/analytics_service_suggestions.csv'
        x=h[['query_service_order_id','prior_service_order_id','tfidf_similarity']].copy()
        x['similarity_score']=x.tfidf_similarity.round(5)
        x['model_version']='lotlink-note-tfidf-v1'
        x['created_on']='2026-12-01'
        x['review_status']='PENDING'
        x[['query_service_order_id','prior_service_order_id','similarity_score','model_version','created_on','review_status']].to_csv(imp,index=False)
    return metrics

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path('.'))
    parser.add_argument('--out',type=Path,default=None)
    parser.add_argument('--write-import',action='store_true')
    opts=parser.parse_args()
    root=opts.root.resolve(); out=(opts.out or root/'outputs').resolve()
    result=evaluate(root,out,write_import=opts.write_import)
    print(json.dumps(result,indent=2))
