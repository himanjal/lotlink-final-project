"""LotLink Part III: reproducible automotive text analysis.

Two intentionally separate experiments:
1) Supervised defect-component classification on one record per real NHTSA CAMPNO.
2) Unsupervised technician-note retrieval on synthetic service notes, with
   a weak proxy relevance check from the known service concern_code.

No real NHTSA campaign is matched to any synthetic VIN.
Run: python code/train_evaluate.py --root .
"""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.naive_bayes import MultinomialNB
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (accuracy_score, f1_score, classification_report,
                             confusion_matrix, ConfusionMatrixDisplay)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.metrics.pairwise import cosine_similarity

SEED = 42
# A predeclared five-class ontology, aggregating sparse NHTSA COMPNAME roots.
CATEGORY_MAP = {
  'FUEL SYSTEM, GASOLINE':'POWERTRAIN_FUEL',
  'ENGINE AND ENGINE COOLING':'POWERTRAIN_FUEL',
  'ENGINE':'POWERTRAIN_FUEL',
  'POWER TRAIN':'POWERTRAIN_FUEL',
  'HYBRID PROPULSION SYSTEM':'POWERTRAIN_FUEL',
  'AIR BAGS':'OCCUPANT_SAFETY',
  'SEAT BELTS':'OCCUPANT_SAFETY',
  'SEATS':'OCCUPANT_SAFETY',
  'ELECTRICAL SYSTEM':'ELECTRONICS_ASSISTANCE',
  'BACK OVER PREVENTION':'ELECTRONICS_ASSISTANCE',
  'FORWARD COLLISION AVOIDANCE':'ELECTRONICS_ASSISTANCE',
  'SERVICE BRAKES, HYDRAULIC':'CHASSIS_BRAKES',
  'STEERING':'CHASSIS_BRAKES',
  'SUSPENSION':'CHASSIS_BRAKES',
  'WHEELS':'CHASSIS_BRAKES',
  'EQUIPMENT':'EQUIPMENT_BODY_VISIBILITY',
  'STRUCTURE':'EQUIPMENT_BODY_VISIBILITY',
  'VISIBILITY':'EQUIPMENT_BODY_VISIBILITY',
}

def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, default=lambda x: x.item() if isinstance(x,np.generic) else str(x)), encoding='utf-8')


def classify(root: Path):
    df = pd.read_csv(root/'data/raw/external/nhtsa_recalls_sample.csv', dtype=str, keep_default_na=False)
    required = {'CAMPNO','DESC_DEFECT','COMPNAME'}
    assert required.issubset(df.columns)
    # Rows are affected model/year variants, NOT independent defect examples.
    campaigns = df.drop_duplicates('CAMPNO').copy()
    dupes = df.groupby('CAMPNO')['DESC_DEFECT'].nunique()
    assert dupes.max() == 1, 'A campaign has inconsistent defect text; review dedup rule'
    campaigns['root_component'] = campaigns['COMPNAME'].str.split(':').str[0].str.strip()
    unexpected = set(campaigns.root_component) - set(CATEGORY_MAP)
    assert not unexpected, f'Unmapped component labels: {unexpected}'
    campaigns['category'] = campaigns.root_component.map(CATEGORY_MAP)
    campaigns = campaigns[campaigns.DESC_DEFECT.str.strip().ne('')].copy()
    assert campaigns.CAMPNO.is_unique
    assert campaigns.category.nunique() == 5
    X = campaigns['DESC_DEFECT'].to_numpy(dtype=str)
    y = campaigns['category'].to_numpy(dtype=str)
    groups = campaigns['CAMPNO'].to_numpy(dtype=str)
    idx_tr, idx_te = train_test_split(np.arange(len(campaigns)), stratify=y, test_size=0.25, random_state=SEED)
    assert not set(groups[idx_tr]).intersection(set(groups[idx_te]))
    Xtr, Xte, ytr, yte = X[idx_tr], X[idx_te], y[idx_tr], y[idx_te]
    def pipeline(model):
        return Pipeline([('tfidf',TfidfVectorizer(stop_words='english', ngram_range=(1,2), sublinear_tf=True)),('classifier',model)])
    candidates = {
        'most_frequent': pipeline(DummyClassifier(strategy='most_frequent')),
        'multinomial_nb': pipeline(MultinomialNB(alpha=1.0)),
        'logistic_balanced': pipeline(LogisticRegression(class_weight='balanced', max_iter=3000, random_state=SEED)),
        'linear_svc_balanced': pipeline(LinearSVC(class_weight='balanced', random_state=SEED)),
    }
    cv = StratifiedKFold(n_splits=5,shuffle=True,random_state=SEED)
    scores={}
    for name, model in candidates.items():
        folds = cross_val_score(model, Xtr, ytr, scoring='f1_macro',cv=cv,n_jobs=1)
        scores[name]={'cv_macro_f1_mean':float(folds.mean()),'cv_macro_f1_std':float(folds.std()),'cv_macro_f1_folds':[float(v) for v in folds]}
    # Choose from training-only CV; holdout remains untouched until final evaluation.
    selected = max(scores, key=lambda n:(scores[n]['cv_macro_f1_mean'],n))
    best = candidates[selected].fit(Xtr,ytr)
    pred = best.predict(Xte)
    dummy = candidates['most_frequent'].fit(Xtr,ytr).predict(Xte)
    labels = sorted(set(y))
    results={
       'experiment':'NHTSA defect-description component classification',
       'unit_of_analysis':'distinct CAMPNO; model-year rows never split across training/test',
       'raw_variant_rows':int(len(df)), 'unique_campaigns':int(len(campaigns)),
       'label_counts':{k:int(v) for k,v in campaigns.category.value_counts().items()},
       'seed':SEED,'training_campaigns':int(len(idx_tr)), 'holdout_campaigns':int(len(idx_te)),
       'model_selection':'5-fold stratified CV on training campaigns only; select max mean macro-F1',
       'cv_by_model':scores, 'selected_model':selected,
       'holdout_accuracy':float(accuracy_score(yte,pred)), 'holdout_macro_f1':float(f1_score(yte,pred,average='macro',zero_division=0)),
       'dummy_holdout_macro_f1':float(f1_score(yte,dummy,average='macro',zero_division=0)),
       'classification_report':classification_report(yte,pred,labels=labels,output_dict=True,zero_division=0),
       'limitations':['small campaign-level sample and broad hand-mapped component classes','NHTSA defect descriptions differ from synthetic technician notes; no production transfer claim','holdout contains only 26 campaigns; uncertainty substantial','not used to establish real VIN recall applicability']
    }
    outs=root/'outputs'; figs=root/'figures'; models=root/'models'
    for d in (outs,figs,models):d.mkdir(parents=True,exist_ok=True)
    write_json(outs/'recall_classifier_metrics.json',results)
    pred_df=campaigns.iloc[idx_te][['CAMPNO','MAKETXT','MODELTXT','COMPNAME','category']].copy()
    pred_df['predicted_category']=pred
    pred_df['correct']=pred_df['category']==pred_df['predicted_category']
    pred_df.to_csv(outs/'recall_classifier_holdout_predictions.csv',index=False)
    joblib.dump({'pipeline':best,'taxonomy':CATEGORY_MAP,'selected_model':selected,'seed':SEED,'train_campaigns':groups[idx_tr].tolist(),'test_campaigns':groups[idx_te].tolist()},models/'recall_component_classifier.joblib')
    cm=confusion_matrix(yte,pred,labels=labels)
    fig,ax=plt.subplots(figsize=(10,6))
    ConfusionMatrixDisplay(cm,display_labels=labels).plot(ax=ax,cmap='Blues',colorbar=False,xticks_rotation=27,values_format='d')
    ax.set_title('Holdout confusion matrix: one example per recall campaign')
    fig.tight_layout();fig.savefig(figs/'recall_confusion_matrix.png',dpi=170);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.8))
    order=sorted(scores,key=lambda k:scores[k]['cv_macro_f1_mean'])
    means=[scores[x]['cv_macro_f1_mean'] for x in order]
    ax.barh(order,means)
    ax.set_xlim(0,1); ax.set_xlabel('5-fold CV macro-F1 (training campaigns only)')
    ax.set_title('Model comparison before holdout evaluation')
    for i,v in enumerate(means):ax.text(v+0.01,i,f'{v:.3f}',va='center')
    fig.tight_layout();fig.savefig(figs/'recall_cv_model_comparison.png',dpi=170);plt.close(fig)
    return results


def extract_technical_note(text):
    """Exclude concern labels, header metadata, and explicit 'repeat' clues.
    This is still a weak demonstration on formulaic synthetic notes, not a validated
    field deployment. Only body observations and actions are retrieved.
    """
    keep=[]
    for line in text.splitlines():
        if line.startswith(('Inspection:','Observations:','Work performed / recommendation:')):
            keep.append(line.split(':',1)[1].strip())
    return ' '.join(keep)


def retrieve(root:Path):
    notes=root/'data/unstructured/service_notes'
    docs=pd.read_csv(root/'data/raw/synthetic/documents.csv',dtype=str,keep_default_na=False)
    so=pd.read_csv(root/'data/raw/synthetic/service_orders.csv',dtype=str,keep_default_na=False)
    service=docs[(docs.service_order_id.ne('')) & (docs.mime_type.eq('text/plain'))].copy()
    meta=service.merge(so,how='left',on='service_order_id',validate='many_to_one',suffixes=('','_so'))
    examples=[]
    for _,r in meta.iterrows():
        file=root/'data'/r['blob_path']
        if not file.exists():continue
        body=extract_technical_note(file.read_text(encoding='utf-8'))
        if not body:continue
        examples.append({'document_id':r.document_id,'service_order_id':r.service_order_id,'vehicle_id':r.vehicle_id_so if 'vehicle_id_so' in r else r.vehicle_id,
                         'dealership_id':r.dealership_id,'opened_on':r.opened_on,'concern_code':r.concern_code,'text':body,'blob_path':r.blob_path})
    records=pd.DataFrame(examples)
    assert len(records)>5
    tfidf=TfidfVectorizer(ngram_range=(1,2),stop_words='english',sublinear_tf=True)
    features=tfidf.fit_transform(records.text)
    sims=cosine_similarity(features)
    np.fill_diagonal(sims,-1)
    actual=records.concern_code.to_numpy()
    eligible=0; hits=0; p3=[]; random_chance=[]
    for i in range(len(records)):
        num=sum((actual==actual[i]))-1
        if num<1:continue
        eligible+=1
        order=np.argsort(-sims[i])
        hits+=int(actual[order[0]]==actual[i])
        p3.append(float(np.mean(actual[order[:3]]==actual[i])))
        random_chance.append(num/(len(records)-1))
    # Concrete recurring VIN history query: find prior documents for SAME vehicle
    # with service opened before current note, excluding future observations.
    query_idx=records.index[records.service_order_id.astype(str)=='2'].tolist()
    matched=[]
    if query_idx:
        q=query_idx[0]
        prior=[i for i in range(len(records)) if i!=q and records.loc[i,'vehicle_id']==records.loc[q,'vehicle_id']
               and records.loc[i,'opened_on']<records.loc[q,'opened_on']]
        for i in sorted(prior,key=lambda i:-sims[q,i]):
            matched.append({'query_service_order_id':'2','prior_service_order_id':records.loc[i,'service_order_id'],
                            'prior_blob_path':records.loc[i,'blob_path'],'query_opened_on':records.loc[q,'opened_on'],
                            'prior_opened_on':records.loc[i,'opened_on'],'similarity':float(sims[q,i]),
                            'same_concern_code':bool(records.loc[i,'concern_code']==records.loc[q,'concern_code'])})
    output={
      'experiment':'TF-IDF document retrieval for earlier technician notes',
      'number_notes':int(len(records)),'vectorization':'unigrams+bigrams; body inspection/observations/action only',
      'evaluation_proxy':'same service_orders.concern_code (not independent human relevance labels)',
      'eligible_queries_with_same_category_peer':int(eligible),
      'proxy_precision_at_1':float(hits/eligible) if eligible else None,
      'proxy_precision_at_3':float(np.mean(p3)) if p3 else None,
      'random_peer_same_category_probability':float(np.mean(random_chance)) if random_chance else None,
      'vehicle8_prior_service_matches':matched,
      'limitations':['small synthetic and formulaic note corpus','proxy concern code not human relevance labels','recall classifier is not assumed transferable to technician language','similarity alone cannot infer mechanical causation']
    }
    write_json(root/'outputs/service_similarity_metrics.json',output)
    records[['document_id','service_order_id','vehicle_id','dealership_id','opened_on','concern_code','blob_path']].to_csv(root/'outputs/service_note_index.csv',index=False)
    pd.DataFrame(matched).to_csv(root/'outputs/vehicle8_prior_note_results.csv',index=False)
    joblib.dump({'vectorizer':tfidf,'matrix':features,'documents':records.to_dict('records')},root/'models/service_note_retriever.joblib')
    # plot distribution of service-note concerns
    fig,ax=plt.subplots(figsize=(7.2,4))
    records.concern_code.value_counts().sort_values().plot.barh(ax=ax)
    ax.set_title('Synthetic service-note text dataset')
    ax.set_xlabel('Notes per structured concern code')
    fig.tight_layout();fig.savefig(root/'figures/service_note_category_counts.png',dpi=170);plt.close(fig)
    return output


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',default='.',type=Path)
    args=p.parse_args();root=args.root.resolve()
    a=classify(root);b=retrieve(root)
    print('NHTSA model:',a['selected_model'],'holdout macro-F1:',round(a['holdout_macro_f1'],3),
          'baseline:',round(a['dummy_holdout_macro_f1'],3), 'accuracy:',round(a['holdout_accuracy'],3))
    print('Notes:',b['number_notes'],'proxy Precision@1:',b['proxy_precision_at_1'],
          'same-VIN vehicle 8 prior matches:',len(b['vehicle8_prior_service_matches']))

if __name__=='__main__':main()
