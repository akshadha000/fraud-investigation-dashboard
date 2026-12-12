# 2023 Segment Diagnostics — Exploratory

Script: `scripts/evaluate_segments.py`
Model: Stage 6 transaction-only Logistic Regression
Period: 2023, already used as a development benchmark

## Findings

The global top 1% by model score contains 1,096 transactions. All 1,096 are RTGS, with 46 fraud-labeled cases (4.20% precision). UPI has 254 fraud-labeled cases in the full 2023 set, but none appear in this global top 1% queue. This means the ranking is dominated by RTGS and does not distribute review capacity across transaction types.

At the 0.50 threshold, the model flags all 6,495 RTGS transactions. Across all transaction types it produces tens of thousands of alerts. This threshold is not useful operationally.

The full per-type counts, average precision, ROC-AUC, top-queue allocation, and threshold alerts are in `08_2023_type_diagnostics.csv`.

## Implication

A single global score cutoff would create a heavily skewed queue. Before an analyst-facing scoring workflow, we need stronger modeling, capacity-aware evaluation, and a policy for comparing transactions across payment types. Per-type thresholds should not be introduced without validating their false-positive and missed-fraud costs.

This is diagnostic analysis on a previously reviewed period, not a fresh final test.
