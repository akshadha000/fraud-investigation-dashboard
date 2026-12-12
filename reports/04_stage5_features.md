# Stage 5 — Feature and Evaluation Plan

## Prediction moment

The project is designed to score a transaction when it is requested, before processing. This makes the output useful for an analyst or a step-up review, and prevents use of facts that only exist after the event.

## Baseline inputs

The baseline uses only information available in the transaction request or its immediate context:

- Transaction amount, transformed with `log1p` because the distribution is strongly right-skewed.
- Time of day, day of week, and month derived from the transaction timestamp.
- Account type, transaction type, transaction direction, merchant category, state, and channel.

Customer and transaction IDs are retained in the prepared data for traceability but never used as model features. Credit score, loan fields, and KYC status are held out until their snapshot timing is confirmed. `account_balance` is post-transaction; `transaction_status` is final; both are excluded. `transaction_hour` is redundant with the timestamp.

A second model adds one explicit domain rule from the Kaggle data card: late night (22:00–05:59) AND amount above INR 500,000. This is kept as a separate comparison because it may simply reproduce the synthetic label-generation pattern.

## Evaluation split

- Training: 2019–2022 (440,121 rows; 3,890 fraud labels).
- Test: 2023 (109,584 rows; 981 fraud labels).
- Excluded from the primary test: 2024 (295 rows, too small for a dependable holdout).

This tests future-period ranking. Customer IDs are excluded as features, but customers can occur in both periods; that reflects scoring later transactions from a population that may include returning customers. It does not measure performance on only brand-new customers.

## Evaluation measures

Average precision is the primary ranking measure because fraud is rare; compare it with test-set prevalence (0.90%), the no-skill average-precision reference. ROC-AUC is included as a secondary ranking measure. We also report precision/recall at a 0.50 threshold for reference and precision/recall among the top 1% of scores as an example investigation capacity.

Threshold 0.50 is not an operational decision threshold. A real threshold must be selected with analysts based on review capacity, fraud loss, and customer friction.
