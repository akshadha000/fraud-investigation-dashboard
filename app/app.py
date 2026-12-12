"""Local Flask web app for a human-reviewed synthetic transaction queue."""
from functools import lru_cache
from pathlib import Path
import json
import os
import sqlite3
import numpy as np
import joblib

import pandas as pd
from flask import Flask, jsonify, render_template, request

ROOT = Path(__file__).resolve().parents[1]
QUEUE_PATH = ROOT / "data" / "processed" / "demo_queue_2023.csv"
DATABASE_PATH = ROOT / "data" / "analyst_reviews.sqlite"
MODEL_PATH = ROOT / "models" / "logistic_baseline.joblib"
IS_VERCEL = os.environ.get("VERCEL") == "1"
REVIEW_STATES = ["Needs review", "Investigating", "Fraud confirmed", "Legitimate", "Escalate"]
CAPACITIES = {1, 2, 5, 10, 25, 50, 100}
PAGE_LIMIT = 50

app = Flask(
    __name__,
    template_folder="templates",
    static_folder=str(ROOT / "public" / "static"),
    static_url_path="/static",
)


def connect_database():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """CREATE TABLE IF NOT EXISTS analyst_reviews (
            transaction_id TEXT PRIMARY KEY,
            review_status TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    connection.commit()
    return connection


@lru_cache(maxsize=1)
def load_demo_data() -> pd.DataFrame:
    if not QUEUE_PATH.exists():
        raise FileNotFoundError(
            "The demo queue is missing. Run `py scripts/build_demo_queue.py` from the project folder first."
        )
    frame = pd.read_csv(QUEUE_PATH, parse_dates=["transaction_timestamp"])
    if "is_fraud" in frame.columns:
        raise ValueError("Demo queue must not contain ground-truth fraud labels.")
    return frame.sort_values("experimental_score", ascending=False).reset_index(drop=True)


@lru_cache(maxsize=1)
def load_model_bundle() -> dict:
    if not MODEL_PATH.exists():
        raise FileNotFoundError("The demo model is missing. Run `py scripts/train_baseline.py` first.")
    return joblib.load(MODEL_PATH)


@lru_cache(maxsize=1)
def load_field_options() -> dict[str, list[str]]:
    bundle = load_model_bundle()
    columns = ["account_type", "transaction_type", "transaction_direction", "merchant_category", "state", "channel"]
    encoder = bundle["pipeline"].named_steps["preprocess"].named_transformers_["categorical"]
    return {column: [str(value) for value in categories] for column, categories in zip(columns, encoder.categories_)}


def load_review_map() -> dict[str, dict]:
    connection = connect_database()
    try:
        rows = connection.execute(
            "SELECT transaction_id, review_status, notes, updated_at FROM analyst_reviews"
        ).fetchall()
    finally:
        connection.close()
    return {row["transaction_id"]: dict(row) for row in rows}


def request_review_map() -> dict[str, dict]:
    if not IS_VERCEL:
        return load_review_map()
    raw = request.args.get("reviews", "{}")
    if len(raw) > 250_000:
        return {}
    try:
        submitted = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}
    if not isinstance(submitted, dict) or len(submitted) > 2000:
        return {}
    valid = {}
    for transaction_id, review in submitted.items():
        if not isinstance(transaction_id, str) or not isinstance(review, dict):
            continue
        status = review.get("review_status")
        if status not in REVIEW_STATES:
            continue
        valid[transaction_id] = {
            "review_status": status,
            "notes": str(review.get("notes", ""))[:2000],
            "updated_at": str(review.get("updated_at", ""))[:40],
        }
    return valid


def serialize_transaction(row: pd.Series, review: dict | None = None) -> dict:
    review = review or {}
    return {
        "transaction_id": str(row["transaction_id"]),
        "customer_id": str(row["customer_id"]),
        "transaction_timestamp": row["transaction_timestamp"].strftime("%d %b %Y, %H:%M"),
        "transaction_type": str(row["transaction_type"]),
        "transaction_amount": float(row["transaction_amount"]),
        "transaction_direction": str(row["transaction_direction"]),
        "merchant_category": str(row["merchant_category"]),
        "state": str(row["state"]),
        "channel": str(row["channel"]),
        "experimental_score": float(row["experimental_score"]),
        "review_status": review.get("review_status", "Needs review"),
        "notes": review.get("notes", ""),
        "updated_at": review.get("updated_at"),
    }


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/options")
def options():
    try:
        return jsonify(load_field_options())
    except (FileNotFoundError, ValueError) as error:
        return jsonify({"error": str(error)}), 503


@app.get("/api/config")
def public_config():
    return jsonify({"browser_reviews": IS_VERCEL})


@app.post("/api/score")
def score_transaction():
    payload = request.get_json(silent=True) or {}
    try:
        amount = float(payload.get("transaction_amount", ""))
        timestamp = pd.Timestamp(payload.get("transaction_timestamp", ""))
    except (TypeError, ValueError):
        return jsonify({"error": "Enter a valid amount and transaction date/time."}), 400
    if not np.isfinite(amount) or amount <= 0 or pd.isna(timestamp):
        return jsonify({"error": "Amount must be positive and date/time must be valid."}), 400
    try:
        allowed = load_field_options()
        row = {
            "transaction_amount": amount,
            "log_transaction_amount": float(np.log1p(amount)),
            "hour": int(timestamp.hour),
            "day_of_week": int(timestamp.day_of_week),
            "month": int(timestamp.month),
        }
        for column, values in allowed.items():
            value = str(payload.get(column, "")).strip()
            if value not in values:
                return jsonify({"error": f"Choose a valid {column.replace('_', ' ')}."}), 400
            row[column] = value
        bundle = load_model_bundle()
        raw_score = float(bundle["pipeline"].predict_proba(pd.DataFrame([row])[bundle["features"]])[0, 1])
        comparison_scores = load_demo_data()["experimental_score"].to_numpy()
        percentile = float((comparison_scores <= raw_score).mean() * 100)
        return jsonify({
            "transaction_type": row["transaction_type"],
            "queue_percentile": round(percentile, 1),
            "comparison": "Higher percentile means earlier review priority in the current queue.",
            "note": "Review-priority estimate only; it is not proof of fraud.",
        })
    except (FileNotFoundError, ValueError) as error:
        return jsonify({"error": str(error)}), 503


@app.get("/api/queue")
def queue():
    try:
        data = load_demo_data()
    except (FileNotFoundError, ValueError) as error:
        return jsonify({"error": str(error)}), 503

    reviews = request_review_map()
    transaction_type = request.args.get("type", "All types")
    status = request.args.get("status", "All statuses")
    query = request.args.get("q", "").strip().lower()
    try:
        capacity = int(request.args.get("capacity", "1"))
    except ValueError:
        capacity = 1
    if capacity not in CAPACITIES:
        capacity = 1

    scoped = data
    if transaction_type != "All types":
        scoped = scoped[scoped["transaction_type"].eq(transaction_type)]
    scope_count = len(scoped)

    # An explicit ID/customer search searches the full selected scope; otherwise
    # the capacity control chooses the highest-ranked share.
    if query:
        matched = scoped[
            scoped["transaction_id"].astype(str).str.lower().str.contains(query, regex=False)
            | scoped["customer_id"].astype(str).str.lower().str.contains(query, regex=False)
        ]
        ranked = matched
    else:
        ranked_count = max(1, int((scope_count * capacity + 99) // 100)) if scope_count else 0
        ranked = scoped.head(ranked_count)

    def get_status(transaction_id: str) -> str:
        return reviews.get(transaction_id, {}).get("review_status", "Needs review")

    if status != "All statuses":
        ranked = ranked[ranked["transaction_id"].astype(str).map(get_status).eq(status)]

    total_rows = len(ranked)
    try:
        offset = max(0, int(request.args.get("offset", "0")))
    except ValueError:
        offset = 0
    page = ranked.iloc[offset : offset + PAGE_LIMIT]
    results = [serialize_transaction(row, reviews.get(str(row["transaction_id"]))) for _, row in page.iterrows()]
    reviewed_count = sum(review.get("review_status") != "Needs review" for review in reviews.values())
    return jsonify({
        "rows": results,
        "total_rows": total_rows,
        "offset": offset,
        "limit": PAGE_LIMIT,
        "scope_count": scope_count,
        "reviewed_cases": reviewed_count,
        "demo_transactions": len(data),
        "type_options": ["All types"] + sorted(data["transaction_type"].dropna().unique().tolist()),
        "capacity": capacity,
        "search_active": bool(query),
    })


@app.get("/api/cases/<transaction_id>")
def case_detail(transaction_id: str):
    try:
        data = load_demo_data()
    except (FileNotFoundError, ValueError) as error:
        return jsonify({"error": str(error)}), 503
    match = data[data["transaction_id"].astype(str).eq(transaction_id)]
    if match.empty:
        return jsonify({"error": "Transaction not found in the synthetic demo slice."}), 404
    review = request_review_map().get(transaction_id) if IS_VERCEL else load_review_map().get(transaction_id)
    return jsonify(serialize_transaction(match.iloc[0], review))


@app.post("/api/reviews")
def save_review():
    if IS_VERCEL:
        return jsonify({"error": "Review notes are saved in this browser."}), 409
    payload = request.get_json(silent=True) or {}
    transaction_id = str(payload.get("transaction_id", "")).strip()
    review_status = str(payload.get("review_status", "")).strip()
    notes = str(payload.get("notes", ""))
    if not transaction_id or review_status not in REVIEW_STATES or len(notes) > 2000:
        return jsonify({"error": "Choose a valid case status and keep notes under 2,000 characters."}), 400
    try:
        data = load_demo_data()
    except (FileNotFoundError, ValueError) as error:
        return jsonify({"error": str(error)}), 503
    if not data["transaction_id"].astype(str).eq(transaction_id).any():
        return jsonify({"error": "Transaction not found in the synthetic demo slice."}), 404

    connection = connect_database()
    try:
        connection.execute(
            """INSERT INTO analyst_reviews (transaction_id, review_status, notes, updated_at)
               VALUES (?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(transaction_id) DO UPDATE SET
                 review_status=excluded.review_status,
                 notes=excluded.notes,
                 updated_at=CURRENT_TIMESTAMP""",
            (transaction_id, review_status, notes.strip()),
        )
        connection.commit()
    finally:
        connection.close()
    return jsonify({"saved": True, "review_status": review_status})


if __name__ == "__main__":
    print("Fraud Investigation Demo: http://127.0.0.1:5000")
    print("Local synthetic-data prototype only; not for live payment decisions.")
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
