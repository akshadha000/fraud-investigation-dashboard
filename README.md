# Fraud Investigation & Risk Analytics Platform

An educational transaction review application built from Kaggle's [Indian Banking Transactions 2019–2024 dataset](https://www.kaggle.com/datasets/belbino/indian-banking-transactions-20192024). It includes multiple banking payment types, including UPI. The dataset is synthetic, so this project is a demonstration and is **not a real-world fraud detector**.

## What the application does

- Shows a queue of 2023 synthetic transactions, ordered by an experimental model score.
- Lets a reviewer filter by payment type, review status, and queue size, or search for a transaction/customer reference.
- Shows transaction details and saves review status and notes locally, or in the reviewer's browser when hosted on Vercel.
- Lets a user enter a sample transaction and compare its score with the synthetic queue. The result shows its payment type and relative rank. It is not a fraud probability or verdict.

The model results are weak and the score must not be used to approve, decline, block, or investigate real payments. The tool is not connected to a bank, UPI, or payment processor. Do not enter real customer information. Vercel browser reviews stay on that reviewer's browser and are not shared between users or devices.

## Run on Windows in VS Code

Open this project folder in VS Code, open **Terminal → New Terminal**, and run:

```powershell
py -m pip install -r requirements.txt
py scripts/prepare_data.py
py scripts/train_baseline.py
py scripts/build_demo_queue.py
py app/app.py
```

Keep the terminal open. Open `http://127.0.0.1:5000` in a browser on the same computer. Press `Ctrl+C` in the terminal to stop the app. The source CSV in `data/raw/` is never modified. Review notes are stored locally in `data/analyst_reviews.sqlite`.

If the prepared file and model already exist, only run `py scripts/build_demo_queue.py` and `py app/app.py`.

## Project workflow and results

The scripts in `scripts/` explore, validate, prepare, train, and compare models. The raw dataset has 550,000 rows, with fraud labels on about 0.89%. The baseline model's 2023 results were only modestly above the no-skill reference, and the highest-ranked 1% captured few fraud labels. A different model was also compared on 2022 data, but it was still weak. See `reports/` for the checks and measurements. The 2023 period was used during development, so it is not a fresh final evaluation set.

## Deploy to Vercel

Vercel auto-detects this Flask app. `.vercelignore` and `.python-version` keep the deployment focused on the runtime files and Python 3.12. The deployment excludes source and training data, reports, scripts, unrelated models, and the local review database. Only the baseline model and unlabeled demo queue are needed at runtime. CSS and JavaScript are served from `public/static/`.

To publish another version from this folder:

1. Install the Vercel CLI (`npm install --global vercel`) and sign in with `vercel login`.
2. From this project folder, run `vercel deploy --project fraud-investigation-dashboard --yes --prod --verify`.
3. For later preview builds, use `vercel deploy --project fraud-investigation-dashboard --environment preview --yes`.

Vercel requires the first deployment of a new project to go to production. This project is already deployed at [fraud-investigation-dashboard-liard.vercel.app](https://fraud-investigation-dashboard-liard.vercel.app). Deployments are manual from this folder; the GitHub repository is not connected to automatic deployment. Check the queue, sample checker, and browser-saved review flow after each update. Treat the URL as a public synthetic-data demo.

## What is required before a genuine fraud-detection service

The Vercel app is a shareable educational demo, not a production fraud detector. A genuine pilot needs authorized representative transaction data and a new untouched evaluation period, substantially better and independently reviewed model results, clear reasons for review, user accounts and permissions, secure shared storage and audit records, monitoring, backups, a support/incident plan, and approvals from the data owner and relevant security, privacy, and compliance teams. The integration owner must provide an approved data source and environment. Until those prerequisites exist, use synthetic data only.

See `reports/05_deployment_plan.md` for the staged deployment plan.
