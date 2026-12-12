"""Check basic value and category quality without changing the raw CSV."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "raw" / "indian_banking_transactions.csv"


def main() -> None:
    df = pd.read_csv(CSV_PATH, low_memory=False)
    print(f"Loaded {len(df):,} rows and {len(df.columns)} columns from {CSV_PATH.name}")

    checks = {
        "duplicate transaction IDs": df["transaction_id"].duplicated().sum(),
        "fraud labels outside 0/1": (~df["is_fraud"].isin([0, 1])).sum(),
        "has_loan values outside 0/1": (~df["has_loan"].isin([0, 1])).sum(),
        "non-positive transaction amounts": (df["transaction_amount"] <= 0).sum(),
        "negative account balances": (df["account_balance"] < 0).sum(),
        "credit scores outside 300-900": (~df["credit_score"].between(300, 900)).sum(),
        "transaction hours outside 0-23": (~df["transaction_hour"].between(0, 23)).sum(),
    }
    print("\nBasic validity checks (expected 0 unless otherwise explained):")
    for name, count in checks.items():
        print(f"  {name}: {count:,}")

    dates = pd.to_datetime(df["transaction_date"], errors="coerce")
    times = pd.to_datetime(df["transaction_time"], format="%H:%M", errors="coerce")
    print(f"  unparseable dates: {dates.isna().sum():,}")
    print(f"  unparseable times: {times.isna().sum():,}")

    loan_summary = df.groupby("has_loan", dropna=False).agg(
        rows=("transaction_id", "size"),
        missing_loan_type=("loan_type", lambda s: s.isna().sum()),
        missing_emi=("emi_amount", lambda s: s.isna().sum()),
        nonzero_emi=("emi_amount", lambda s: (s.fillna(0) != 0).sum()),
    )
    loan_summary["loan_type_missing_percent"] = (
        loan_summary["missing_loan_type"] / loan_summary["rows"] * 100
    ).round(2)
    print("\nLoan-field consistency:")
    print(loan_summary.to_string())

    print("\nObserved category values:")
    for column in [
        "account_type", "transaction_type", "transaction_direction",
        "merchant_category", "transaction_status", "channel", "kyc_status", "state",
    ]:
        if column in df.columns:
            print(f"\n{column}:")
            print(df[column].value_counts(dropna=False).to_string())

    print("\nNo rows were changed. Review anomalies before deciding what to clean.")


if __name__ == "__main__":
    main()
