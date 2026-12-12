"""Train leakage-conscious baselines and compare one documented synthetic rule."""
from math import ceil
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "processed" / "transactions_prepared.csv"
REPORT_DIR = ROOT / "reports"
MODEL_DIR = ROOT / "models"

BASE_NUMERIC = ["log_transaction_amount", "hour", "day_of_week", "month"]
RULE_FEATURE = "kaggle_described_night_high_amount"
CATEGORICAL = [
    "account_type",
    "transaction_type",
    "transaction_direction",
    "merchant_category",
    "state",
    "channel",
]
TARGET = "is_fraud"
TRAIN_END = pd.Timestamp("2023-01-01")
TEST_END = pd.Timestamp("2024-01-01")


def build_model(numeric_features: list[str]) -> Pipeline:
    preprocess = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), numeric_features),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        ]
    )
    return Pipeline(
        steps=[
            ("preprocess", preprocess),
            ("classifier", LogisticRegression(class_weight="balanced", max_iter=1000)),
        ]
    )


def score_model(name: str, model: Pipeline, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
    scores = model.predict_proba(X_test)[:, 1]
    predictions = (scores >= 0.5).astype(int)
    n_review = max(1, ceil(len(y_test) * 0.01))
    top_indices = np.argsort(scores)[-n_review:]
    top_fraud = int(y_test.iloc[top_indices].sum())
    return {
        "model": name,
        "average_precision": float(average_precision_score(y_test, scores)),
        "roc_auc": float(roc_auc_score(y_test, scores)),
        "threshold_0_5": {
            "precision": float(precision_score(y_test, predictions, zero_division=0)),
            "recall": float(recall_score(y_test, predictions, zero_division=0)),
            "f1": float(f1_score(y_test, predictions, zero_division=0)),
            "confusion_matrix_tn_fp_fn_tp": confusion_matrix(y_test, predictions, labels=[0, 1]).ravel().tolist(),
        },
        "top_1_percent_review_queue": {
            "transactions_reviewed": int(n_review),
            "fraud_cases_found": top_fraud,
            "precision": float(top_fraud / n_review),
            "recall": float(top_fraud / int(y_test.sum())),
        },
    }


def main() -> None:
    df = pd.read_csv(DATA_PATH, low_memory=False)
    df["transaction_timestamp"] = pd.to_datetime(df["transaction_timestamp"], errors="raise")
    amount = pd.to_numeric(df["transaction_amount"], errors="raise")
    if (amount <= 0).any():
        raise ValueError("transaction_amount must be positive before applying log1p.")

    df["log_transaction_amount"] = np.log1p(amount)
    df["hour"] = df["transaction_timestamp"].dt.hour
    df["day_of_week"] = df["transaction_timestamp"].dt.day_of_week
    df["month"] = df["transaction_timestamp"].dt.month
    is_late_night = (df["hour"] >= 22) | (df["hour"] < 6)
    df[RULE_FEATURE] = (is_late_night & amount.gt(500000)).astype(int)

    train_mask = df["transaction_timestamp"] < TRAIN_END
    test_mask = (df["transaction_timestamp"] >= TRAIN_END) & (df["transaction_timestamp"] < TEST_END)
    train, test = df.loc[train_mask], df.loc[test_mask]
    y_train, y_test = train[TARGET].astype(int), test[TARGET].astype(int)
    if train.empty or test.empty or y_train.nunique() < 2 or y_test.nunique() < 2:
        raise ValueError("Temporal train/test split must contain both target classes.")

    base_features = BASE_NUMERIC + CATEGORICAL
    rule_features = BASE_NUMERIC + [RULE_FEATURE] + CATEGORICAL
    if train[rule_features].isna().any().any() or test[rule_features].isna().any().any():
        raise ValueError("Selected model features contain missing values; inspect before training.")

    models = {
        "logistic_base": (build_model(BASE_NUMERIC), base_features),
        "logistic_with_kaggle_rule": (build_model(BASE_NUMERIC + [RULE_FEATURE]), rule_features),
    }
    results = []
    fitted = {}
    for name, (pipeline, features) in models.items():
        pipeline.fit(train[features], y_train)
        fitted[name] = (pipeline, features)
        results.append(score_model(name, pipeline, test[features], y_test))

    metrics = {
        "dataset": DATA_PATH.relative_to(ROOT).as_posix(),
        "train_period": "2019-01-01 through 2022-12-31",
        "test_period": "2023-01-01 through 2023-12-31",
        "excluded_period": "2024 (only 295 rows; too small for the main holdout)",
        "train_rows": int(len(train)),
        "train_fraud_cases": int(y_train.sum()),
        "test_rows": int(len(test)),
        "test_fraud_cases": int(y_test.sum()),
        "test_fraud_prevalence_no_skill_average_precision_reference": float(y_test.mean()),
        "split_interpretation": "Future-period evaluation; repeated customers can occur on both sides, IDs are not model features.",
        "excluded_from_all_models": [
            "transaction_id and customer_id (identifiers)",
            "account_balance (after transaction)",
            "transaction_status (final status)",
            "transaction_hour (duplicated by timestamp)",
            "credit_score, loan fields, kyc_status (snapshot timing not confirmed)",
            "is_fraud is the target, never a feature",
        ],
        "baseline_features": base_features,
        "rule_feature": {
            "name": RULE_FEATURE,
            "definition": "hour >= 22 or hour < 6, and transaction_amount > INR 500,000",
            "why_compared": "Published in the Kaggle data card as a synthetic risk pattern; included only as an explicit comparison.",
            "generalization_warning": "This feature may reproduce the dataset's label-generation rule and is not evidence of real-world fraud behavior.",
        },
        "models": results,
        "class_weight": "balanced",
        "random_oversampling_or_smote": False,
        "sklearn_version": sklearn.__version__,
        "note": "Synthetic-data baseline. Scores are for ranking only and are not calibrated real-world fraud probabilities.",
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / "06_baseline_metrics.json"
    base_path = MODEL_DIR / "logistic_baseline.joblib"
    rule_path = MODEL_DIR / "logistic_rule_comparison.joblib"
    report_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    for name, path in [("logistic_base", base_path), ("logistic_with_kaggle_rule", rule_path)]:
        pipeline, features = fitted[name]
        joblib.dump({"pipeline": pipeline, "features": features, "metrics": metrics}, path)

    print("Temporal baseline training complete")
    print(f"Train: {len(train):,} rows, {int(y_train.sum()):,} fraud labels (2019-2022)")
    print(f"Test:  {len(test):,} rows, {int(y_test.sum()):,} fraud labels (2023)")
    print(f"Test fraud prevalence / no-skill AP reference: {y_test.mean():.4f}")
    for result in results:
        print(f"\n{result['model']}")
        print(f"  Average precision: {result['average_precision']:.4f}")
        print(f"  ROC-AUC: {result['roc_auc']:.4f}")
        print(f"  At threshold 0.50: {result['threshold_0_5']}")
        print(f"  Top 1% review queue: {result['top_1_percent_review_queue']}")
    print(f"\nMetrics saved to: {report_path}")
    print(f"Models saved to: {MODEL_DIR}")
    print("Initial synthetic-data comparison only; not deployment-ready.")


if __name__ == "__main__":
    main()
