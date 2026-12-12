"""Add only strictly earlier, non-label customer history features."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = ROOT / "data" / "processed" / "transactions_prepared.csv"
OUTPUT_PATH = ROOT / "data" / "processed" / "transactions_with_history.csv"


def main() -> None:
    df = pd.read_csv(INPUT_PATH, low_memory=False)
    df["transaction_timestamp"] = pd.to_datetime(df["transaction_timestamp"], errors="raise")

    # Group exact-time transactions together so one transaction cannot see another
    # transaction from the same customer at the same timestamp as prior history.
    by_time = (
        df.groupby(["customer_id", "transaction_timestamp"], as_index=False, sort=False)
        .agg(
            same_time_amount_sum=("transaction_amount", "sum"),
            same_time_transaction_count=("transaction_id", "size"),
        )
        .sort_values(["customer_id", "transaction_timestamp"], kind="stable")
        .reset_index(drop=True)
    )
    groups = by_time.groupby("customer_id", sort=False)
    by_time["prior_transaction_count"] = (
        groups["same_time_transaction_count"].cumsum() - by_time["same_time_transaction_count"]
    )
    prior_amount_sum = groups["same_time_amount_sum"].cumsum() - by_time["same_time_amount_sum"]
    by_time["prior_average_amount"] = (
        prior_amount_sum / by_time["prior_transaction_count"].replace(0, np.nan)
    )
    previous_time = groups["transaction_timestamp"].shift(1)
    by_time["hours_since_previous_transaction"] = (
        by_time["transaction_timestamp"] - previous_time
    ).dt.total_seconds() / 3600

    history_columns = [
        "customer_id", "transaction_timestamp", "prior_transaction_count",
        "prior_average_amount", "hours_since_previous_transaction",
    ]
    output = df.merge(
        by_time[history_columns],
        on=["customer_id", "transaction_timestamp"],
        how="left",
        validate="many_to_one",
        sort=False,
    )
    if len(output) != len(df):
        raise ValueError("History feature join changed the number of transaction rows.")

    has_history = output["prior_transaction_count"].gt(0)
    output["has_prior_history"] = has_history.astype(int)
    output["log_prior_transaction_count"] = np.log1p(output["prior_transaction_count"])
    output["log_prior_average_amount"] = np.log1p(output["prior_average_amount"].fillna(0))
    output["log_hours_since_previous"] = np.log1p(
        output["hours_since_previous_transaction"].fillna(0).clip(lower=0)
    )
    safe_prior_average = output["prior_average_amount"].where(has_history)
    amount_ratio = output["transaction_amount"] / safe_prior_average
    output["log_amount_vs_prior_average"] = np.log1p(amount_ratio.fillna(0).clip(lower=0))

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT_PATH, index=False)
    print(f"Saved: {OUTPUT_PATH}")
    print(f"Rows preserved: {len(output):,}")
    print(f"Rows with prior customer history: {has_history.sum():,}")
    print(f"Rows without prior history: {(~has_history).sum():,}")
    print("History values use earlier timestamps only; simultaneous transactions are grouped together.")
    print("Fraud labels are not used to build history features; raw and prepared files are unchanged.")


if __name__ == "__main__":
    main()
