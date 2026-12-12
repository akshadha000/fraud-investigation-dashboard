"""Inspect how the previously evaluated 2023 baseline behaves by transaction type."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "processed" / "transactions_prepared.csv"
MODEL_PATH = ROOT / "models" / "logistic_baseline.joblib"
OUT_PATH = ROOT / "reports" / "08_2023_type_diagnostics.csv"


def main() -> None:
    df = pd.read_csv(DATA_PATH, low_memory=False)
    df["transaction_timestamp"] = pd.to_datetime(df["transaction_timestamp"], errors="raise")
    df["log_transaction_amount"] = np.log1p(df["transaction_amount"])
    df["hour"] = df["transaction_timestamp"].dt.hour
    df["day_of_week"] = df["transaction_timestamp"].dt.day_of_week
    df["month"] = df["transaction_timestamp"].dt.month

    model_bundle = joblib.load(MODEL_PATH)
    model = model_bundle["pipeline"]
    features = model_bundle["features"]
    test = df[df["transaction_timestamp"].dt.year.eq(2023)].copy()
    test["score"] = model.predict_proba(test[features])[:, 1]
    test["flagged_at_05"] = test["score"] >= 0.5

    overall_top_n = max(1, int(np.ceil(len(test) * 0.01)))
    test["in_global_top_1_percent"] = False
    test.loc[test["score"].nlargest(overall_top_n).index, "in_global_top_1_percent"] = True

    rows = []
    for transaction_type, group in test.groupby("transaction_type", dropna=False):
        labels = group["is_fraud"].astype(int)
        selected = group["in_global_top_1_percent"]
        flags = group["flagged_at_05"]
        row = {
            "transaction_type": transaction_type,
            "transactions": len(group),
            "fraud_cases": int(labels.sum()),
            "fraud_rate_percent": round(float(labels.mean() * 100), 3),
            "average_precision": float(average_precision_score(labels, group["score"])),
            "roc_auc": float(roc_auc_score(labels, group["score"])) if labels.nunique() == 2 else None,
            "in_global_top_1_percent": int(selected.sum()),
            "fraud_found_in_global_top_1_percent": int(labels[selected].sum()),
            "top_queue_precision_percent": round(float(labels[selected].mean() * 100), 2) if selected.any() else 0.0,
            "fraud_found_at_threshold_05": int(labels[flags].sum()),
            "alerts_at_threshold_05": int(flags.sum()),
        }
        rows.append(row)

    report = pd.DataFrame(rows).sort_values("fraud_cases", ascending=False)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(OUT_PATH, index=False)
    print(f"2023 rows: {len(test):,}; global top-1% queue size: {overall_top_n:,}")
    print(report.to_string(index=False))
    print(f"\nSaved cohort diagnostics: {OUT_PATH}")
    print("2023 was already used for model comparisons; this is exploratory error analysis, not a fresh test.")


if __name__ == "__main__":
    main()
