# Raw Data Validation Results

Date: 2026-12-08
Input: `data/raw/indian_banking_transactions.csv`
Script: `scripts/validate_data.py`

## Checks that passed

- No duplicate `transaction_id` values.
- `is_fraud` and `has_loan` contain only 0 and 1.
- No transaction amounts are zero or negative.
- No account balances are negative.
- All credit scores are within the Kaggle-described 300–900 range.
- All transaction hours are between 0 and 23.
- All dates and times parse successfully.

## Loan fields

| has_loan | Rows | Missing loan_type | Missing loan_type % | Nonzero EMI rows |
| --- | ---: | ---: | ---: | ---: |
| 0 | 357,712 | 357,712 | 100.0% | 0 |
| 1 | 192,288 | 19,422 | 10.1% | 192,288 |

The missing `loan_type` values when `has_loan = 0` are consistent with no active loan. The 19,422 missing values among active borrowers are labeled “Unknown” in the prepared copy rather than guessed. EMI is present for every row and nonzero for every active borrower in this file.

## Preparation completed

`scripts/prepare_data.py` creates `data/processed/transactions_prepared.csv` as a separate 550,000-row, 16-column copy. The raw CSV is left unchanged. The prepared copy combines date and time into `transaction_timestamp`, excludes `account_balance` (after-transaction) and `transaction_status` (final), removes redundant `transaction_hour`, and keeps the two IDs only for traceability. It retains `is_fraud` as the target. Profile timing for credit score, loan fields, and KYC remains to be confirmed before model use.

Stage 6 subsequently trained an initial baseline; see `06_baseline_results.md`.

