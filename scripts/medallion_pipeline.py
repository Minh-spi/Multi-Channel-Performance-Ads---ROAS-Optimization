
"""
Medallion Pipeline & Bronze EDA for Multi-Channel Performance Ads Analytics
----------------------------------------------------------------------------
Usage:
    python medallion_pipeline.py --input data/raw/marketing_dataset.xlsx

Outputs:
    data/bronze/raw_marketing.csv
    reports/bronze_eda_report.md
    data/silver/marketing_cleaned.csv
    data/gold/fact_marketing_daily.csv
    data/gold/dim_date.csv
    data/gold/dim_campaign.csv
    data/gold/gold_campaign_kpi_summary.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd


BASE_METRIC_COLS = [
    "Impressions",
    "Clicks",
    "Spend_VND",
    "Leads",
    "QualifiedLeads",
    "Orders",
    "Revenue_VND",
]

DIMENSION_COLS = [
    "Date",
    "Channel",
    "Campaign",
    "FunnelStage",
    "CustomerType",
    "Region",
    "Device",
]


def run_bronze_and_eda(input_path: Path, bronze_dir: Path, report_dir: Path) -> pd.DataFrame:
    """Ingest raw Excel sheet to Bronze CSV and run Bronze-layer EDA & quality checks."""
    bronze_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    df_raw = pd.read_excel(input_path, sheet_name="Raw_Data")
    bronze_file = bronze_dir / "raw_marketing.csv"
    df_raw.to_csv(bronze_file, index=False, encoding="utf-8-sig")

    # 1. Structure & completeness checks
    n_rows, n_cols = df_raw.shape
    null_counts = df_raw.isnull().sum()
    total_nulls = int(null_counts.sum())
    exact_dups = int(df_raw.duplicated().sum())
    grain_cols = ["Date", "Campaign", "CustomerType", "Region", "Device"]
    grain_dups = int(df_raw.duplicated(subset=grain_cols).sum())

    # 2. Date & cardinality checks
    dates = pd.to_datetime(df_raw["Date"])
    date_min, date_max = dates.min().strftime("%Y-%m-%d"), dates.max().strftime("%Y-%m-%d")
    n_days = dates.dt.date.nunique()

    # 3. Business logic & funnel monotonicity checks
    neg_values = int((df_raw[BASE_METRIC_COLS] < 0).sum().sum())
    funnel_violations = {
        "Clicks > Impressions": int((df_raw["Clicks"] > df_raw["Impressions"]).sum()),
        "Leads > Clicks": int((df_raw["Leads"] > df_raw["Clicks"]).sum()),
        "QualifiedLeads > Leads": int((df_raw["QualifiedLeads"] > df_raw["Leads"]).sum()),
        "Orders > QualifiedLeads": int((df_raw["Orders"] > df_raw["QualifiedLeads"]).sum()),
        "Spend == 0 & Revenue > 0": int(((df_raw["Spend_VND"] == 0) & (df_raw["Revenue_VND"] > 0)).sum()),
    }

    # 4. Descriptive summary by Channel & FunnelStage
    channel_eda = (
        df_raw.groupby("Channel", as_index=False)[["Spend_VND", "Revenue_VND", "Orders", "Leads"]]
        .sum()
        .assign(
            ROAS=lambda d: (d["Revenue_VND"] / d["Spend_VND"]).round(2),
            CPA_VND=lambda d: (d["Spend_VND"] / d["Orders"]).round(0).astype(int),
            Lead_to_Order_Pct=lambda d: ((d["Orders"] / d["Leads"]) * 100).round(2),
        )
        .sort_values("ROAS", ascending=False)
    )

    dim_summary = {
        col: sorted(df_raw[col].dropna().astype(str).unique().tolist())
        for col in ["Channel", "Campaign", "FunnelStage", "CustomerType", "Region", "Device"]
    }

    # Write Bronze EDA report
    report_lines = [
        "# Bronze Layer — Exploratory Data Analysis (EDA) Report",
        "",
        f"- **Source file:** `{input_path.name}` (sheet `Raw_Data`)",
        f"- **Shape:** `{n_rows}` rows × `{n_cols}` columns",
        f"- **Date range:** `{date_min}` to `{date_max}` (`{n_days}` unique days)",
        f"- **Missing values:** `{total_nulls}`",
        f"- **Exact duplicate rows:** `{exact_dups}`",
        f"- **Grain duplicates** (`Date, Campaign, CustomerType, Region, Device`): `{grain_dups}`",
        f"- **Negative metric values:** `{neg_values}`",
        "",
        "## Funnel & Business Logic Checks",
        "| Check | Violations |",
        "| --- | ---: |",
    ]
    for check_name, count in funnel_violations.items():
        report_lines.append(f"| {check_name} | {count} |")

    report_lines.extend(["", "## Dimension Cardinality"])
    for col, vals in dim_summary.items():
        report_lines.append(f"- **{col}** ({len(vals)}): {', '.join(vals)}")

    report_lines.extend([
        "",
        "## Channel Performance Snapshot (Bronze)",
        "| Channel | Spend (VND) | Revenue (VND) | Orders | ROAS | CPA (VND) | Lead-to-Order (%) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for _, r in channel_eda.iterrows():
        report_lines.append(
            f"| {r['Channel']} | {r['Spend_VND']:,.0f} | {r['Revenue_VND']:,.0f} | "
            f"{r['Orders']:,} | {r['ROAS']:.2f}x | {r['CPA_VND']:,} | {r['Lead_to_Order_Pct']:.2f}% |"
        )

    report_path = report_dir / "bronze_eda_report.md"
    report_path.write_text("\n".join(report_lines), encoding="utf-8")

    print(f"[Bronze] Saved {bronze_file} ({n_rows} rows)")
    print(f"[EDA] Saved {report_path}")
    return df_raw


def build_silver(df_raw: pd.DataFrame, silver_dir: Path) -> pd.DataFrame:
    """Clean types, standardize text, and keep only validated base records in Silver."""
    silver_dir.mkdir(parents=True, exist_ok=True)
    df = df_raw.copy()

    # Enforce strict data types
    df["Date"] = pd.to_datetime(df["Date"]).dt.normalize()
    for col in ["Channel", "Campaign", "FunnelStage", "CustomerType", "Region", "Device"]:
        df[col] = df[col].astype(str).str.strip()
    for col in BASE_METRIC_COLS:
        df[col] = pd.to_numeric(df[col], errors="raise").astype("int64")

    # Drop pre-calculated ratio columns so Power BI computes dynamic aggregations via DAX
    cols_to_keep = DIMENSION_COLS + BASE_METRIC_COLS
    df_silver = df[cols_to_keep].drop_duplicates().sort_values(["Date", "Channel", "Campaign"]).reset_index(drop=True)

    silver_file = silver_dir / "marketing_cleaned.csv"
    df_silver.to_csv(silver_file, index=False, encoding="utf-8-sig")
    print(f"[Silver] Saved {silver_file} ({len(df_silver)} rows, {len(df_silver.columns)} cols)")
    return df_silver


def build_gold(df_silver: pd.DataFrame, gold_dir: Path) -> None:
    """Build Star Schema tables (Fact + Dimensions + Campaign KPI Summary) for Power BI."""
    gold_dir.mkdir(parents=True, exist_ok=True)

   # 1. dim_date
    date_idx = pd.date_range(df_silver["Date"].min(), df_silver["Date"].max(), freq="D")
    dim_date = pd.DataFrame({
        "Date": date_idx.strftime("%Y-%m-%d"),
        "date_key": date_idx.strftime("%Y%m%d").astype(int).to_numpy(),
        "Year": date_idx.year,
        "Month": date_idx.month,
        "YearMonth": date_idx.strftime("%Y-%m"),
        "MonthName": date_idx.strftime("%b %Y"),
        "WeekOfYear": date_idx.isocalendar().week.to_numpy(dtype=int),
        "DayOfWeek": date_idx.strftime("%a"),
        "DayNumberOfWeek": date_idx.day_of_week + 1,
        "IsWeekend": date_idx.day_of_week >= 5,
    })
    dim_date.to_csv(gold_dir / "dim_date.csv", index=False, encoding="utf-8-sig")

    # 2. dim_campaign
    dim_campaign = (
        df_silver[["Campaign", "Channel", "FunnelStage"]]
        .drop_duplicates()
        .sort_values(["Channel", "Campaign"])
        .reset_index(drop=True)
    )
    dim_campaign.insert(0, "campaign_id", [f"CMP_{i+1:02d}" for i in range(len(dim_campaign))])
    dim_campaign.to_csv(gold_dir / "dim_campaign.csv", index=False, encoding="utf-8-sig")

    # 3. fact_marketing_daily
    fact = df_silver.merge(dim_campaign[["campaign_id", "Campaign"]], on="Campaign", how="left")
    fact["date_key"] = pd.DatetimeIndex(fact["Date"]).strftime("%Y%m%d").astype(int).to_numpy()
    fact_cols = ["date_key", "campaign_id", "CustomerType", "Region", "Device"] + BASE_METRIC_COLS
    fact[fact_cols].to_csv(gold_dir / "fact_marketing_daily.csv", index=False, encoding="utf-8-sig")

    # 4. gold_campaign_kpi_summary (for QA cross-check against Power BI DAX)
    summary = (
        df_silver.groupby(["Channel", "Campaign", "FunnelStage"], as_index=False)[BASE_METRIC_COLS]
        .sum()
        .assign(
            Profit_VND=lambda d: d["Revenue_VND"] - d["Spend_VND"],
            CTR=lambda d: (d["Clicks"] / d["Impressions"]).round(4),
            CPC_VND=lambda d: (d["Spend_VND"] / d["Clicks"]).round(0).astype(int),
            Lead_to_Order=lambda d: (d["Orders"] / d["Leads"]).round(4),
            CPA_VND=lambda d: (d["Spend_VND"] / d["Orders"]).round(0).astype(int),
            ROAS=lambda d: (d["Revenue_VND"] / d["Spend_VND"]).round(2),
            AOV_VND=lambda d: (d["Revenue_VND"] / d["Orders"]).round(0).astype(int),
        )
        .sort_values("ROAS", ascending=False)
    )
    summary["Decision"] = summary.apply(
        lambda r: "Scale" if (r["ROAS"] >= 3.5 and r["CPA_VND"] <= 180_000) else ("Optimize" if r["ROAS"] >= 2.5 else "Cut"),
        axis=1,
    )
    summary.to_csv(gold_dir / "gold_campaign_kpi_summary.csv", index=False, encoding="utf-8-sig")

    print(
        f"[Gold] Saved Star Schema in {gold_dir}: "
        f"fact_marketing_daily ({len(fact)} rows), dim_date ({len(dim_date)} rows), "
        f"dim_campaign ({len(dim_campaign)} rows), gold_campaign_kpi_summary ({len(summary)} rows)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Bronze-Silver-Gold Medallion pipeline & EDA.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/raw/marketing_dataset.xlsx"),
        help="Path to raw marketing_dataset.xlsx",
    )
    parser.add_argument("--out-dir", type=Path, default=Path("."), help="Project root directory")
    args = parser.parse_args()

    df_raw = run_bronze_and_eda(
        input_path=args.input,
        bronze_dir=args.out_dir / "data" / "bronze",
        report_dir=args.out_dir / "reports",
    )
    df_silver = build_silver(df_raw, silver_dir=args.out_dir / "data" / "silver")
    build_gold(df_silver, gold_dir=args.out_dir / "data" / "gold")


if __name__ == "__main__":
    main()