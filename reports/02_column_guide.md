# Column Guide and Feature Timing

Dataset: `data/raw/indian_banking_transactions.csv`

Definitions below come from the [Kaggle data card](https://www.kaggle.com/datasets/belbino/indian-banking-transactions-20192024). The timing recommendations are project decisions for an intended system that scores a transaction before processing. Revisit them if the platform is designed to score at a later point.

| Column | Published meaning | Initial project treatment |
| --- | --- | --- |
| `transaction_id` | Unique transaction identifier | Identifier only; exclude as a predictive input. |
| `customer_id` | Anonymized customer identifier | Use to group history and prevent accidental customer overlap in validation; not a direct predictive input. |
| `transaction_date` | Transaction date | Candidate input; parse as date/time and use only information available at scoring. |
| `transaction_time` | Transaction time | Candidate time input. It represents the same hour as `transaction_hour`. |
| `account_type` | Account type | Candidate input; confirm the account attribute is available before scoring. |
| `transaction_type` | Payment method, such as UPI | Candidate input. |
| `transaction_amount` | Transaction value in INR | Candidate input; check unusual values and skew before transformations. |
| `transaction_direction` | Debit or credit money flow | Candidate input if known when the transaction is requested. |
| `account_balance` | Account balance **after** the transaction | Exclude for pre-transaction scoring; it is post-transaction information. |
| `merchant_category` | Merchant or transaction-purpose category | Candidate input; confirm availability for each transaction type. |
| `state` | State of the transaction | Candidate input if known at scoring time. |
| `credit_score` | Customer credit score (300–900) | Candidate only after confirming when the score was measured and available. |
| `has_loan` | Whether the customer has an active loan | Candidate input; confirm the snapshot timing. |
| `loan_type` | Type of active loan | Candidate input; handle expected missingness for customers with no loan and investigate missing values for borrowers. |
| `emi_amount` | Monthly EMI amount in INR | Candidate only after confirming it is known at scoring time and checking its relationship to loan status. |
| `transaction_status` | **Final** transaction status | Exclude for pre-processing scoring; final status is determined after processing. |
| `channel` | Platform used for the transaction | Candidate input if known at scoring time. |
| `kyc_status` | Customer KYC verification status | Potential candidate; confirm whether this snapshot existed at scoring time. |
| `is_fraud` | Target: 1 fraudulent, 0 legitimate | Outcome label only; never include as an input. |
| `transaction_hour` | Hour of transaction (0–23) | Redundant with `transaction_time`; use one time representation, not both. |

## Why prediction timing matters

A feature can look strongly associated with fraud because it was recorded after the event. A model using that information would not be able to make the intended early decision. The source explicitly identifies `account_balance` as post-transaction and `transaction_status` as final, so both are excluded for the pre-transaction investigation use case.

The Kaggle card describes the dataset as synthetic and says the fraud probability is elevated for late-night transactions over INR 500,000. The project should report that as a property of this dataset, not as a validated rule for real banking traffic.

## Still to verify

- Exact label-generation details beyond the published high-risk pattern.
- The snapshot times for credit score, loan fields, and KYC status.
- How `merchant_category` is assigned to non-merchant payment types.
- Whether customer identifiers are stable through the full dataset.
