# Deployment Plan

## Intended user

A fraud investigator reviewing a prioritized queue, not an automated system declining payments. The workflow should show transaction context, a ranking to help order review, and controls to record whether a case is fraud, legitimate, or needs more information.

## Prototype status

The former Streamlit screen has been replaced with a custom Flask application in `app/app.py`, using HTML, CSS, and JavaScript. It runs locally, offers a ranked queue and filters, shows transaction context, and stores analyst dispositions in a local SQLite database. It hides synthetic fraud labels and marks scores as experimental. Feature-level explanations and authentication are not implemented.

The 2023 queue is pre-scored to make the interface responsive. This is a workflow demonstration only: no payment rails, external services, or real customer data are connected.

## Vercel demo deployment

Published on 2026-12-12 at [https://fraud-investigation-dashboard-liard.vercel.app](https://fraud-investigation-dashboard-liard.vercel.app). The production deployment was verified as ready by Vercel, and the live dashboard opened in a browser. It loaded the 109,584-row 2023 synthetic queue. The sample checker was exercised with a sample UPI transaction and returned its payment type plus a relative synthetic ranking. The Vercel `/api/config` check returned HTTP 200.

The Vercel deployment uses the same synthetic data and experimental baseline. It is not connected to UPI or any payment provider. On Vercel, analyst statuses and notes are stored in each reviewer's browser, not in a shared database; they are not shared across devices. The deployment excludes the raw source CSV, training tables, reports, scripts, and local SQLite review database via `.vercelignore`. The GitHub repository is not connected to automatic deployment; updates are deployed manually from this project folder.

The production URL is a public educational demo, not a production fraud detector. Do not enter real customer information or use its rankings to make payment decisions.

## Later path to a real pilot

1. **Model readiness:** improve ranking, check performance across transaction types and time periods, select review thresholds with investigators, calibrate any probability display, and evaluate on a fresh later-period dataset.
2. **Product design:** add feature-level explanations, accessibility/usability feedback, and review workflows; keep analysts responsible for decisions.
3. **Application service:** if needed, expose an approved pipeline through an API and store case state in a managed database. Record model version, input snapshot, score, explanation, and human action in an audit trail.
4. **Operational controls:** add authentication, role-based access, encrypted storage and transport, retention rules, drift monitoring, model versioning, rollback, and an incident process.
5. **Real-data pilot:** use only representative transaction records the data owner has authorized and appropriately protected. Validate missed-fraud and false-positive burden with investigators before production integration.

## Current readiness

Not ready for operational fraud decisions. The Kaggle dataset is synthetic, the baseline is weak, and the review queue is dominated by RTGS. The public Vercel app demonstrates the workflow only. The 2023 period has been used for development comparisons, so a new temporal test period is needed for a credible final assessment.
