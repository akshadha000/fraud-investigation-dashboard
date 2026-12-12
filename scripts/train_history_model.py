"""Compare transaction-only and prior-customer-history logistic models."""
from math import ceil
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "processed" / "transactions_with_history.csv"
REPORT_DIR = ROOT / "reports"
MODEL_DIR = ROOT / "models"

BASE_NUMERIC = ["log_transaction_amount", "hour", "day_of_week", "month"]
HISTORY_NUMERIC = [
    "has_prior_history",
    "log_prior_transaction_count",
    "log_prior_average_amount",
    "log_hours_since_previous",
    "log_amount_vs_prior_average",
]
CATEGORICAL = [
    "account_type", "transaction_type", "transaction_direction",
    "merchant_category", "state", "channel",
]
TARGET = "is_fraud"
TRAIN_END = pd.Timestamp("2023-01-01")
TEST_END = pd.Timestamp("2024-01-01")


def build_pipeline(numeric_features: list[str]) -> Pipeline:
    preprocess = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), numeric_features),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        ]
    )
    return Pipeline([
        ("preprocess", preprocess),
        ("classifier", LogisticRegression(class_weight="balanced", max_iter=1000)),
    ])


def evaluate(model: Pipeline, X: pd.DataFrame, y: pd.Series) -> dict:
    scores = model.predict_proba(X)[:, 1]
    review_n = max(1, ceil(len(y) * 0.01))
    top_positions = np.argsort(scores)[-review_n:]
    found = int(y.iloc[top_positions].sum())
    return {
        "average_precision": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "top_1_percent_review_queue": {
            "reviewed": int(review_n),
            "fraud_found": found,
            "precision": float(found / review_n),
            "recall": float(found / int(y.sum())),
        },
    }


def main() -> None:
    df = pd.read_csv(DATA_PATH, low_memory=False)
    df["transaction_timestamp"] = pd.to_datetime(df["transaction_timestamp"], errors="raise")
    df["log_transaction_amount"] = np.log1p(df["transaction_amount"])
    df["hour"] = df["transaction_timestamp"].dt.hour
    df["day_of_week"] = df["transaction_timestamp"].dt.day_of_week
    df["month"] = df["transaction_timestamp"].dt.month

    train_mask = df["transaction_timestamp"] < TRAIN_END
    test_mask = (df["transaction_timestamp"] >= TRAIN_END) & (df["transaction_timestamp"] < TEST_END)
    train, test = df.loc[train_mask], df.loc[test_mask]
    y_train, y_test = train[TARGET].astype(int), test[TARGET].astype(int)
    if y_train.nunique() < 2 or y_test.nunique() < 2:
        raise ValueError("Both temporal partitions must contain both fraud labels.")

    base_features = BASE_NUMERIC + CATEGORICAL
    history_features = BASE_NUMERIC + HISTORY_NUMERIC + CATEGORICAL
    results = {}
    fitted_models = {}
    for name, features in [
        ("transaction_only", base_features),
        ("with_prior_customer_history", history_features),
    ]:
        if train[features].isna().any().any() or test[features].isna().any().any():
            raise ValueError(f"Selected features for {name} contain missing values.")
        model = build_pipeline(BASE_NUMERIC if name == "transaction_only" else BASE_NUMERIC + HISTORY_NUMERIC)
        model.fit(train[features], y_train)
        results[name] = evaluate(model, test[features], y_test)
        fitted_models[name] = {"pipeline": model, "features": features}

    metrics = {
        "train_period": "2019-01-01 through 2022-12-31",
        "test_period": "2023-01-01 through 2023-12-31",
        "train_rows": int(len(train)),
        "train_fraud_cases": int(y_train.sum()),
        "test_rows": int(len(test)),
        "test_fraud_cases": int(y_test.sum()),
        "test_fraud_prevalence_no_skill_average_precision_reference": float(y_test.mean()),
        "history_features": HISTORY_NUMERIC,
        "history_definition": "Strictly earlier transactions for the same customer; exact-timestamp ties share the same prior history; no fraud labels used.",
        "models": results,
        "sklearn_version": sklearn.__version__,
        "warning": "Synthetic data; future-period ranking only; not calibrated or suitable for real decisions.",
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / "07_history_model_metrics.json"
    model_path = MODEL_DIR / "logistic_with_history.joblib"
    report_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    joblib.dump(fitted_models["with_prior_customer_history"], model_path)

    print(f"Train rows/fraud: {len(train):,}/{int(y_train.sum()):,}; test rows/fraud: {len(test):,}/{int(y_test.sum()):,}")
    print(f"Test fraud prevalence / no-skill AP reference: {y_test.mean():.4f}")
    for name, result in results.items():
        print(f"\n{name}: AP={result['average_precision']:.4f}, ROC-AUC={result['roc_auc']:.4f}")
        print("  Top 1% queue:", result["top_1_percent_review_queue"])
    print(f"Metrics: {report_path}")
    print(f"History model: {model_path}")


if __name__ == "__main__":
    main()
