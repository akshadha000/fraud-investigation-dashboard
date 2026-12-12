# Analyst Interface Refresh

The Streamlit screen was replaced with a small Flask app and custom HTML, CSS, and JavaScript so the interface can be laid out and updated more directly. It runs locally and has no external front-end dependency.

## What changed

- Compact, responsive review queue with payment type, review status, capacity, and ID/customer search.
- Paged results with a separate transaction-detail panel.
- Clear display of the score as an experimental relative ranking, not a fraud probability.
- Manual dispositions and notes are saved to the existing local SQLite review database.
- Fraud labels are not loaded into or returned by the demo queue.
- A pre-scoring script writes `data/processed/demo_queue_2023.csv`, so the web app does not score the full data every time a page opens.

## Run

```powershell
python scripts/build_demo_queue.py
python app/app.py
```

Then open `http://127.0.0.1:5000`.

This is a local synthetic-data prototype. It does not provide feature-level explanations, user authentication, or production security controls.
