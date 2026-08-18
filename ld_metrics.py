"""Aggregations for the Learning & Development (rider training) dataset."""
from __future__ import annotations

import pandas as pd

from ld_data_loader import TRAINING_STATUS_ORDER, ZONE_ORDER

STATUS_COL = "Training Staus"


def _ordered(values, order: list[str]) -> list[str]:
    return [v for v in order if v in values] + [v for v in values if v not in order]


def kpi_summary(df: pd.DataFrame) -> dict:
    total = len(df)
    completed = int((df[STATUS_COL] == "Completed").sum())
    not_started = total - completed
    completion_rate = (completed / total * 100) if total else float("nan")
    disabled = int((df["Training Functionality"] == "Disabled").sum())
    return {
        "total_riders": total,
        "completed": completed,
        "not_started": not_started,
        "completion_rate_pct": completion_rate,
        "disabled": disabled,
    }


def completion_by_dimension(df: pd.DataFrame, dimension: str, top_n: int | None = None) -> pd.DataFrame:
    """Training Staus split by any single categorical column (Zones/States/Vehicle
    Type/Rider Type/...). Rows sorted by total descending; capped to `top_n` groups
    by total riders if given."""
    out = (
        df.groupby([dimension, STATUS_COL], observed=True, dropna=False)
        .size()
        .reset_index(name="Count")
    )
    totals = out.groupby(dimension)["Count"].sum().sort_values(ascending=False)
    if top_n:
        totals = totals.head(top_n)
    out = out[out[dimension].isin(totals.index)]

    if dimension == "Zones":
        order = _ordered(totals.index.tolist(), ZONE_ORDER)
    else:
        order = totals.index.tolist()
    out[dimension] = pd.Categorical(out[dimension], categories=order, ordered=True)
    out[STATUS_COL] = pd.Categorical(out[STATUS_COL], categories=TRAINING_STATUS_ORDER, ordered=True)
    return out.sort_values([dimension, STATUS_COL])


def completion_rate_by_dimension(df: pd.DataFrame, dimension: str, min_group_size: int = 20) -> pd.DataFrame:
    """Completion rate per group for a dimension, sorted worst-first — the ranking
    used to call out hotspots. Groups smaller than `min_group_size` are dropped so a
    handful of riders don't produce a misleadingly extreme 0%/100% rate."""
    g = df.groupby(dimension, observed=True, dropna=False)[STATUS_COL]
    out = pd.DataFrame({"Total": g.size(), "Completed": g.apply(lambda s: (s == "Completed").sum())})
    out = out.reset_index()
    out = out[out["Total"] >= min_group_size]
    out["Completion_Rate_%"] = out["Completed"] / out["Total"] * 100
    return out.sort_values("Completion_Rate_%")


def completion_trend_by_onboard_month(df: pd.DataFrame, trailing_months: int = 12) -> pd.DataFrame:
    """Completion rate among riders onboarded in each month — a cohort view, not a
    point-in-time snapshot (a rider onboarded last month may still complete training
    after this data was pulled, so recent months will understate completion)."""
    pool = df[df["Onboard_Month"].notna()]
    g = (
        pool.groupby("Onboard_Month", observed=True)[STATUS_COL]
        .apply(lambda s: (s == "Completed").sum() / len(s) * 100)
        .reset_index(name="Completion_Rate_%")
    )
    g = g.sort_values("Onboard_Month").tail(trailing_months)
    g["Month"] = g["Onboard_Month"].dt.strftime("%b-%y")
    return g


def not_started_table(df: pd.DataFrame, top_n: int | None = None) -> pd.DataFrame:
    """Drill-down list of riders still pending training, most-recently-onboarded
    first — the actionable follow-up list for whoever chases completions. Returns
    everyone pending by default (`top_n=None`) so a CSV export isn't silently
    truncated; pass `top_n` to cap an on-screen preview instead."""
    cols = ["GrabID", "Rider_Name", "Training Program", "Zones", "States", "City Name",
            "Agency Name", "Vehicle Type", "Rider Type", "DOA"]
    cols = [c for c in cols if c in df.columns]
    pending = df[df[STATUS_COL] != "Completed"][cols].sort_values("DOA", ascending=False)
    if top_n:
        pending = pending.head(top_n)
    return pending.reset_index(drop=True)
