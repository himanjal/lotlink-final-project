# LotLink Part III: Recall Component Classifier Improvement Experiment

**Date:** November 30, 2026  
**Status:** Exploratory benchmark; not a production-validated model. The selected model was later applied on Azure Machine Learning (job `green_prune_lk40gwx00w`), which reproduced all 26 holdout predictions; see `evidence/azure_20261203T064359Z/`.

## What problem this solves

This model **categorizes published NHTSA recall campaign descriptions** into a predefined five-category component taxonomy, supporting the recall-intelligence aspect of LotLink. It does **not** determine whether any specific VIN is recalled and it has **not** been validated on dealership technician notes. It extends, not replaces, the LotLink operational database and the separate recurring-service-note retrieval experiment.

## Evaluation design

- Source: 923 NHTSA variant rows, deduplicated to **102 unique `CAMPNO` recall campaigns**, with one defect description per campaign.
- Existing original split retained: **76 unique training campaigns** and **26 unique held-out campaigns**, stratified into the five fixed categories, random seed 42.
- All 16 model/input variants were compared by **repeated stratified five-fold cross-validation (three repeats = 15 scores)** *within the original 76 training campaigns*. Vectorizers were refit within each training fold.
- The chosen model was the candidate with the highest mean *training-only* macro-F1.
- The original holdout has already been inspected during earlier Part III work, so the new holdout result is an **exploratory comparison**, **not** a statistically independent final evaluation. For a publishable performance claim, obtain additional independently labeled campaigns or a newly collected external test set.

## Results

| Model | Text features | Training repeated-CV mean macro-F1 | CV std |
|---|---|---:|---:|
| **Balanced Linear SVM (selected)** | **Word + character TF-IDF; defect + consequence + corrective action** | **0.682** | 0.112 |
| Balanced logistic regression | Word TF-IDF; defect + consequence + corrective action | 0.634 | 0.116 |
| Balanced logistic regression | Word + character TF-IDF; defect only | 0.594 | 0.152 |
| **Original balanced logistic regression** | **Word TF-IDF; defect only** | **0.577** | 0.154 |
| XGBoost (shallow trees) | Word TF-IDF; defect + consequence + corrective action | 0.491 | 0.103 |
| XGBoost (shallow trees) | Word TF-IDF; defect only | 0.459 | 0.094 |
| XGBoost after SVD | Word TF-IDF + 25-dim SVD; defect only | 0.425 | 0.141 |

**Original 26-campaign holdout (EXPLORATORY):** original macro-F1 **0.476**, accuracy **57.7%**; selected Linear SVM macro-F1 **0.668**, accuracy **76.9%**. Gains are **+0.192 macro-F1 points** and **+19.2 percentage points in accuracy**. This is NOT an unbiased estimate of generalization because the holdout had been seen before the improvement work.

Five-class holdout F1 for selected SVM: Powertrain/Fuel **0.889** (9 examples), Occupant Safety **0.923** (6), Equipment/Body/Visibility **0.727** (5), Chassis/Brakes **0.800** (3), Electronics/Assistance **0.000** (3). The final category remains an important known failure.

## What changed and why

1. **Additional text context:** `DESC_DEFECT`, `CONEQUENCE_DEFECT` (source field is spelled this way), and `CORRECTIVE_ACTION` were concatenated into one model input. These are genuine published recall fields, not derived labels. Such corrective-action text may not be available for *new* dealership maintenance visits: the model therefore stays scoped to recall-campaign descriptions.
2. **Word and character features:** TF-IDF word unigrams/bigrams plus character 3–5-grams. Character features handle variants of technical terminology and word morphology.
3. **Linear SVM:** Often generalizes better than boosted trees for small, high-dimensional text datasets. XGBoost was genuinely benchmarked with both raw sparse TF-IDF and SVD-reduced features but did not improve training CV results.
4. **No information leakage within campaign:** one unique `CAMPNO` per sample, with TF-IDF fitted only on training data per fold.

## Remaining risks and limitations

- **Only 102 independent campaigns, 76 in the original training split.** The smallest classes contain 13 campaigns before splitting. Fifteen CV scores are correlated and do not represent 15 independent test sets.
- **Electronics/Assistance scored 0.000 F1** on the 26-campaign holdout (3 examples). The taxonomy combines cameras, software, and propulsion electrical systems; overlap with visibility and powertrain language is unsurprising. A larger, more balanced corpus and a reviewed taxonomy are likely more useful than tuning more algorithms on the current small set.
- **The original holdout was previously examined**; repeated experiments can exploit its quirks. We avoided *selecting* the model by holdout performance, but the final reported holdout is still exploratory.
- The classifier **does not identify VIN-specific recall applicability**. It does not improve/replace the technician-note similarity component directly, or demonstrate real-world service diagnoses.
- There is no calibration of LinearSVC outputs into probabilities, and no live Azure training execution for the upgraded model.

## Files and reproducibility

- `code/benchmark_classifiers_extended.py`: Model comparison, repeated cross-validation, exploratory holdout, and refit logic. Requires Python, scikit-learn, pandas, numpy, xgboost, matplotlib and joblib.
- `code/train_evaluate.py`: Original Part III baseline and unchanged category mapping; the new script imports its `CATEGORY_MAP`.
- `data/raw/external/nhtsa_recalls_sample.csv`: Original NHTSA campaign rows.
- `outputs/recall_classifier_extended_benchmark.json`: Full per-fold CV scores, selected model, exploratory holdout reports, exact campaign IDs in both partitions.
- `outputs/recall_classifier_extended_holdout.csv`: Per-campaign original and selected predictions.
- `outputs/classifier_benchmark_run.log`: Experiment log.
- `models/recall_component_classifier_extended.joblib`: Evaluated selected model **trained only on the 76 original training campaigns**.
- `models/recall_component_classifier_refit_102.joblib`: The same selected pipeline subsequently retrained on **all 102 campaigns for prototype inference**. The refit has **no new untouched holdout** and must not be represented as having independent evaluation results.

### Reproduce

From this package root:

```bash
python -m pip install -r requirements-classifier.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python code/benchmark_classifiers_extended.py --root .
```

### Example prototype inference

```python
import joblib
import pandas as pd

artifact = joblib.load('models/recall_component_classifier_refit_102.joblib')
data = pd.read_csv('data/raw/external/nhtsa_recalls_sample.csv', dtype=str).fillna('')
examples = data.drop_duplicates('CAMPNO').head(3)
text = (examples['DESC_DEFECT'] + ' ' + examples['CONEQUENCE_DEFECT'] + ' ' + examples['CORRECTIVE_ACTION'])
encoded = artifact['pipeline'].predict(text)
predicted_categories = artifact['classes'][encoded]
print(predicted_categories)
```

The outputs are **suggested component categories**, not recalls confirmed for individual vehicles. Do not interpret raw LinearSVC decision scores as calibrated probabilities.

## Next steps

Acquire additional independent NHTSA campaigns and have reviewers validate or adjust the five-category mapping, prioritizing Electronics/Assistance. Evaluate on a fresh campaign-level holdout rather than reusing the original 26 campaigns.
