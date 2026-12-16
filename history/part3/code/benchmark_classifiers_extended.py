"""Exploratory *training-only* benchmark for LotLink Part III recall components.

This is an improvement experiment, not a prospective external validation study:
the original 26-campaign test split has been inspected previously in the Part III
baseline report, so repeated evaluations on it are exploratory, not unbiased.
Run from the Part III package root:
  python code/benchmark_classifiers_extended.py --root .
Requires xgboost in addition to the original requirements.
"""
from __future__ import annotations
import argparse
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.naive_bayes import ComplementNB
from sklearn.model_selection import train_test_split, RepeatedStratifiedKFold
from sklearn.metrics import f1_score, accuracy_score, classification_report, confusion_matrix
from sklearn.preprocessing import LabelEncoder
from sklearn.decomposition import TruncatedSVD
from sklearn.dummy import DummyClassifier
from xgboost import XGBClassifier
from train_evaluate import CATEGORY_MAP, SEED

def word(max_features=None):
    return TfidfVectorizer(stop_words='english', ngram_range=(1,2), sublinear_tf=True, max_features=max_features)

def char():
    return TfidfVectorizer(analyzer='char_wb', ngram_range=(3,5), min_df=2, sublinear_tf=True, max_features=16000)

def both():
    return FeatureUnion([('word',word()),('character',char())])

def cfg(model,features='word'):
    vec={'word':word,'char':char,'both':both,'word_cap':lambda:word(3000)}[features]()
    if isinstance(model, tuple):
        # XGBoost on SVD-reduced word features
        return Pipeline([('text',vec),('svd',TruncatedSVD(n_components=25,random_state=SEED)),('classifier',model[0])])
    return Pipeline([('text',vec),('classifier',model)])

def make_candidates():
    return {
       'baseline_original':cfg(LogisticRegression(class_weight='balanced',max_iter=3000,random_state=SEED)),
       'word_svc_C0.5':cfg(LinearSVC(C=.5,class_weight='balanced',random_state=SEED)),
       'word_svc_C2':cfg(LinearSVC(C=2,class_weight='balanced',random_state=SEED)),
       'word_logit_C0.3':cfg(LogisticRegression(C=.3,class_weight='balanced',max_iter=3000,random_state=SEED)),
       'word_logit_C3':cfg(LogisticRegression(C=3,class_weight='balanced',max_iter=3000,random_state=SEED)),
       'char_logit':cfg(LogisticRegression(class_weight='balanced',max_iter=3000,random_state=SEED),'char'),
       'char_svc':cfg(LinearSVC(C=1,class_weight='balanced',random_state=SEED),'char'),
       'wordchar_logit':cfg(LogisticRegression(class_weight='balanced',max_iter=3000,random_state=SEED),'both'),
       'wordchar_svc':cfg(LinearSVC(C=1,class_weight='balanced',random_state=SEED),'both'),
       'wordchar_nb':cfg(ComplementNB(alpha=.5),'both'),
       'word_nb':cfg(ComplementNB(alpha=.5),'word'),
       'xgboost_tfidf':cfg(XGBClassifier(tree_method='hist',n_estimators=90,max_depth=2,learning_rate=.08,
                                        subsample=.9,colsample_bytree=.8,reg_lambda=8,n_jobs=2,
                                        objective='multi:softprob',eval_metric='mlogloss',random_state=SEED),'word_cap'),
       'xgboost_svd':cfg((XGBClassifier(tree_method='hist',n_estimators=100,max_depth=2,learning_rate=.08,
                                      subsample=.9,colsample_bytree=.8,reg_lambda=8,n_jobs=2,
                                      objective='multi:softprob',eval_metric='mlogloss',random_state=SEED),),'word_cap')
    }

def main(root):
    df=pd.read_csv(root/'data/raw/external/nhtsa_recalls_sample.csv',dtype=str,keep_default_na=False)
    campaigns=df.drop_duplicates('CAMPNO').copy()
    assert campaigns.CAMPNO.is_unique
    assert df.groupby('CAMPNO').DESC_DEFECT.nunique().max()==1
    campaigns['category']=campaigns.COMPNAME.str.split(':').str[0].str.strip().map(CATEGORY_MAP)
    campaigns=campaigns[campaigns.DESC_DEFECT.str.strip().ne('')].copy()
    assert not campaigns.category.isna().any()
    idx_tr, idx_te=train_test_split(np.arange(len(campaigns)),stratify=campaigns.category.values,test_size=.25,random_state=SEED)
    train=campaigns.iloc[idx_tr].reset_index(drop=True)
    hold=campaigns.iloc[idx_te].reset_index(drop=True)
    assert not set(train.CAMPNO)&set(hold.CAMPNO)
    le=LabelEncoder().fit(campaigns.category.values)
    ytr=le.transform(train.category.values)
    train_sources={
       'defect_only':train.DESC_DEFECT.to_numpy(dtype=str),
       'defect_consequence_action':(train.DESC_DEFECT+' '+train.CONEQUENCE_DEFECT+' '+train.CORRECTIVE_ACTION).to_numpy(dtype=str)
    }
    hold_sources={
       'defect_only':hold.DESC_DEFECT.to_numpy(dtype=str),
       'defect_consequence_action':(hold.DESC_DEFECT+' '+hold.CONEQUENCE_DEFECT+' '+hold.CORRECTIVE_ACTION).to_numpy(dtype=str)
    }
    candidates=make_candidates()
    variants=[]
    for name in candidates:
        variants.append((name,'defect_only'))
    # Some extended text approaches, trained with the same labels and split.
    for name in ['baseline_original','wordchar_svc','xgboost_tfidf']:
        variants.append((name,'defect_consequence_action'))
    # Small number of folds reflects small class counts: repeated CV reduces sensitivity to one partition.
    cv=RepeatedStratifiedKFold(n_splits=5,n_repeats=3,random_state=SEED)
    folds=list(cv.split(train_sources['defect_only'],ytr))
    rows=[]
    for j,(name,source) in enumerate(variants,1):
        X=train_sources[source];scores=[]
        started=time.time()
        for k,(a,b) in enumerate(folds):
            model=make_candidates()[name]
            try:
                model.fit(X[a],ytr[a]);pr=model.predict(X[b]);scores.append(float(f1_score(ytr[b],pr,average='macro',zero_division=0)))
            except Exception as e:
                print('ERROR',name,source,type(e).__name__,str(e)[:500],flush=True)
                raise
        row={'model':name,'input':source,'cv_macro_f1_mean':float(np.mean(scores)),
             'cv_macro_f1_std':float(np.std(scores)), 'cv_macro_f1_min':float(np.min(scores)),
             'cv_macro_f1_max':float(np.max(scores)),'cv_folds':scores,'elapsed_seconds':round(time.time()-started,2)}
        rows.append(row)
        print(f'{j:02d}/{len(variants)} {name:24s} {source:27s} CV macro-F1 {row["cv_macro_f1_mean"]:.3f} ± {row["cv_macro_f1_std"]:.3f}   {row["elapsed_seconds"]:.1f}s',flush=True)
    rows.sort(key=lambda x:x['cv_macro_f1_mean'],reverse=True)
    # Select model strictly from training CV. Because original report has already shown
    # the old test results, this holdout is now exploratory and NOT an unbiased estimate.
    selected=rows[0]
    chosen=make_candidates()[selected['model']]
    chosen.fit(train_sources[selected['input']],ytr)
    yh=chosen.predict(hold_sources[selected['input']])
    old=make_candidates()['baseline_original']
    old.fit(train_sources['defect_only'],ytr)
    yo=old.predict(hold_sources['defect_only'])
    dh=DummyClassifier(strategy='most_frequent').fit(train_sources['defect_only'],ytr).predict(hold_sources['defect_only'])
    def summary(yp):
        return {'macro_f1':float(f1_score(le.transform(hold.category),yp,average='macro',zero_division=0)),
                'accuracy':float(accuracy_score(le.transform(hold.category),yp)),
                'classification_report':classification_report(le.transform(hold.category),yp,labels=list(range(len(le.classes_))),target_names=le.classes_,output_dict=True,zero_division=0)}
    out={
      'notes':['Campaign-level deduplication (102 total, 76 training, 26 held out).',
               'All model and feature choices ranked using repeated 5-fold CV on original 76 training campaigns only.',
               'The 26-campaign holdout was used in earlier Part III work, so results shown now are EXPLORATORY and NOT a fresh unbiased test.',
               '15 CV folds do not constitute 15 independent datasets; fold scores are correlated.',
               'Small dataset; do not claim transfer to synthetic service notes without independent validation.'],
      'label_counts':{k:int(v) for k,v in campaigns.category.value_counts().items()},
      'selection_metric':'repeated_stratified_5fold_3repeat_training_only_macro_F1',
      'cv_results':rows,'selected':selected['model'],'selected_input':selected['input'],
      'selected_holdout_exploratory':summary(yh),
      'original_baseline_holdout_exploratory':summary(yo),
      'majority_holdout_exploratory':summary(dh),
      'training_n':len(train),'holdout_n':len(hold),
      'split_train_campaign_ids':train.CAMPNO.tolist(),
      'split_holdout_campaign_ids':hold.CAMPNO.tolist(),
    }
    out_dir=root/'outputs';out_dir.mkdir(exist_ok=True,parents=True)
    (out_dir/'recall_classifier_extended_benchmark.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    from joblib import dump
    dump({'pipeline':chosen,'classes':le.classes_,'input':selected['input'],
          'train_CAMPNO':train.CAMPNO.tolist(),'test_CAMPNO':hold.CAMPNO.tolist()},
          root/'models/recall_component_classifier_extended.joblib')
    # Optionally useful for an actual prototype after evaluation: retrain the selected
    # pipeline on ALL 102 unique campaigns. It has NO untouched holdout evaluation.
    full_X = ((campaigns.DESC_DEFECT+' '+campaigns.CONEQUENCE_DEFECT+' '+campaigns.CORRECTIVE_ACTION)
              if selected['input']=='defect_consequence_action' else campaigns.DESC_DEFECT).to_numpy(dtype=str)
    full_y=le.transform(campaigns.category.values)
    full_model=make_candidates()[selected['model']].fit(full_X,full_y)
    dump({'pipeline':full_model,'classes':le.classes_,'input':selected['input'],
          'train_CAMPNO':campaigns.CAMPNO.tolist(), 'evaluation':'none after full-data refit; refer to prior exploratory CV results'},
          root/'models/recall_component_classifier_refit_102.joblib')
    pred=hold[['CAMPNO','COMPNAME','category']].copy();pred['original_prediction']=le.inverse_transform(yo)
    pred['selected_prediction']=le.inverse_transform(yh)
    pred.to_csv(out_dir/'recall_classifier_extended_holdout.csv',index=False)
    print('\nSELECTED',selected['model'],selected['input'], 'CV',round(selected['cv_macro_f1_mean'],3),flush=True)
    print('Exploratory holdout selected',round(out['selected_holdout_exploratory']['macro_f1'],3),
          'original',round(out['original_baseline_holdout_exploratory']['macro_f1'],3),flush=True)
    print('\nTOP TRAIN-ONLY CV',flush=True)
    for r in rows[:8]:print(r['model'],r['input'],round(r['cv_macro_f1_mean'],3),'+/-',round(r['cv_macro_f1_std'],3),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='.',type=Path)
    args=p.parse_args();main(args.root.resolve())
