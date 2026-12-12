"""Compare logistic regression and histogram boosting on a 2022 validation period."""
from math import ceil
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "processed" / "transactions_prepared.csv"
REPORT_DIR = ROOT / "reports"
MODEL_DIR = ROOT / "models"
TARGET = "is_fraud"
CAT = ["account_type", "transaction_type", "transaction_direction", "merchant_category", "state", "channel"]
NUM = ["log_transaction_amount", "hour", "day_of_week", "month"]
FEATURES = NUM + CAT
TRAIN_END = pd.Timestamp("2022-01-01")
VALIDATION_END = pd.Timestamp("2023-01-01")


def score(model, X, y):
    scores = model.predict_proba(X)[:, 1]
    n_review = max(1, ceil(len(y) * 0.01))
    top = np.argsort(scores)[-n_review:]
    found = int(y.iloc[top].sum())
    return {
        "average_precision": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "top_1_percent_queue": {
            "reviewed": int(n_review),
            "fraud_found": found,
            "precision": float(found / n_review),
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

    train = df[df["transaction_timestamp"] < TRAIN_END]
    validation = df[(df["transaction_timestamp"] >= TRAIN_END) & (df["transaction_timestamp"] < VALIDATION_END)]
    X_train, y_train = train[FEATURES].copy(), train[TARGET].astype(int)
    X_valid, y_valid = validation[FEATURES].copy(), validation[TARGET].astype(int)
    if y_train.nunique() != 2 or y_valid.nunique() != 2:
        raise ValueError("Training and validation periods must contain both classes.")
    if X_train.isna().any().any() or X_valid.isna().any().any():
        raise ValueError("Selected features contain missing values.")

    logistic_preprocessor = ColumnTransformer([
        ("numeric", StandardScaler(), NUM),
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CAT),
    ])
    logistic = Pipeline([
        ("preprocess", logistic_preprocessor),
        ("classifier", LogisticRegression(class_weight="balanced", max_iter=1000)),
    ])
    logistic.fit(X_train, y_train)

    # Native categorical splits allow the tree model to learn non-linear amount/time interactions.
    X_train_tree, X_valid_tree = X_train.copy(), X_valid.copy()
    for column in CAT:
        X_train_tree[column] = X_train_tree[column].astype("category")
        X_valid_tree[column] = X_valid_tree[column].astype("category")
    tree = HistGradientBoostingClassifier(
        categorical_features="from_dtype",
        class_weight="balanced",
        learning_rate=0.08,
        max_iter=120,
        max_leaf_nodes=15,
        min_samples_leaf=100,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=42,
    )
    tree.fit(X_train_tree, y_train)

    results = {
        "logistic_regression": score(logistic, X_valid, y_valid),
        "histogram_gradient_boosting": score(tree, X_valid_tree, y_valid),
    }
    metrics = {
        "train_period": "2019-01-01 through 2021-12-31",
        "validation_period": "2022-01-01 through 2022-12-31",
        "train_rows": int(len(train)),
        "train_fraud_cases": int(y_train.sum()),
        "validation_rows": int(len(validation)),
        "validation_fraud_cases": int(y_valid.sum()),
        "validation_fraud_prevalence_no_skill_average_precision_reference": float(y_valid.mean()),
        "features": FEATURES,
        "models": results,
        "selection_note": "2022 is a validation period, not an untouched final test; use only for model selection.",
        "sklearn_version": sklearn.__version__,
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / "09_2022_model_validation.json"
    model_path = MODEL_DIR / "hist_gradient_boosting_2022_candidate.joblib"
    report_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    joblib.dump({"pipeline": tree, "features": FEATURES, "categorical_features": CAT, "metrics": metrics}, model_path)

    print(f"Train rows/fraud: {len(train):,}/{int(y_train.sum()):,}; validation rows/fraud: {len(validation):,}/{int(y_valid.sum()):,}")
    print(f"Validation fraud prevalence / no-skill AP reference: {y_valid.mean():.4f}")
    for name, result in results.items():
        print(f"\n{name}: AP={result['average_precision']:.4f}, ROC-AUC={result['roc_auc']:.4f}")
        print("  Top 1% queue:", result["top_1_percent_queue"])
    print(f"\nMetrics: {report_path}")
    print(f"Tree candidate: {model_path}")


if __name__ == "__main__":
    main()
