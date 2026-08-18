"""Load and clean the Freelancer HRIS master data.

The source workbook lives on OneDrive and is frequently open in Excel, which
locks the file for direct reads. We always copy it to a temp file first and
read from the copy.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pandas as pd

DEFAULT_SOURCE_PATH = (
    r"C:\Users\PrathameshDalvi\OneDrive - GrabAGrub\Freelancer HRIS\Freelancer_HRIS.xlsx"
)
SHEET_NAME = "Master_Data"
CONSULTANTS_SHEET_NAME = "Consultants"

TENURE_BUCKET_ORDER = [
    "0–3 Months", "3–6 Months", "6–9 Months", "9–12 Months",
    "12–18 Months", "18–24 Months", "24–48 Months", "48–72 Months",
    "72–96 Months", "96–120 Months", "120+ Months",
]
TENURE_BUCKET_EDGES_MONTHS = [0, 3, 6, 9, 12, 18, 24, 48, 72, 96, 120, float("inf")]

ZONE_ORDER = ["West", "North", "South", "East", "Central"]
EMPLOYMENT_TYPE_ORDER = ["On Roll", "Freelancer", "Consultant"]
STATUS_ORDER = ["Active", "On Notice", "Inactive"]


def tenure_bucket_from_months(months_elapsed: pd.Series) -> pd.Series:
    return pd.cut(months_elapsed, bins=TENURE_BUCKET_EDGES_MONTHS, labels=TENURE_BUCKET_ORDER, right=False)


def read_workbook_copy(source_path: str) -> Path:
    """Copy the workbook to a temp file so a concurrent Excel lock can't block us."""
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"Source file not found: {src}")
    tmp_dir = Path(tempfile.gettempdir()) / "onedrive_dashboard_cache"
    tmp_dir.mkdir(exist_ok=True)
    dest = tmp_dir / src.name
    shutil.copy2(src, dest)
    return dest


def load_master_data(source_path: str = DEFAULT_SOURCE_PATH) -> pd.DataFrame:
    local_copy = read_workbook_copy(source_path)
    df = pd.read_excel(local_copy, sheet_name=SHEET_NAME, engine="openpyxl")
    df = _append_consultants_sheet(df, local_copy)
    return clean(df)


def _append_consultants_sheet(df: pd.DataFrame, workbook_path: Path) -> pd.DataFrame:
    """Fold the standalone Consultants roster sheet into Master_Data. Rows whose ST ID
    is already in Master_Data are skipped (Master_Data's richer row wins); the rest are
    appended and force-tagged Employment Type = Consultant, since that's the whole point
    of the sheet even where the source left that column blank/inconsistent.

    Rows with no ST ID can't be matched that way, so they're matched by normalized Name
    instead — otherwise a blank-ST-ID consultant already hand-entered into Master_Data
    gets appended a second time. Fully blank rows (no Name either) are dropped outright."""
    try:
        cons = pd.read_excel(workbook_path, sheet_name=CONSULTANTS_SHEET_NAME, engine="openpyxl")
    except ValueError:
        return df
    cons.columns = cons.columns.astype(str).str.strip()
    cons = cons[cons["Name"].notna()].copy()
    if cons.empty:
        return df

    existing_ids = set(df["ST ID"].dropna())
    existing_names = set(df["Name"].dropna().astype(str).str.strip().str.lower())
    cons_name_norm = cons["Name"].astype(str).str.strip().str.lower()
    has_id = cons["ST ID"].notna()
    is_new = (has_id & ~cons["ST ID"].isin(existing_ids)) | (~has_id & ~cons_name_norm.isin(existing_names))
    cons = cons[is_new].copy()
    if cons.empty:
        return df
    cons["Employment Type (Freelancer/on roll)"] = "Consultant"
    return pd.concat([df, cons], ignore_index=True)


def hr_month(dt: pd.Timestamp) -> pd.Timestamp:
    """Map a date to its HR-month bucket: 25th of prev month -> 24th of current month.
    Used for Freelancer/Consultant. On Roll uses `calendar_month` instead."""
    if pd.isna(dt):
        return pd.NaT
    base = pd.Timestamp(year=dt.year, month=dt.month, day=1)
    return base + pd.DateOffset(months=1) if dt.day >= 25 else base


def calendar_month(dt: pd.Timestamp) -> pd.Timestamp:
    """Map a date to its calendar-month bucket: 1st through the last day of that
    month. Used for On Roll, whose payroll cycle runs the plain calendar month
    rather than the Freelancer/Consultant 25th-to-24th HR-month convention."""
    if pd.isna(dt):
        return pd.NaT
    return pd.Timestamp(year=dt.year, month=dt.month, day=1)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = df.columns.astype(str).str.strip()

    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].apply(lambda v: v.strip() if isinstance(v, str) else v)
        df[col] = df[col].replace({"": None, "Not Found": None})
        # Excel columns sometimes mix numeric-looking IDs with text (e.g. "ST ID / EC"
        # has both int and str values) — mixed Python types in one column breaks
        # PyArrow serialization, which Streamlit's dataframe/CSV widgets rely on.
        non_null_types = df[col].dropna().map(type).unique()
        if len(non_null_types) > 1:
            df[col] = df[col].apply(lambda v: str(v) if pd.notna(v) else v)

    # On Roll/Consultant rows were bulk-pasted directly into Master_Data on top of
    # records that already existed there, producing exact-duplicate rows (same ST ID,
    # sometimes with a slightly different name spelling but identical DOJ/Zone). ST ID
    # is the unique person key elsewhere in this module, so any repeat under On
    # Roll/Consultant is a true duplicate, not a rehire — keep the first (original,
    # more complete) row and drop the later paste. Must run after the type-
    # normalization above: raw ST ID mixes int/str across rows, which would otherwise
    # hide duplicates from pandas' equality check. Freelancer rows are left untouched:
    # they can legitimately reuse an ST ID across separate rejoin stints.
    dup_mask = (
        df["ST ID"].notna()
        & df["Employment Type (Freelancer/on roll)"].isin(["On Roll", "Consultant"])
        & df.duplicated(subset=["ST ID"], keep="first")
    )
    df = df[~dup_mask].reset_index(drop=True)

    df["DOJ"] = pd.to_datetime(df.get("DOJ"), errors="coerce")
    df["LWD"] = pd.to_datetime(df.get("LWD"), errors="coerce")

    status_col = "Final Active/Inactive Status_HRBP"
    df[status_col] = df[status_col].fillna("Inactive")

    # "punjab" vs "Punjab" (and similar stray casing) would otherwise group as two
    # different states everywhere State is used — filters, tables, and the map.
    if "State" in df.columns:
        df["State"] = df["State"].apply(lambda v: v.title() if isinstance(v, str) else v)

    # Reporting Manager Name has both stray internal whitespace ("Ganesh  Iyer", two
    # spaces) and inconsistent casing ("Kapil Singh" / "kapil singh" / "KAPIL SINGH")
    # across rows for the same person — left as-is, the same manager splits into up to
    # 3 separate rows in every Reporting Manager table/chart. `" ".join(v.split())`
    # collapses any run of whitespace (not just leading/trailing) to a single space.
    if "Reporting Manager Name" in df.columns:
        df["Reporting Manager Name"] = df["Reporting Manager Name"].apply(
            lambda v: " ".join(v.split()).title() if isinstance(v, str) else v
        )

    df["Zone"] = df["Zone"].fillna("Unknown")
    df["Employment Type (Freelancer/on roll)"] = df[
        "Employment Type (Freelancer/on roll)"
    ].fillna("Unknown")
    df["Department"] = df["Department"].fillna("Unknown")

    df["Tenure Bucket"] = pd.Categorical(
        df["Tenure Bucket"], categories=TENURE_BUCKET_ORDER, ordered=True
    )
    if "Exit Tenure Bracket" in df.columns:
        df["Exit Tenure Bracket"] = pd.Categorical(
            df["Exit Tenure Bracket"], categories=TENURE_BUCKET_ORDER, ordered=True
        )

    # On Roll is bucketed by plain calendar month (1st-30th/31st); Freelancer and
    # Consultant keep the 25th-to-24th HR-month convention.
    is_on_roll = df["Employment Type (Freelancer/on roll)"] == "On Roll"
    df["Hire_HR_Month"] = df["DOJ"].apply(hr_month)
    df["Exit_HR_Month"] = df["LWD"].apply(hr_month)
    df.loc[is_on_roll, "Hire_HR_Month"] = df.loc[is_on_roll, "DOJ"].apply(calendar_month)
    df.loc[is_on_roll, "Exit_HR_Month"] = df.loc[is_on_roll, "LWD"].apply(calendar_month)

    # A person "On Notice" already has their LWD recorded — that's how the notice
    # period is tracked — but it's a scheduled *future* last working day, not one
    # that's happened yet. Every chart/KPI that treats Exit_HR_Month as "already
    # exited" (monthly_trend, attrition-by-reason, exit tables, the state map, ...)
    # would otherwise count someone still actively working as an exit the moment
    # their notice date lands in the current period. Un-bucket it until the date
    # actually passes; it'll get its real Exit_HR_Month back on that day's reload.
    _today = pd.Timestamp.today().normalize()
    not_yet_departed = df["LWD"].notna() & (df["LWD"] > _today)
    df.loc[not_yet_departed, "Exit_HR_Month"] = pd.NaT

    # Mutually exclusive exit-tenure bands (each exit falls in exactly one), so the
    # four tiers sum to total exits: 0-7d, 8-15d, 16-30d, >30d.
    df["Exit_Tenure_Days"] = (df["LWD"] - df["DOJ"]).dt.days

    # Backfill Tenure Bucket / Exit Tenure Bracket for rows the source left blank
    # (e.g. the Consultants sheet doesn't carry these Excel-computed columns at all).
    missing_tenure = df["Tenure Bucket"].isna() & df["DOJ"].notna()
    if missing_tenure.any():
        months_elapsed = (_today - df.loc[missing_tenure, "DOJ"]).dt.days / 30.44
        df.loc[missing_tenure, "Tenure Bucket"] = tenure_bucket_from_months(months_elapsed)

    if "Exit Tenure Bracket" in df.columns:
        missing_exit = df["Exit Tenure Bracket"].isna() & df["LWD"].notna() & df["DOJ"].notna()
        if missing_exit.any():
            exit_months = df.loc[missing_exit, "Exit_Tenure_Days"] / 30.44
            df.loc[missing_exit, "Exit Tenure Bracket"] = tenure_bucket_from_months(exit_months)

    df["Infant_Tier1_7d"] = df["Exit_Tenure_Days"] <= 7
    df["Infant_Tier2_15d"] = (df["Exit_Tenure_Days"] > 7) & (df["Exit_Tenure_Days"] <= 15)
    df["Infant_Tier3_30d"] = (df["Exit_Tenure_Days"] > 15) & (df["Exit_Tenure_Days"] <= 30)
    df["Infant_Tier4_gt30d"] = df["Exit_Tenure_Days"] > 30
    exited_mask = df["LWD"].notna() & ~not_yet_departed
    for col in ["Infant_Tier1_7d", "Infant_Tier2_15d", "Infant_Tier3_30d", "Infant_Tier4_gt30d"]:
        df[col] = df[col] & exited_mask

    return df


def snapshot_as_of(df: pd.DataFrame) -> pd.Timestamp:
    """Latest date actually covered by the data, capped at today."""
    today = pd.Timestamp.today().normalize()
    data_dates = [d for d in [df["DOJ"].max(), df["LWD"].max()] if pd.notna(d)]
    latest_in_data = max(data_dates) if data_dates else today
    return min(latest_in_data, today)
