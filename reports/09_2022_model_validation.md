# 2022 Model Validation — Logistic vs. Histogram Boosting

Script: `scripts/compare_models_2022.py`
Training period: 2019–2021 (329,874 rows; 2,930 fraud labels)
Validation period: 2022 (110,247 rows; 960 fraud labels)
Validation fraud prevalence: 0.87%

| Model | Average precision | ROC-AUC | Top 1% precision | Fraud found in top 1% | Recall in top 1% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression | 0.0151 | 0.5435 | 3.54% | 39 / 1,103 | 4.06% |
| HistGradientBoosting | 0.0177 | 0.5434 | 7.62% | 84 / 1,103 | 8.75% |
| No-skill AP reference | 0.0087 | — | — | — | — |

Histogram boosting roughly doubles average precision and more than doubles top-1% precision versus the logistic model on this validation period. ROC-AUC remains around 0.54, so separation is still weak. This makes the tree model a candidate for further evaluation, not an approved production model.

The tree uses native categorical handling and can learn nonlinear splits and interactions among amount, time, and transaction categories. [Scikit-learn documentation](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html)

`models/hist_gradient_boosting_2022_candidate.joblib` is trained only on 2019–2021. `reports/09_2022_model_validation.json` contains the saved metrics. The 2022 period is a validation set for selection, not a final untouched test.

## Next product step

Build a local analyst-workflow prototype with clearly labeled experimental scores, transaction context, capacity controls, and manual dispositions. Do not automate transaction blocks. Before any claims about model usefulness, investigate why the LR queue was RTGS-only and assess candidate-model behavior by segment. Real-user deployment requires authorized real data and a new temporal validation period.
