"""Aggregations for the Operations Workforce Intelligence dashboard — headcount
only (no attrition/cost/performance metrics; see ops_mapping.py for the category
classification rule this all builds on).

Every dimension matrix (department/zone/state/city/reporting manager) is built
the same way: a straight crosstab against Workforce Category with a Total column
that always equals the true row count for that dimension value (including any
Unmapped-role rows) — so "dimension totals sum to Total Active HC" holds by
construction rather than by adjustment. See category_summary()'s docstring for
the one place a genuine mismatch can surface (Unmapped roles)."""
from __future__ import annotations

import pandas as pd

import metrics as m
from data_loader import hr_month
from ops_mapping import CATEGORY_COL, UNMAPPED_LABEL, WORKFORCE_CATEGORY_ORDER

ID_COL = "ST ID"
NAME_COL = "Name"
DEPT_COL = "Department"
ZONE_COL = "Zone"
STATE_COL = "State"
CITY_COL = "City"
RM_COL = "Reporting Manager Name"
ROLE_COL = "Final Role on Ground"
DESIGNATION_COL = "Designation on System"
STATUS_COL = "Final Active/Inactive Status_HRBP"


def category_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Headcount + % of Total for exactly the 4 official categories, plus a TOTAL
    row. The TOTAL row sums only those 4 — if Unmapped-role records exist, this
    total will fall short of the full active population, which is the intended
    signal for the "Data Quality warning" (see reconciliation_summary below), not
    something to paper over here."""
    total = len(df)
    counts = df[CATEGORY_COL].value_counts()
    rows = []
    for cat in WORKFORCE_CATEGORY_ORDER:
        hc = int(counts.get(cat, 0))
        rows.append({"Category": cat, "Headcount": hc, "% of Total": (hc / total * 100) if total else 0.0})
    out = pd.DataFrame(rows)
    cat_total = int(out["Headcount"].sum())
    total_row = pd.DataFrame([{
        "Category": "TOTAL", "Headcount": cat_total,
        "% of Total": (cat_total / total * 100) if total else 0.0,
    }])
    return pd.concat([out, total_row], ignore_index=True)


def reconciliation_summary(df: pd.DataFrame) -> dict:
    """The core Validation 1 check from the brief: Supervisors + Telecaller + Area
    Manager + Backend == Total Active HC. Only fails when Unmapped-role records
    exist (blank Final Role on Ground) — never adjusted to force a match."""
    total_active = len(df)
    counts = df[CATEGORY_COL].value_counts()
    category_total = int(sum(int(counts.get(cat, 0)) for cat in WORKFORCE_CATEGORY_ORDER))
    unmapped = int(counts.get(UNMAPPED_LABEL, 0))
    return {
        "total_active_hc": total_active,
        "category_total": category_total,
        "unmapped": unmapped,
        "reconciles": category_total == total_active,
    }


def category_pivot(df: pd.DataFrame, dim_col: str, top_n: int | None = None) -> pd.DataFrame:
    """Dimension x Workforce Category matrix with a Total column, sorted by Total
    descending. Blank dimension values are filled to "Unknown" first — pandas
    pivots silently drop NaN-keyed rows otherwise, which would break the "totals
    reconcile to Total Active HC" guarantee for any dimension with blanks."""
    sub = df.copy()
    sub[dim_col] = sub[dim_col].fillna("Unknown")
    pivot = pd.crosstab(sub[dim_col], sub[CATEGORY_COL])
    for cat in WORKFORCE_CATEGORY_ORDER:
        if cat not in pivot.columns:
            pivot[cat] = 0
    pivot["Total"] = pivot.sum(axis=1)  # includes Unmapped if any, before we slice display columns
    pivot = pivot[WORKFORCE_CATEGORY_ORDER + ["Total"]]
    pivot = pivot.reset_index().rename(columns={dim_col: dim_col})
    pivot = pivot.sort_values("Total", ascending=False).reset_index(drop=True)
    return pivot.head(top_n) if top_n else pivot


def manager_summary(df: pd.DataFrame, manager_name: str) -> dict:
    sub = df[df[RM_COL] == manager_name]
    counts = sub[CATEGORY_COL].value_counts()
    out = {"manager": manager_name, "total": len(sub)}
    for cat in WORKFORCE_CATEGORY_ORDER:
        out[cat] = int(counts.get(cat, 0))
    return out


def data_quality_summary(df_raw: pd.DataFrame) -> dict:
    """Runs on the full raw population (every status), independent of any filter
    selection — a health check of the source data itself, not the filtered view."""
    total = len(df_raw)
    active = int(df_raw[STATUS_COL].isin(["Active", "On Notice"]).sum())
    inactive = int((df_raw[STATUS_COL] == "Inactive").sum())

    def _missing(col: str) -> int:
        return int(df_raw[col].isna().sum()) if col in df_raw.columns else 0

    unmapped_mask = df_raw[CATEGORY_COL] == UNMAPPED_LABEL
    return {
        "total_records": total,
        "active_records": active,
        "inactive_records": inactive,
        "missing_st_id": _missing(ID_COL),
        "missing_name": _missing(NAME_COL),
        "missing_department": _missing(DEPT_COL),
        "missing_zone": _missing(ZONE_COL),
        "missing_state": _missing(STATE_COL),
        "missing_reporting_manager": _missing(RM_COL),
        "unmapped_category": int(unmapped_mask.sum()),
        "unmapped_roles": sorted(df_raw.loc[unmapped_mask, ROLE_COL].dropna().unique().tolist()),
    }


def headcount_movement(df_all_statuses: pd.DataFrame, as_of: pd.Timestamp) -> dict | None:
    """Opening HC + Joiners - Exits = Closing HC for the latest complete month.
    Returns None when there isn't enough Hire_HR_Month history to compute it
    reliably (e.g. an empty filtered population) rather than fabricating zeros."""
    trend = m.monthly_trend(df_all_statuses, as_of, bucket_fn=hr_month)
    if trend.empty:
        return None
    complete = trend.iloc[:-1] if len(trend) > 1 else trend
    row = complete.iloc[-1]
    return {
        "month_label": row["HR_Month"].strftime("%b %Y"),
        "opening_hc": int(row["Opening_HC"]),
        "joiners": int(row["Hires"]),
        "exits": int(row["Exits"]),
        "closing_hc": int(row["Closing_HC"]),
    }


def category_trend_12mo(df_all_statuses: pd.DataFrame, as_of: pd.Timestamp, category: str | None) -> pd.DataFrame:
    """Closing-headcount trend, trailing 12 months. `category=None` (or "Total")
    uses the whole population; otherwise scoped to one Workforce Category."""
    sub = df_all_statuses if not category or category == "Total" else df_all_statuses[
        df_all_statuses[CATEGORY_COL] == category
    ]
    trend = m.monthly_trend(sub, as_of, bucket_fn=hr_month)
    return trend.tail(12).reset_index(drop=True)
