# Stage 6 — Baseline Results

## Setup

Two regularized Logistic Regression pipelines were trained. Numeric fields are standardized and categorical fields are one-hot encoded; preprocessing is fitted on training data only. Class weights are balanced to account for the rare fraud label. No resampling or synthetic examples were added. The split and selected fields are described in `04_stage5_features.md`.

- Training period: 2019–2022, 440,121 transactions and 3,890 fraud labels.
- Test period: 2023, 109,584 transactions and 981 fraud labels.
- Test fraud prevalence: 0.895%, the no-skill average-precision reference.

## Results

| Model | Average precision | ROC-AUC | Top 1% queue precision | Fraud found in top 1% | Top 1% recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression, transaction features | 0.0140 | 0.5524 | 4.20% | 46 / 1,096 | 4.69% |
| Logistic Regression + Kaggle-described rule | 0.0154 | 0.5523 | 4.65% | 51 / 1,096 | 5.20% |
| No-skill average-precision reference | 0.0090 | — | — | — | — |

The rule comparison gives a small average-precision lift, while ROC-AUC stays near 0.55. This is weak separation. The rule is documented as part of this synthetic dataset's risk-generation description, so its lift may not generalize outside this data.

At the default 0.50 threshold, the first model flags 36,392 transactions (33.2% of the test set), including 36,013 false positives, and finds 379 of 981 fraud labels. That alert volume is too high for a practical analyst queue. The class-weighted scores are for ranking and have not been calibrated as real-world fraud probabilities.

## Artifacts

- Training script: `scripts/train_baseline.py`
- Metrics: `06_baseline_metrics.json`
- Baseline pipeline: `../models/logistic_baseline.joblib`
- Rule comparison pipeline: `../models/logistic_rule_comparison.joblib`

The pipeline includes preprocessing and the classifier together, preventing a future app from accidentally encoding categories differently from training.

## Decision

Stage 6 is complete as a benchmark. Neither model is suitable for real decisions or deployment. The next modeling stage should improve temporal and customer-history features, confirm profile-field timing, examine threshold trade-offs with a review-capacity target, and test robustness. Because the data is synthetic, any useful system for real users will require properly authorized real transaction data and fresh validation.
