"""Render the selected Linear SVM benchmark figures from saved evaluation JSON/CSV.

Run after benchmark_classifiers_extended.py. No model selection/tuning occurs here.
"""
from pathlib import Path
import argparse, json
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import confusion_matrix

ap=argparse.ArgumentParser();ap.add_argument('--root',default='.')
args=ap.parse_args();root=Path(args.root).resolve()
out=root/'figures';out.mkdir(exist_ok=True)
data=json.loads((root/'outputs/recall_classifier_extended_benchmark.json').read_text())
comparisons=[('Linear SVM; word+char; all text','wordchar_svc','defect_consequence_action'),
 ('Logistic; word; all text','baseline_original','defect_consequence_action'),
 ('Logistic; word+char; defect','wordchar_logit','defect_only'),
 ('Original logistic; defect','baseline_original','defect_only'),
 ('XGBoost; word; all text','xgboost_tfidf','defect_consequence_action'),
 ('XGBoost; word; defect','xgboost_tfidf','defect_only')]
vals=[]
for label,model,inp in comparisons:
 matched=[x for x in data['cv_results'] if x['model']==model and x['input']==inp]
 if len(matched)!=1:raise ValueError(f'Missing/duplicated benchmark: {model}/{inp}')
 vals.append((label,matched[0]['cv_macro_f1_mean']))
fig,ax=plt.subplots(figsize=(9.5,4.4))
labels=[x[0] for x in vals][::-1];numbers=[x[1] for x in vals][::-1]
ax.barh(labels,numbers)
ax.set_xlim(0,0.8)
ax.set_xlabel('Mean macro-F1, repeated 5-fold CV (3 repeats)')
ax.set_title('Campaign classification: model comparison on training data')
for i,x in enumerate(numbers):ax.text(x+0.009,i,f'{x:.3f}',va='center',fontsize=9)
ax.grid(axis='x',alpha=.18)
fig.tight_layout();fig.savefig(out/'recall_cv_model_comparison.png',dpi=190,bbox_inches='tight');plt.close(fig)

h=pd.read_csv(root/'outputs/recall_classifier_extended_holdout.csv',dtype=str)
cats=sorted(h.category.unique())
cm=confusion_matrix(h.category,h.selected_prediction,labels=cats)
fig,ax=plt.subplots(figsize=(8.1,5.8))
ax.imshow(cm,cmap='Blues');ax.set_xticks(range(len(cats)),labels=[x.replace('_','\n') for x in cats],fontsize=7.2)
ax.set_yticks(range(len(cats)),labels=[x.replace('_','\n') for x in cats],fontsize=8)
ax.set_xlabel('Predicted category');ax.set_ylabel('True category');ax.set_title('Selected Linear SVM: exploratory 26-campaign holdout')
for (i,j),x in np.ndenumerate(cm):ax.text(j,i,str(x),ha='center',va='center',color='white' if x>=cm.max()/2 else 'black')
fig.tight_layout();fig.savefig(out/'recall_confusion_matrix.png',dpi=175,bbox_inches='tight');plt.close(fig)
print('Updated classifier comparison and exploratory confusion matrix')
