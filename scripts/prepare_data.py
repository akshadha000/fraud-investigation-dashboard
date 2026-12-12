"""Create a pre-transaction analysis copy; keep the raw CSV unchanged."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "indian_banking_transactions.csv"
OUTPUT_DIR = ROOT / "data" / "processed"
OUTPUT_PATH = OUTPUT_DIR / "transactions_prepared.csv"

# Identifiers stay in the output so an analyst can trace a row, but are not features.
ID_COLUMNS = ["transaction_id", "customer_id"]
# Candidate predictors; timing still needs confirmation for profile fields.
CANDIDATE_COLUMNS = [
    "account_type",
    "transaction_type",
    "transaction_amount",
    "transaction_direction",
    "merchant_category",
    "state",
    "credit_score",
    "has_loan",
    "loan_type",
    "emi_amount",
    "channel",
    "kyc_status",
]
TARGET_COLUMN = "is_fraud"


def main() -> None:
    df = pd.read_csv(RAW_PATH, low_memory=False)

    # Build one timestamp from the original date and time fields.
    df["transaction_timestamp"] = pd.to_datetime(
        df["transaction_date"] + " " + df["transaction_time"],
        format="%Y-%m-%d %H:%M",
        errors="raise",
    )

    # Missing type means no active loan when has_loan=0; missing among borrowers
    # remains explicitly unknown rather than being guessed.
    no_loan = df["has_loan"].eq(0)
    df.loc[no_loan & df["loan_type"].isna(), "loan_type"] = "No active loan"
    df.loc[~no_loan & df["loan_type"].isna(), "loan_type"] = "Unknown"

    keep = ID_COLUMNS + ["transaction_timestamp"] + CANDIDATE_COLUMNS + [TARGET_COLUMN]
    prepared = df[keep].copy()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    prepared.to_csv(OUTPUT_PATH, index=False)

    print(f"Saved prepared copy: {OUTPUT_PATH}")
    print(f"Shape: {prepared.shape[0]:,} rows x {prepared.shape[1]} columns")
    print("Raw file was not changed.")
    print("Excluded post-transaction/final fields: account_balance, transaction_status")
    print("Excluded redundant time field: transaction_hour (it matches transaction_time)")
    print("Identifiers retained for traceability only: " + ", ".join(ID_COLUMNS))
    print("Loan type values after handling missingness:")
    print(prepared["loan_type"].value_counts(dropna=False).to_string())
    print("\nTarget counts:")
    print(prepared[TARGET_COLUMN].value_counts(dropna=False).to_string())


if __name__ == "__main__":
    main()

