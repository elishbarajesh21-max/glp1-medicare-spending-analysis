"""
GLP-1 Medicare/Medicaid Spending Data Puller
==============================================
Pulls Part D and Medicaid drug spending data for GLP-1 drugs from the
official CMS data.cms.gov API and cleans it into an analysis-ready CSV.

Run this locally (Colab, Jupyter, VS Code) — requires internet access
to data.cms.gov, which may be blocked in some sandboxed environments.

Also generates a report (charts + text summary) into a "report" folder:
spending trends by drug class, top drugs by spending, cost per claim/
beneficiary, and manufacturer/drug-class breakdowns.

Usage:
    pip install requests pandas matplotlib
    python pull_glp1_data.py
"""

import os
import re
import requests
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import time

# ---------------------------------------------------------------------
# Dataset IDs (from data.cms.gov — verified working endpoints)
# ---------------------------------------------------------------------
PART_D_DATASET_ID = "7e0b4365-fd63-4a29-8f5e-e0ac9f66a81b"   # Medicare Part D Spending by Drug
# Medicaid Spending by Drug dataset — search data.cms.gov if this ID changes:
# https://data.cms.gov/summary-statistics-on-use-and-payments/medicare-medicaid-spending-by-drug/medicaid-spending-by-drug

BASE_URL = "https://data.cms.gov/data-api/v1/dataset/{dataset_id}/data"

# GLP-1 brand names to filter for (Part D dataset uses Brnd_Name column)
GLP1_BRANDS = [
    "Ozempic", "Wegovy", "Rybelsus",       # semaglutide (Novo Nordisk)
    "Mounjaro", "Zepbound",                 # tirzepatide (Eli Lilly)
    "Trulicity",                             # dulaglutide (Eli Lilly)
    "Victoza", "Saxenda",                   # liraglutide (Novo Nordisk)
    "Byetta", "Bydureon",                   # exenatide (AstraZeneca)
]

DRUG_CLASS_MAP = {
    "Ozempic": "Semaglutide", "Wegovy": "Semaglutide", "Rybelsus": "Semaglutide",
    "Mounjaro": "Tirzepatide", "Zepbound": "Tirzepatide",
    "Trulicity": "Dulaglutide",
    "Victoza": "Liraglutide", "Saxenda": "Liraglutide",
    "Byetta": "Exenatide", "Bydureon": "Exenatide",
}
MANUFACTURER_MAP = {
    "Ozempic": "Novo Nordisk", "Wegovy": "Novo Nordisk", "Rybelsus": "Novo Nordisk",
    "Victoza": "Novo Nordisk", "Saxenda": "Novo Nordisk",
    "Mounjaro": "Eli Lilly", "Zepbound": "Eli Lilly", "Trulicity": "Eli Lilly",
    "Byetta": "AstraZeneca", "Bydureon": "AstraZeneca",
}

# Fixed categorical hue order (never cycled/re-sorted) + one sequential hue
# for single-measure magnitude charts. Chart chrome matches a light surface.
CATEGORICAL = ["#2a78d6", "#1baf7a", "#eda100", "#008300",
               "#4a3aa7", "#e34948", "#e87ba4", "#eb6834"]
SEQUENTIAL_BLUE = "#2a78d6"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRIDLINE = "#e1e0d9"
SURFACE = "#fcfcfb"


def fetch_all_rows(dataset_id, page_size=2000, max_pages=50):
    """
    Paginate through the full dataset since CMS's API doesn't support
    reliable server-side keyword filtering — we pull in batches and
    filter client-side instead.
    """
    all_rows = []
    offset = 0
    for page in range(max_pages):
        url = f"{BASE_URL.format(dataset_id=dataset_id)}?size={page_size}&offset={offset}"
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        rows = resp.json()
        if not rows:
            break
        all_rows.extend(rows)
        print(f"  Pulled {len(rows)} rows (offset {offset}), total so far: {len(all_rows)}")
        offset += page_size
        time.sleep(0.5)  # be polite to the API
        if len(rows) < page_size:
            break  # last page
    return all_rows


def detect_years(columns):
    """CMS shifts this dataset's year range forward periodically, so read the
    years straight from the columns actually present (e.g. Tot_Spndng_2024)
    instead of assuming a fixed range."""
    years = sorted({m.group(1) for c in columns
                     for m in [re.fullmatch(r"Tot_Spndng_(\d{4})", c)] if m})
    return years


def _classify(brnd_name, mapping):
    for key, value in mapping.items():
        if key.lower() in brnd_name.lower():
            return value
    return "Other"


def add_derived_columns(df):
    """Tag each row with a drug class (e.g. Semaglutide) and manufacturer."""
    df = df.copy()
    df["Drug_Class"] = df["Brnd_Name"].apply(lambda n: _classify(n, DRUG_CLASS_MAP))
    df["Manufacturer"] = df["Brnd_Name"].apply(lambda n: _classify(n, MANUFACTURER_MAP))
    return df


def _style_axes(ax):
    ax.set_facecolor(SURFACE)
    ax.figure.set_facecolor(SURFACE)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRIDLINE)
    ax.spines["bottom"].set_color(INK_MUTED)
    ax.tick_params(colors=INK_SECONDARY, labelsize=9)
    ax.set_axisbelow(True)
    ax.title.set_color(INK_PRIMARY)


def plot_spending_trends_by_class(df, output_dir, years):
    """Line chart: total Part D spending per GLP-1 drug class, across all available years."""
    by_class = df.groupby("Drug_Class")[[f"Tot_Spndng_{y}" for y in years]].sum()
    fig, ax = plt.subplots(figsize=(9, 5.5))
    for i, (drug_class, row) in enumerate(by_class.iterrows()):
        ax.plot(years, row.values / 1e9, marker="o", markersize=5, linewidth=2,
                color=CATEGORICAL[i % len(CATEGORICAL)], label=drug_class)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.1f}B"))
    ax.yaxis.grid(True, color=GRIDLINE, linewidth=0.8)
    ax.set_title(f"Medicare Part D spending by GLP-1 drug class, {years[0]}-{years[-1]}",
                 fontsize=12, weight="bold")
    _style_axes(ax)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()
    path = os.path.join(output_dir, "spending_trends_by_class.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_top_drugs_latest_year(df, output_dir, year):
    """Bar chart: total spending per drug, ranked — a single measure, single hue."""
    latest = df.groupby("Brnd_Name")[f"Tot_Spndng_{year}"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.barh(latest.index[::-1], latest.values[::-1] / 1e9, color=SEQUENTIAL_BLUE)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.1f}B"))
    ax.xaxis.grid(True, color=GRIDLINE, linewidth=0.8)
    ax.set_title(f"Total Medicare Part D spending by GLP-1 drug, {year}",
                 fontsize=12, weight="bold")
    _style_axes(ax)
    fig.tight_layout()
    path = os.path.join(output_dir, f"top_drugs_{year}.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_cost_efficiency(df, output_dir, year):
    """Avg spend per claim and per beneficiary as two small multiples
    (kept on separate axes rather than one dual-axis chart, since the
    two measures are on different scales)."""
    per_clm = df.groupby("Brnd_Name")[f"Avg_Spnd_Per_Clm_{year}"].mean().sort_values(ascending=False)
    per_bene = df.groupby("Brnd_Name")[f"Avg_Spnd_Per_Bene_{year}"].mean().sort_values(ascending=False)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))
    axes[0].barh(per_clm.index[::-1], per_clm.values[::-1], color=SEQUENTIAL_BLUE)
    axes[0].set_title(f"Avg spending per claim, {year}", fontsize=11, weight="bold")
    axes[1].barh(per_bene.index[::-1], per_bene.values[::-1], color=CATEGORICAL[1])
    axes[1].set_title(f"Avg spending per beneficiary, {year}", fontsize=11, weight="bold")

    for ax in axes:
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
        ax.xaxis.grid(True, color=GRIDLINE, linewidth=0.8)
        _style_axes(ax)
    fig.tight_layout()
    path = os.path.join(output_dir, f"cost_efficiency_{year}.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_breakdown(df, output_dir, group_col, year):
    """Bar chart: total spending grouped by manufacturer or drug class."""
    grouped = df.groupby(group_col)[f"Tot_Spndng_{year}"].sum().sort_values(ascending=False)
    colors = [CATEGORICAL[i % len(CATEGORICAL)] for i in range(len(grouped))]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.bar(grouped.index, grouped.values / 1e9, color=colors)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.1f}B"))
    ax.yaxis.grid(True, color=GRIDLINE, linewidth=0.8)
    ax.set_title(f"Total spending by {group_col.replace('_', ' ').lower()}, {year}",
                 fontsize=12, weight="bold")
    _style_axes(ax)
    fig.tight_layout()
    path = os.path.join(output_dir, f"breakdown_{group_col.lower()}_{year}.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def write_summary_report(df, output_dir, years, year):
    """Plain-text summary: market trend, top drugs, class/manufacturer split."""
    lines = ["GLP-1 Medicare Part D Spending — Summary Report", "=" * 50, ""]

    total_by_year = {y: df[f"Tot_Spndng_{y}"].sum() for y in years}
    lines.append("Total market spending by year:")
    for y in years:
        lines.append(f"  {y}: ${total_by_year[y] / 1e9:,.2f}B")
    if total_by_year[years[0]]:
        n_periods = len(years) - 1
        cagr = ((total_by_year[years[-1]] / total_by_year[years[0]]) ** (1 / n_periods) - 1) * 100
        lines.append(f"\n{years[0]}-{years[-1]} CAGR: {cagr:,.1f}%")

    latest = df.groupby("Brnd_Name")[f"Tot_Spndng_{year}"].sum().sort_values(ascending=False)
    lines.append(f"\nTop drugs by {year} spending:")
    for name, val in latest.head(5).items():
        lines.append(f"  {name}: ${val / 1e9:,.2f}B")

    by_class = df.groupby("Drug_Class")[f"Tot_Spndng_{year}"].sum().sort_values(ascending=False)
    lines.append(f"\nSpending by drug class ({year}):")
    for name, val in by_class.items():
        lines.append(f"  {name}: ${val / 1e9:,.2f}B")

    by_mftr = df.groupby("Manufacturer")[f"Tot_Spndng_{year}"].sum().sort_values(ascending=False)
    lines.append(f"\nSpending by manufacturer ({year}):")
    for name, val in by_mftr.items():
        lines.append(f"  {name}: ${val / 1e9:,.2f}B")

    text = "\n".join(lines)
    print("\n" + text)
    path = os.path.join(output_dir, "summary_report.txt")
    with open(path, "w") as f:
        f.write(text)
    return path


def get_output_dir():
    """Desktop/HC - project reports/Code — where the CSV and report/ folder are saved.
    Falls back to the plain Desktop path if OneDrive isn't redirecting it."""
    home = os.path.expanduser("~")
    onedrive_desktop = os.path.join(home, "OneDrive", "Desktop")
    desktop = onedrive_desktop if os.path.isdir(onedrive_desktop) else os.path.join(home, "Desktop")
    output_dir = os.path.join(desktop, "HC - project reports", "Code")
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def generate_report(df, output_dir="report"):
    """Build charts + a text summary from the cleaned GLP-1 dataset."""
    os.makedirs(output_dir, exist_ok=True)
    df = add_derived_columns(df)
    years = detect_years(df.columns)
    latest = years[-1]

    chart_fns = [
        lambda d, o: plot_spending_trends_by_class(d, o, years),
        lambda d, o: plot_top_drugs_latest_year(d, o, latest),
        lambda d, o: plot_cost_efficiency(d, o, latest),
        lambda d, o: plot_breakdown(d, o, "Drug_Class", latest),
        lambda d, o: plot_breakdown(d, o, "Manufacturer", latest),
        lambda d, o: write_summary_report(d, o, years, latest),
    ]
    paths = []
    for fn in chart_fns:
        try:
            paths.append(fn(df, output_dir))
        except KeyError as e:
            print(f"  Skipped a report section — missing column {e}.")

    print(f"\nReport saved to: {os.path.abspath(output_dir)}")
    for p in paths:
        print(f"  - {p}")


def main():
    print("Fetching Medicare Part D Spending by Drug dataset...")
    print("(This pulls the full dataset in pages, then filters for GLP-1 drugs — may take a few minutes)")
    all_rows = fetch_all_rows(PART_D_DATASET_ID)

    df = pd.DataFrame(all_rows)
    print(f"\nTotal rows pulled: {len(df)}")

    # Filter for GLP-1 brand names (case-insensitive partial match)
    pattern = "|".join(GLP1_BRANDS)
    glp1_df = df[df["Brnd_Name"].str.contains(pattern, case=False, na=False)]
    print(f"GLP-1 rows found: {len(glp1_df)}")

    # Keep only "Overall" manufacturer rows to avoid double-counting
    glp1_overall = glp1_df[glp1_df["Mftr_Name"] == "Overall"].copy()

    # Convert spending/claims columns to numeric (years detected from the columns
    # actually present, since CMS shifts this dataset's year range forward over time)
    years = detect_years(glp1_overall.columns)
    year_cols = [c for c in glp1_overall.columns if any(y in c for y in years)]
    for col in year_cols:
        glp1_overall[col] = pd.to_numeric(glp1_overall[col], errors="coerce")

    output_dir = get_output_dir()
    output_path = os.path.join(output_dir, f"glp1_part_d_spending_{years[0]}_{years[-1]}.csv")
    glp1_overall.to_csv(output_path, index=False)
    print(f"\nSaved cleaned dataset to: {output_path}")
    print("\nColumns available:", list(glp1_overall.columns))
    latest = years[-1]
    print(f"\nQuick summary — total {latest} spending by drug:")
    print(glp1_overall[["Brnd_Name", f"Tot_Spndng_{latest}", f"Tot_Clms_{latest}", f"Tot_Benes_{latest}"]]
          .sort_values(f"Tot_Spndng_{latest}", ascending=False)
          .to_string(index=False))

    generate_report(glp1_overall, output_dir=os.path.join(output_dir, "report"))


if __name__ == "__main__":
    main()