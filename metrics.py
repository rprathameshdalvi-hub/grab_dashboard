"""Aggregations that mirror the 12 pivot blocks in the source Excel workbook's
Pivot_Data sheet, recomputed live from Master_Data instead of relying on the
(sometimes stale/broken) cached pivot formulas."""
from __future__ import annotations

import pandas as pd

from data_loader import EMPLOYMENT_TYPE_ORDER, TENURE_BUCKET_ORDER, ZONE_ORDER, hr_month, tenure_bucket_from_months

STATUS_COL = "Final Active/Inactive Status_HRBP"
EMP_TYPE_COL = "Employment Type (Freelancer/on roll)"
ROLE_COL = "Final Role on Ground"


def kpi_summary(df: pd.DataFrame) -> dict:
    """Status headcount breakdown. Attrition%/YTD/hr-month figures used to live here
    too (via an internal `monthly_trend` call), but nothing in the app read them —
    app.py's own `trend` + `selected_*` context values already cover that ground,
    and computing `monthly_trend` a second time here just doubled the cost of every
    rerun for no consumer."""
    return {
        "total_headcount": len(df),
        "active": int((df[STATUS_COL] == "Active").sum()),
        "on_notice": int((df[STATUS_COL] == "On Notice").sum()),
        "inactive": int((df[STATUS_COL] == "Inactive").sum()),
    }


def infant_attrition_summary(df: pd.DataFrame) -> dict:
    exited = df[df["LWD"].notna()]
    return {
        "tier1_7d": int(exited["Infant_Tier1_7d"].sum()),
        "tier2_15d": int(exited["Infant_Tier2_15d"].sum()),
        "tier3_30d": int(exited["Infant_Tier3_30d"].sum()),
        "tier4_gt30d": int(exited["Infant_Tier4_gt30d"].sum()),
        "total_exits": int(len(exited)),
    }


def on_notice_summary(df: pd.DataFrame, as_of: pd.Timestamp) -> dict:
    """Snapshot of who's currently serving a notice period — still actively working,
    with a scheduled-but-not-yet-happened last working day (see data_loader.clean(),
    which keeps `Exit_HR_Month` blank for exactly these rows so they never get
    double-counted as an already-completed exit elsewhere in the app)."""
    on_notice = df[df[STATUS_COL] == "On Notice"]
    active = int((df[STATUS_COL] == "Active").sum())
    total = len(on_notice)
    upcoming = on_notice["LWD"].dropna()
    next_departure_days = int((upcoming.min() - as_of).days) if not upcoming.empty else None
    return {
        "total_on_notice": total,
        "share_of_active_pct": (total / (active + total) * 100) if (active + total) else float("nan"),
        "next_departure_days": next_departure_days,
    }


def on_notice_by_dimension(df: pd.DataFrame, dimension: str, top_n: int | None = None) -> pd.DataFrame:
    """Currently-On-Notice headcount split by any single categorical column."""
    on_notice = df[df[STATUS_COL] == "On Notice"]
    out = on_notice.groupby(dimension, observed=True, dropna=False).size().reset_index(name="Count")
    out = out.sort_values("Count", ascending=False)
    return out.head(top_n) if top_n else out


def on_notice_detail(df: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Drill-down list of who's on notice and when they leave — the actionable
    handover/backfill-planning list, soonest departure first."""
    on_notice = df[df[STATUS_COL] == "On Notice"].copy()
    on_notice["Days to LWD"] = (on_notice["LWD"] - as_of).dt.days
    cols = ["Name", "Zone", "Department", EMP_TYPE_COL, "Reporting Manager Name", "LWD", "Days to LWD"]
    cols = [c for c in cols if c in on_notice.columns]
    return on_notice[cols].sort_values("Days to LWD").reset_index(drop=True)


def role_counts_by_category(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """Top-N roles (Final Role on Ground) by headcount, ranked separately within
    each Employment Type — roles aren't comparable across categories (a Freelancer's
    role vocabulary is a different list from On Roll's or Consultant's), so each
    category gets its own top N rather than one shared ranking."""
    frames = []
    for cat in EMPLOYMENT_TYPE_ORDER:
        counts = df.loc[df[EMP_TYPE_COL] == cat, ROLE_COL].dropna().value_counts().head(top_n)
        if counts.empty:
            continue
        frames.append(pd.DataFrame({EMP_TYPE_COL: cat, "Role": counts.index, "Count": counts.to_numpy()}))
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=[EMP_TYPE_COL, "Role", "Count"]
    )
    out[EMP_TYPE_COL] = pd.Categorical(out[EMP_TYPE_COL], categories=EMPLOYMENT_TYPE_ORDER, ordered=True)
    return out


def headcount_by_state_city(df: pd.DataFrame, top_n: int = 25) -> pd.DataFrame:
    # pivot_table drops any row whose index key is NaN regardless of the outer
    # groupby's dropna=False (its own internal grouping always excludes NaN keys) —
    # City is blank for 100% of On Roll rows, which otherwise silently empties this
    # table out entirely whenever Category = On Roll. Filling first keeps those rows.
    sub = df.copy()
    sub["State"] = sub["State"].fillna("Unknown")
    sub["City"] = sub["City"].fillna("Unknown")
    out = (
        sub.groupby(["State", "City", STATUS_COL], observed=True, dropna=False)
        .size()
        .reset_index(name="Count")
    )
    pivoted = out.pivot_table(
        index=["State", "City"], columns=STATUS_COL, values="Count", fill_value=0, observed=True
    )
    pivoted["Total"] = pivoted.sum(axis=1)
    pivoted = pivoted.sort_values("Total", ascending=False).head(top_n)
    return pivoted.reset_index().astype({c: int for c in pivoted.columns})


def headcount_by_department_zone(df: pd.DataFrame) -> pd.DataFrame:
    """Department × Zone, grouped by Department (largest first) with the
    Department label blanked after its first row so it reads like a merged cell
    instead of repeating once per Zone."""
    out = (
        df.groupby(["Department", "Zone", STATUS_COL], observed=True, dropna=False)
        .size()
        .reset_index(name="Count")
    )
    pivoted = out.pivot_table(
        index=["Department", "Zone"], columns=STATUS_COL, values="Count", fill_value=0, observed=True
    )
    pivoted["Total"] = pivoted.sum(axis=1)
    pivoted = pivoted[pivoted["Total"] > 0].astype({c: int for c in pivoted.columns})
    result = pivoted.reset_index()

    dept_order = result.groupby("Department")["Total"].sum().sort_values(ascending=False).index.tolist()
    zone_order = [z for z in ZONE_ORDER if z in result["Zone"].unique()] + [
        z for z in result["Zone"].unique() if z not in ZONE_ORDER
    ]
    result["Department"] = pd.Categorical(result["Department"], categories=dept_order, ordered=True)
    result["Zone"] = pd.Categorical(result["Zone"], categories=zone_order, ordered=True)
    result = result.sort_values(["Department", "Zone"]).reset_index(drop=True)

    result["Department"] = result["Department"].astype(str).where(
        result["Department"].ne(result["Department"].shift()), ""
    )
    return result


def department_zone_status_asof(df: pd.DataFrame, asof: pd.Timestamp, status: str) -> pd.DataFrame:
    """Headcount by Department x Zone for a single status (one count per cell, like
    the workbook's Vertical x Zone pivot), with a Grand Total column. Rows sorted by
    Grand Total descending.

    Status is *reconstructed as of `asof`* (joined by then, and — for Inactive —
    already exited by then) rather than read off the current-status column, the same
    way zone_status_trend/department_status_trend do it. That's what makes this
    respond to the selected period instead of always showing today's overall
    Active/Inactive split regardless of which month is picked."""
    pool = _roster_asof(df, asof)
    is_inactive = pool["LWD"].notna() & (pool["LWD"] <= asof)
    sub = pool[is_inactive] if status == "Inactive" else pool[~is_inactive]
    pivot = (
        sub.groupby(["Department", "Zone"], observed=True)
        .size()
        .unstack("Zone", fill_value=0)
    )
    zone_cols = [z for z in ZONE_ORDER if z in pivot.columns] + [
        z for z in pivot.columns if z not in ZONE_ORDER
    ]
    pivot = pivot[zone_cols].astype(int)
    pivot["Grand Total"] = pivot.sum(axis=1)
    pivot = pivot.sort_values("Grand Total", ascending=False)
    return pivot.reset_index()


def department_zone_exits_in_period(df: pd.DataFrame, period_buckets: list[pd.Timestamp]) -> pd.DataFrame:
    """Exits (Department x Zone, one count per cell) whose Exit_HR_Month falls in
    `period_buckets` — i.e. people who actually left *during* the selected period,
    not a running total of everyone inactive by that date. Mirrors how
    attrition_reason_trend/hire_type_trend already scope exits to the selected
    period. Grand Total column, rows sorted by it descending."""
    sub = df[df["Exit_HR_Month"].isin(period_buckets)]
    pivot = (
        sub.groupby(["Department", "Zone"], observed=True)
        .size()
        .unstack("Zone", fill_value=0)
    )
    zone_cols = [z for z in ZONE_ORDER if z in pivot.columns] + [
        z for z in pivot.columns if z not in ZONE_ORDER
    ]
    pivot = pivot[zone_cols].astype(int)
    pivot["Grand Total"] = pivot.sum(axis=1)
    pivot = pivot.sort_values("Grand Total", ascending=False)
    return pivot.reset_index()


def _department_zone_bucket_pivot(df: pd.DataFrame, bucket_col: str) -> pd.DataFrame:
    """Shared helper: Department x Zone rows (Department blanked after its first row
    so it reads like a merged cell, largest department first) x `bucket_col`
    (Tenure Bucket / Exit Tenure Bracket) columns, with a Grand Total column and a
    trailing Grand Total row summing every column."""
    out = (
        df.groupby(["Department", "Zone", bucket_col], observed=True, dropna=False)
        .size()
        .reset_index(name="Count")
    )
    pivoted = out.pivot_table(
        index=["Department", "Zone"], columns=bucket_col, values="Count", fill_value=0, observed=True
    )
    cols = [c for c in TENURE_BUCKET_ORDER if c in pivoted.columns] + [
        c for c in pivoted.columns if c not in TENURE_BUCKET_ORDER
    ]
    pivoted = pivoted[cols]
    pivoted["Grand Total"] = pivoted.sum(axis=1)
    pivoted = pivoted[pivoted["Grand Total"] > 0].astype(int)
    result = pivoted.reset_index()
    if result.empty:
        return result

    dept_order = result.groupby("Department")["Grand Total"].sum().sort_values(ascending=False).index.tolist()
    zone_order = [z for z in ZONE_ORDER if z in result["Zone"].unique()] + [
        z for z in result["Zone"].unique() if z not in ZONE_ORDER
    ]
    result["Department"] = pd.Categorical(result["Department"], categories=dept_order, ordered=True)
    result["Zone"] = pd.Categorical(result["Zone"], categories=zone_order, ordered=True)
    result = result.sort_values(["Department", "Zone"]).reset_index(drop=True)

    total_row = {"Department": "Grand Total", "Zone": ""}
    for c in cols + ["Grand Total"]:
        total_row[c] = int(result[c].sum())

    grand_total = total_row["Grand Total"]
    pct_row = {"Department": "% of Total", "Zone": ""}
    for c in cols + ["Grand Total"]:
        pct_row[c] = f"{total_row[c] / grand_total * 100:.1f}%" if grand_total else "0.0%"

    result["Department"] = result["Department"].astype(str).where(
        result["Department"].ne(result["Department"].shift()), ""
    )
    # The % row mixes strings into otherwise-numeric columns — stringify the counts
    # too so every column ends up a single consistent dtype. Mixed int/str columns
    # break PyArrow serialization, which st.dataframe relies on (same reason
    # data_loader.clean() stringifies mixed-type source columns).
    for c in cols + ["Grand Total"]:
        result[c] = result[c].astype(str)
        total_row[c] = str(total_row[c])
    return pd.concat(
        [result, pd.DataFrame([total_row]), pd.DataFrame([pct_row])], ignore_index=True
    )


def department_zone_tenure_active(df: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    """Active-as-of-`asof` headcount by Department x Zone x current Tenure Bucket
    (recomputed relative to `asof`, not today), with a Grand Total column/row."""
    pool = df[active_mask_asof(df, asof)].copy()
    months_elapsed = (asof - pool["DOJ"]).dt.days / 30.44
    pool["Tenure Bucket"] = tenure_bucket_from_months(months_elapsed)
    return _department_zone_bucket_pivot(pool, "Tenure Bucket")


def department_zone_tenure_exits(df: pd.DataFrame, period_buckets: list[pd.Timestamp]) -> pd.DataFrame:
    """Exits during `period_buckets`, by Department x Zone x Exit Tenure Bracket
    (how long they'd been with the company when they left), with a Grand Total
    column/row."""
    sub = df[df["Exit_HR_Month"].isin(period_buckets)]
    return _department_zone_bucket_pivot(sub, "Exit Tenure Bracket")


def reporting_manager_active_vs_exits(
    df: pd.DataFrame, as_of: pd.Timestamp, trailing_buckets: list[pd.Timestamp], top_n: int | None = None
) -> pd.DataFrame:
    """Per Reporting Manager: current active headcount (point-in-time as of `as_of`,
    no time-window rule — Active just means active right now) alongside Inactive
    scoped to `trailing_buckets` (typically the last 12 HR months) — i.e. only people
    who left in that window, not an all-time ever-exited count. Two different
    populations combined into one row each, not a single status mask, since "how many
    left in the last year" and "how many are on the team today" are different
    questions with different denominators. Shared by both the HR and Operations
    dashboards (same Reporting Manager Name / Exit_HR_Month columns)."""
    active = df[active_mask_asof(df, as_of)]
    active_counts = active.groupby("Reporting Manager Name", observed=True, dropna=False).size()
    active_counts.name = "Active"

    exited = df[df["Exit_HR_Month"].isin(trailing_buckets)]
    exit_counts = exited.groupby("Reporting Manager Name", observed=True, dropna=False).size()
    exit_counts.name = "Inactive (Last 12 Months)"

    out = pd.concat([active_counts, exit_counts], axis=1).fillna(0).astype(int)
    out["Total"] = out["Active"] + out["Inactive (Last 12 Months)"]
    out = out.reset_index().sort_values("Total", ascending=False).reset_index(drop=True)
    return out.head(top_n) if top_n else out


def active_mask_asof(df: pd.DataFrame, asof: pd.Timestamp) -> pd.Series:
    """Who was on the books (joined, not yet exited) as of a given date."""
    return df["DOJ"].notna() & (df["DOJ"] <= asof) & (df["LWD"].isna() | (df["LWD"] > asof))


def _roster_asof(df: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    """Everyone who had joined by a given date, whether or not they'd already exited."""
    return df[df["DOJ"].notna() & (df["DOJ"] <= asof)]


def zone_status_trend(df: pd.DataFrame, periods: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Headcount by Zone, reconstructed Active/Inactive, as of each period's closing date."""
    frames = []
    for label, asof in periods:
        pool = _roster_asof(df, asof).copy()
        status = pool["LWD"].notna() & (pool["LWD"] <= asof)
        pool["_Status"] = status.map({True: "Inactive", False: "Active"})
        g = pool.groupby(["Zone", "_Status"], observed=True).size().reset_index(name="Count")
        g["Month"] = label
        frames.append(g)
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["Zone", "_Status", "Count", "Month"]
    )
    return out.rename(columns={"_Status": "Status"})


def department_status_trend(df: pd.DataFrame, periods: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Headcount by Department, reconstructed Active/Inactive, as of each period's closing date."""
    frames = []
    for label, asof in periods:
        pool = _roster_asof(df, asof).copy()
        status = pool["LWD"].notna() & (pool["LWD"] <= asof)
        pool["_Status"] = status.map({True: "Inactive", False: "Active"})
        g = pool.groupby(["Department", "_Status"], observed=True).size().reset_index(name="Count")
        g["Month"] = label
        frames.append(g)
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["Department", "_Status", "Count", "Month"]
    )
    return out.rename(columns={"_Status": "Status"})


def business_vertical_trend(
    df: pd.DataFrame, periods: list[tuple[str, pd.Timestamp]], top_n: int = 8
) -> pd.DataFrame:
    """Active headcount by Business Vertical as of each period's closing date."""
    frames = []
    for label, asof in periods:
        pool = df[active_mask_asof(df, asof)]
        g = pool.groupby("BusinessVertical", observed=True, dropna=False).size().reset_index(name="Count")
        g["Month"] = label
        frames.append(g)
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["BusinessVertical", "Count", "Month"]
    )
    top = out.groupby("BusinessVertical")["Count"].sum().sort_values(ascending=False).head(top_n).index
    return out[out["BusinessVertical"].isin(top)]


def metro_trend(df: pd.DataFrame, periods: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Active headcount by Metro/Non-Metro as of each period's closing date."""
    frames = []
    for label, asof in periods:
        pool = df[active_mask_asof(df, asof)]
        g = pool.groupby("Metro or Non-Metro", observed=True, dropna=False).size().reset_index(name="Count")
        g["Month"] = label
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["Metro or Non-Metro", "Count", "Month"]
    )


def employment_type_trend(df: pd.DataFrame, periods: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Active headcount by Employment Type as of each period's closing date."""
    frames = []
    for label, asof in periods:
        pool = df[active_mask_asof(df, asof)]
        g = pool.groupby(EMP_TYPE_COL, observed=True, dropna=False).size().reset_index(name="Count")
        g["Month"] = label
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=[EMP_TYPE_COL, "Count", "Month"]
    )


def tenure_bucket_trend(df: pd.DataFrame, periods: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Tenure-bucket distribution of everyone active as of each period's closing date."""
    frames = []
    for label, asof in periods:
        pool = df[active_mask_asof(df, asof)]
        months_elapsed = (asof - pool["DOJ"]).dt.days / 30.44
        bucket = tenure_bucket_from_months(months_elapsed)
        g = bucket.value_counts().reindex(TENURE_BUCKET_ORDER, fill_value=0).reset_index()
        g.columns = ["Tenure Bucket", "Count"]
        g["Month"] = label
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["Tenure Bucket", "Count", "Month"]
    )


def exit_tenure_bracket_trend(df: pd.DataFrame, month_buckets: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Exit-tenure-bracket distribution of exits that fell in each HR month."""
    frames = []
    for label, bucket in month_buckets:
        exited = df[df["Exit_HR_Month"] == bucket]
        g = exited.groupby("Exit Tenure Bracket", observed=True).size().reindex(TENURE_BUCKET_ORDER, fill_value=0)
        g = g.reset_index()
        g.columns = ["Exit Tenure Bracket", "Count"]
        g["Month"] = label
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["Exit Tenure Bracket", "Count", "Month"]
    )


def attrition_reason_trend(
    df: pd.DataFrame, month_buckets: list[tuple[str, pd.Timestamp]], top_n: int = 10
) -> pd.DataFrame:
    """Exit reasons for exits that fell in each HR month."""
    frames = []
    for label, bucket in month_buckets:
        exited = df[df["Exit_HR_Month"] == bucket]
        g = exited.groupby("Reason", observed=True, dropna=True).size().reset_index(name="Count")
        g["Month"] = label
        frames.append(g)
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["Reason", "Count", "Month"])
    top = out.groupby("Reason")["Count"].sum().sort_values(ascending=False).head(top_n).index
    return out[out["Reason"].isin(top)]


def hire_type_trend(df: pd.DataFrame, month_buckets: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """New/Replacement/Rejoining split for hires that fell in each HR month."""
    frames = []
    for label, bucket in month_buckets:
        hired = df[df["Hire_HR_Month"] == bucket]
        g = (
            hired.groupby("New / Replacement / Rejoining", observed=True, dropna=False)
            .size()
            .reset_index(name="Count")
        )
        g["Month"] = label
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["New / Replacement / Rejoining", "Count", "Month"]
    )


def hiring_mix_zone_trend(df: pd.DataFrame, month_buckets: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Hiring mix by Zone for hires that fell in each HR month."""
    frames = []
    for label, bucket in month_buckets:
        hired = df[df["Hire_HR_Month"] == bucket]
        g = (
            hired.groupby(["Zone", "New / Replacement / Rejoining"], observed=True, dropna=False)
            .size()
            .reset_index(name="Count")
        )
        g["Month"] = label
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["Zone", "New / Replacement / Rejoining", "Count", "Month"]
    )


def hiring_mix_department_trend(df: pd.DataFrame, month_buckets: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    """Hiring mix by Department for hires that fell in each HR month."""
    frames = []
    for label, bucket in month_buckets:
        hired = df[df["Hire_HR_Month"] == bucket]
        g = (
            hired.groupby(["Department", "New / Replacement / Rejoining"], observed=True, dropna=False)
            .size()
            .reset_index(name="Count")
        )
        g["Month"] = label
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["Department", "New / Replacement / Rejoining", "Count", "Month"]
    )


def monthly_trend(df: pd.DataFrame, as_of: pd.Timestamp, bucket_fn=hr_month) -> pd.DataFrame:
    """`bucket_fn` determines the *reporting horizon* cutoff (the last, in-progress
    bucket). Individual rows' Hire_HR_Month/Exit_HR_Month are already bucketed
    per-employment-type in data_loader.clean() (calendar month for On Roll, HR month
    for Freelancer/Consultant) — pass `calendar_month` here when `df` is On-Roll-only
    so the cutoff and per-row buckets agree."""
    min_month = df["Hire_HR_Month"].min()
    if pd.isna(min_month):
        # Empty (e.g. every Category deselected) — an untyped empty column defaults to
        # object dtype, which breaks any caller doing `.dt.strftime(...)` on HR_Month
        # even on zero rows, so it needs to be explicitly datetime64.
        out = pd.DataFrame(
            columns=["HR_Month", "Hires", "Exits", "Opening_HC", "Closing_HC", "Avg_Active_HC", "Attrition_%"]
        )
        out["HR_Month"] = pd.to_datetime(out["HR_Month"])
        return out
    as_of_month = bucket_fn(as_of)
    months = pd.date_range(min_month, as_of_month, freq="MS")

    rows = []
    for m in months:
        hires = int((df["Hire_HR_Month"] == m).sum())
        exits = int((df["Exit_HR_Month"] == m).sum())
        opening = int(
            ((df["Hire_HR_Month"] < m) & (df["Exit_HR_Month"].isna() | (df["Exit_HR_Month"] >= m))).sum()
        )
        closing = int(
            ((df["Hire_HR_Month"] <= m) & (df["Exit_HR_Month"].isna() | (df["Exit_HR_Month"] > m))).sum()
        )
        avg_active = (opening + closing) / 2
        attrition_pct = (exits / avg_active * 100) if avg_active else float("nan")
        rows.append(
            {
                "HR_Month": m,
                "Hires": hires,
                "Exits": exits,
                "Opening_HC": opening,
                "Closing_HC": closing,
                "Avg_Active_HC": avg_active,
                "Attrition_%": attrition_pct,
            }
        )
    return pd.DataFrame(rows)
