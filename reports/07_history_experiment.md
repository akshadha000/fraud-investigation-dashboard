# Stage 7 — Prior Customer History Experiment

## Question

Do simple transaction-history features improve future-period fraud ranking when they use only information available before the current transaction?

## Feature construction

`scripts/build_history_features.py` creates a separate `data/processed/transactions_with_history.csv`. It derives prior transaction count, prior average amount, time since the previous transaction, amount relative to the prior average, and whether any earlier transaction exists for that customer.

The code sorts by customer and timestamp, groups transactions with the same exact timestamp, and computes each group's history from strictly earlier timestamps. This matters because two rows share the same customer and exact timestamp in this dataset. Fraud labels are never used in the history calculations. The raw and prepared files remain unchanged.

## Results on the same 2023 holdout

| Model | Average precision | ROC-AUC | Fraud found in top 1% |
| --- | ---: | ---: | ---: |
| Transaction-only logistic | 0.0140 | 0.5524 | 46 of 1,096 |
| Logistic with prior-customer history | 0.0141 | 0.5510 | 46 of 1,096 |

The history features did not produce a meaningful improvement. They remain a useful and correctly time-ordered feature experiment, but they do not make this baseline ready for analysts.

## Evaluation caution

The 2023 period has now been used for several comparisons, so it should be treated as a development benchmark rather than a fresh final test. For further model selection, use 2022 as a validation period with training restricted to 2019–2021, then report 2023 as an already-observed secondary benchmark. A truly untouched temporal test will require new later-period data; the 295 rows from 2024 are too few.

## Next direction

Before investing in a production model, analyze error patterns by transaction type and alert capacity, then compare a nonlinear model on a validation split that does not reuse 2023. Real-use claims still require authorized real data and a controlled investigator pilot.
