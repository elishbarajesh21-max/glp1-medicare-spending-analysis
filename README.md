# GLP-1 Medicare Part D Spending Analysis

A data pipeline that pulls Medicare Part D drug spending data directly from the
[CMS public API](https://data.cms.gov), cleans it, and generates a chart-quality
analytics report on GLP-1 medications (Ozempic, Wegovy, Mounjaro, Zepbound, and others).

## Why this project

GLP-1 drugs are one of the most consequential stories in U.S. healthcare spending
right now — clinically significant for diabetes and obesity treatment, and
financially significant for payers like Medicare. This project pulls real,
authoritative CMS data (not a pre-cleaned textbook dataset) to analyze how fast
that spending is growing and which drugs/manufacturers are driving it.

## What it does

`pull_glp1_data.py`:

1. Paginates through the full CMS "Medicare Part D Spending by Drug" dataset via
   its REST API (the API doesn't support reliable server-side keyword filtering,
   so filtering happens client-side after pulling ~14,500 drug records per run).
2. Filters for 10 GLP-1 brand names across 5 drug classes (semaglutide,
   tirzepatide, dulaglutide, liraglutide, exenatide).
3. Cleans and type-converts the spending/claims/beneficiary columns.
4. **Detects the dataset's current year range dynamically** from the column
   names (e.g. `Tot_Spndng_2024`) instead of hardcoding years — CMS shifts this
   reporting window forward every year, so the script keeps working without
   edits as new data is published.
5. Generates a cleaned CSV, 5 charts, and a text summary report.

## Key findings (2020–2024)

- Medicare Part D spending on GLP-1 drugs grew from **$7.02B to $27.47B** — a
  **40.6% CAGR**.
- **Ozempic** alone accounted for **$12.97B** of 2024 spending — more than
  Mounjaro and Trulicity individually.
- **Novo Nordisk** ($15.44B) narrowly leads **Eli Lilly** ($11.79B) in total
  GLP-1 spending; AstraZeneca's exenatide products are a small remaining share.
- Semaglutide is the leading drug class ($15.16B), followed by tirzepatide
  ($6.34B) and dulaglutide ($5.45B).

See [`report/summary_report.txt`](report/summary_report.txt) for the full
numeric breakdown, or [`GLP-1_Medicare_Spending_Report.docx`](GLP-1_Medicare_Spending_Report.docx)
for the full written report.

## Charts

| | |
|---|---|
| ![Spending trends](report/spending_trends_by_class.png) | ![Top drugs](report/top_drugs_2024.png) |
| ![Cost efficiency](report/cost_efficiency_2024.png) | ![Drug class breakdown](report/breakdown_drug_class_2024.png) |

## Usage

```bash
pip install requests pandas matplotlib
python pull_glp1_data.py
```

Requires internet access to `data.cms.gov`. Output (CSV + charts + summary) is
written to a `Desktop/HC - project reports/Code` folder by default — see
`get_output_dir()` in the script to change that.

## Data source

[CMS Medicare Part D Spending by Drug](https://data.cms.gov/summary-statistics-on-use-and-payments/medicare-medicaid-spending-by-drug/medicare-part-d-spending-by-drug)
(dataset ID `7e0b4365-fd63-4a29-8f5e-e0ac9f66a81b`).

## Limitations

- Covers Medicare Part D only — excludes Medicaid, commercial insurance, and
  cash-pay spending.
- Newer drugs (e.g. Zepbound) show small figures reflecting partial-year
  launches, not low real-world demand.
- A natural extension is joining CMS's Medicaid Spending by Drug dataset to
  compare payer-level cost burden.
