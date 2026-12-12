# Initial Dataset Exploration

Date: 2026-12-08
Dataset: `data/raw/indian_banking_transactions.csv`
Published source: [Kaggle data card](https://www.kaggle.com/datasets/belbino/indian-banking-transactions-20192024)

## Dataset and quality findings

- 550,000 rows and 20 columns.
- `transaction_id` is unique for every row; there are no exact duplicate rows.
- 79,916 distinct customers; median 7 transactions per customer.
- Target `is_fraud`: 545,127 zeros and 4,873 ones (0.89%). Kaggle defines 1 as fraudulent and 0 as legitimate.
- `loan_type` has 377,134 missing values. It is missing for all `has_loan = 0` rows and for 10.1% of `has_loan = 1` rows.
- Transaction dates parse successfully. The file has 110k-ish rows in each of 2019–2023, but only 295 in 2024.
- `transaction_hour` matches the hour parsed from `transaction_time` on all 550,000 rows; these two fields duplicate time-of-day information.
- 4,722 customers have at least one fraud-labeled transaction; 148 have more than one.

## Fraud rate summaries

Rates are the share labeled fraud within each group. These are descriptive comparisons, not proof that a field causes or reliably predicts fraud.

| Group | Transactions | Fraud cases | Fraud rate |
| --- | ---: | ---: | ---: |
| RTGS | 32,964 | 611 | 1.85% |
| Cheque | 21,711 | 256 | 1.18% |
| UPI | 153,986 | 1,211 | 0.79% |
| Success status | 506,247 | 4,465 | 0.88% |
| Pending status | 10,829 | 103 | 0.95% |
| Failed status | 21,905 | 205 | 0.94% |
| Reversed status | 11,019 | 100 | 0.91% |

Fraud rates by channel range from 0.85% (ATM) to 0.95% (Branch). Rates by year stay around 0.87–0.90% for 2019–2023; the 2024 sample (295 transactions, 2 fraud labels) is too small for a useful comparison.

Fraud-labeled transactions have a higher mean amount (119,446.21) than non-fraud-labeled transactions (29,106.69), while their medians are closer (2,691.95 vs. 2,030.99). The mean/median gap suggests skewed amount distributions; inspect quantiles and extreme values before drawing conclusions.

## Kaggle-described synthetic pattern

The Kaggle card says fraud probability is elevated for transactions between 10 PM and 6 AM with an amount above INR 500,000. In this file, 2,028 rows meet that condition; 157 are labeled fraud (7.74%). Outside that group, 4,716 of 547,972 rows are labeled fraud (0.86%). This is roughly nine times the rate, but most transactions meeting the condition (1,871 of 2,028) are still labeled non-fraud. Treat this as a property of this synthetic dataset, not an established real-world rule.

## Column timing and leakage review

The Kaggle data card defines `account_balance` as the account balance **after** the transaction, and `transaction_status` as the **final** status. For a platform that scores a transaction before it is processed, both fields are unavailable at decision time and should be excluded from model inputs. Revisit only if the product's scoring moment is explicitly later and those fields are available then.

`transaction_hour` is redundant with `transaction_time`; retain one time representation in any future feature set. `transaction_id` is unique for every row and should be treated as an identifier, not a predictive input. `customer_id` repeats across the data; later evaluation must account for customer overlap according to the intended deployment setting.

## Next questions before preparation

1. Decide the prediction moment: before transaction processing or after final status is known. The intended use is pre-transaction investigation, so this report assumes before processing.
2. Confirm the label-generation details beyond the published elevated-risk pattern; the data card does not provide a complete audit trail for each label.
3. Decide how to represent `loan_type` missingness: expected when no loan exists, but 10.1% missing among active borrowers.
4. Review distributions and invalid values in all numeric and categorical columns, then define a documented cleaning plan.

## Status at the time of this initial report

This file records the first exploratory review. Later validation, feature planning, and baseline results are documented in `03_validation.md`, `04_stage5_features.md`, and `06_baseline_results.md`.


