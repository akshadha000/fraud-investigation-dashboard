"""Inspect downloaded transaction data before cleaning or modeling."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw"
LABEL_HINTS = ("fraud", "label", "target", "is_scam")
POST_EVENT_HINTS = ("review", "investigation", "chargeback", "resolution", "recovery", "dispute", "decision")


def main() -> None:
    files = sorted(DATA.glob("*.csv"))
    if not files:
        print(f"No CSV files found in {DATA}")
        print("Download the dataset, then place its CSV file(s) in data/raw/.")
        return

    for path in files:
        df = pd.read_csv(path, low_memory=False)
        print(f"\n{'=' * 78}\n{path.name}\n{'=' * 78}")
        print(f"Shape: {df.shape[0]:,} rows x {df.shape[1]} columns")
        print("Columns:")
        for col in df.columns:
            values = df[col].dropna().astype(str).head(3).tolist()
            print(f"  {col}: examples={values}; dtype={df[col].dtype}")
        missing = df.isna().sum().sort_values(ascending=False)
        print("\nMissing values:")
        print(missing[missing.gt(0)].to_string() or "  None")
        print(f"Exact duplicate rows: {df.duplicated().sum():,}")

        labels = [c for c in df.columns if any(h in c.lower() for h in LABEL_HINTS)]
        print("\nCandidate label columns:", labels or "none spotted")
        for col in labels:
            print(f"{col} values (including missing):\n{df[col].value_counts(dropna=False).to_string()}")
        possible_leaks = [c for c in df.columns if any(h in c.lower() for h in POST_EVENT_HINTS)]
        possible_leaks += [c for c in ["account_balance", "transaction_status"] if c in df.columns and c not in possible_leaks]
        print("Possible post-outcome leakage fields:", possible_leaks or "none spotted")
        for col in df.columns:
            name = col.lower()
            if name.endswith("_id") or name == "id" or "transaction_id" in name:
                print(f"ID check {col}: {df[col].nunique(dropna=True):,} distinct / {len(df):,} rows")
                if df[col].duplicated().any():
                    print(f"  repeated {col} rows: {df[col].duplicated(keep=False).sum():,}")

        if "is_fraud" in df.columns:
            for column in ["transaction_type", "transaction_status", "channel"]:
                if column in df.columns:
                    summary = df.groupby(column, dropna=False)["is_fraud"].agg(
                        transactions="count", fraud_cases="sum", fraud_rate="mean"
                    )
                    summary["fraud_rate_percent"] = (summary["fraud_rate"] * 100).round(2)
                    print(f"\nFraud counts and rates by {column}:")
                    print(summary[["transactions", "fraud_cases", "fraud_rate_percent"]].to_string())

            if {"transaction_hour", "transaction_amount"}.issubset(df.columns):
                late_night = (df["transaction_hour"] >= 22) | (df["transaction_hour"] < 6)
                large_amount = df["transaction_amount"] > 500000
                described_pattern = late_night & large_amount
                pattern_summary = df.assign(described_pattern=described_pattern).groupby("described_pattern")["is_fraud"].agg(
                    transactions="size", fraud_cases="sum", fraud_rate="mean"
                )
                pattern_summary["fraud_rate_percent"] = (pattern_summary["fraud_rate"] * 100).round(2)
                print("\nKaggle-described pattern check (late night and amount > INR 500,000):")
                print(pattern_summary[["transactions", "fraud_cases", "fraud_rate_percent"]].to_string())

            if "transaction_amount" in df.columns:
                print("\nTransaction amount summary by fraud label:")
                print(df.groupby("is_fraud")["transaction_amount"].agg(
                    ["count", "mean", "median", "min", "max"]
                ).round(2).to_string())

            if "customer_id" in df.columns:
                customers = df.groupby("customer_id")["is_fraud"].agg(
                    transactions="size", fraud_cases="sum"
                )
                print("\nCustomer history summary:")
                print(f"Unique customers: {len(customers):,}")
                print(f"Median transactions per customer: {customers['transactions'].median():.0f}")
                print(f"Customers with at least one fraud label: {(customers['fraud_cases'] > 0).sum():,}")
                print(f"Customers with more than one fraud label: {(customers['fraud_cases'] > 1).sum():,}")

        dates = None
        if "transaction_date" in df.columns:
            dates = pd.to_datetime(df["transaction_date"], errors="coerce")
            print(f"\nTransaction date range: {dates.min()} to {dates.max()}")
            print(f"Unparseable transaction dates: {dates.isna().sum():,}")
            if "is_fraud" in df.columns:
                by_year = df.assign(transaction_year=dates.dt.year).groupby("transaction_year")["is_fraud"].agg(
                    transactions="count", fraud_cases="sum", fraud_rate="mean"
                )
                by_year["fraud_rate_percent"] = (by_year["fraud_rate"] * 100).round(2)
                print("\nFraud counts and rates by year:")
                print(by_year[["transactions", "fraud_cases", "fraud_rate_percent"]].to_string())

        if "transaction_hour" in df.columns and "transaction_time" in df.columns:
            parsed_hours = pd.to_datetime(df["transaction_time"], format="%H:%M", errors="coerce").dt.hour
            valid = parsed_hours.notna() & df["transaction_hour"].notna()
            mismatches = (parsed_hours[valid] != df.loc[valid, "transaction_hour"]).sum()
            print(f"\nTransaction time/hour check: {mismatches:,} mismatches across {valid.sum():,} parseable rows")

    print("\nReview notes:")
    print("  Confirm remaining label-generation details and decide what point in time a prediction represents.")
    print("  A name-based leakage scan is only a clue; check when each field becomes available.")
    print("  Kaggle defines account_balance as post-transaction and transaction_status as final; review both for leakage.")
    print("  customer_id repeats; if evaluating later, choose a split that matches the intended use.")
    print("  This script does not clean data or train a model.")


if __name__ == "__main__":
    main()






