"""Pre-score the synthetic demo slice so the local review screen loads quickly."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "processed" / "transactions_prepared.csv"
MODEL_PATH = ROOT / "models" / "logistic_baseline.joblib"
OUTPUT_PATH = ROOT / "data" / "processed" / "demo_queue_2023.csv"


def main() -> None:
    columns = [
        "transaction_id", "customer_id", "transaction_timestamp", "account_type",
        "transaction_type", "transaction_amount", "transaction_direction",
        "merchant_category", "state", "channel",
    ]
    df = pd.read_csv(DATA_PATH, usecols=columns, low_memory=False)
    df["transaction_timestamp"] = pd.to_datetime(df["transaction_timestamp"], errors="raise")
    df = df[df["transaction_timestamp"].dt.year.eq(2023)].copy()
    df["log_transaction_amount"] = np.log1p(df["transaction_amount"])
    df["hour"] = df["transaction_timestamp"].dt.hour
    df["day_of_week"] = df["transaction_timestamp"].dt.day_of_week
    df["month"] = df["transaction_timestamp"].dt.month

    bundle = joblib.load(MODEL_PATH)
    df["experimental_score"] = bundle["pipeline"].predict_proba(df[bundle["features"]])[:, 1]

    # Keep only fields needed for review. The synthetic target label is never loaded.
    output_columns = [
        "transaction_id", "customer_id", "transaction_timestamp", "transaction_type",
        "transaction_amount", "transaction_direction", "merchant_category", "state",
        "channel", "experimental_score",
    ]
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df[output_columns].sort_values("experimental_score", ascending=False).to_csv(OUTPUT_PATH, index=False)
    print(f"Saved {len(df):,} unlabeled demo queue rows to {OUTPUT_PATH}")
    print("Fraud labels were not loaded or exported. Scores are experimental rankings only.")


if __name__ == "__main__":
    main()
