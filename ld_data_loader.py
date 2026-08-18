"""Load and clean the Learning & Development (rider training) workbook.

Separate workbook from Freelancer_HRIS.xlsx and a completely different schema
(riders, not the HR employee roster) — kept in its own loader/metrics module
rather than folded into data_loader.py/metrics.py so the two data domains don't
get tangled together.

The workbook has two training-program sheets that are structurally identical
(same columns) but currently hold the same data — "Risk Factor" is the one
that's populated for real; "Express Delivery" is wired up and ready for when
its own data lands, per the dashboard owner's plan.
"""
from __future__ import annotations

import re

import pandas as pd

from data_loader import read_workbook_copy

DEFAULT_LD_SOURCE_PATH = (
    r"C:\Users\PrathameshDalvi\OneDrive - GrabAGrub\Freelancer HRIS\Dashboard Master Sheet.xlsx"
)
PROGRAM_SHEETS = {
    "Risk Factor": "Risk Factor - Master Sheet",
    "Express Delivery": "Express Delivery-Master Sheet",
}
PROGRAM_OPTIONS = ["All"] + list(PROGRAM_SHEETS.keys())

ZONE_ORDER = ["West Zone", "North Zone", "South Zone", "East Zone", "Central Zone"]
TRAINING_STATUS_ORDER = ["Completed", "Not Started"]

_PLACEHOLDER_VALUES = {"": None, "\\N": None, "-": None, "Not Found": None}
_STATUS_PREFIX_RE = re.compile(r"^\d+\.\s*")


def load_training_data(source_path: str, program: str) -> pd.DataFrame:
    """`program` is "All" or a key of PROGRAM_SHEETS ("Risk Factor" / "Express Delivery").
    A rider assigned to more than one program is a separate training record per
    program (each program is its own curriculum/assignment) — so "All" concatenates
    rather than deduplicates by GrabID. Every row is tagged with its source program
    in a "Training Program" column, whichever mode is selected."""
    local_copy = read_workbook_copy(source_path)
    programs = list(PROGRAM_SHEETS.keys()) if program == "All" else [program]
    frames = []
    for prog_name in programs:
        d = pd.read_excel(local_copy, sheet_name=PROGRAM_SHEETS[prog_name], engine="openpyxl")
        d = clean(d)
        d["Training Program"] = prog_name
        frames.append(d)
    return pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = df.columns.astype(str).str.strip()
    df = df[df["GrabID"].notna()].reset_index(drop=True)

    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].apply(lambda v: v.strip() if isinstance(v, str) else v)
        df[col] = df[col].replace(_PLACEHOLDER_VALUES)

    # Source has both "Active" and "3.Active" for the same status — a stray numbered-
    # list artifact from whatever dropdown produced the sheet, not a real distinct value.
    df["Rider Status"] = df["Rider Status"].apply(
        lambda v: _STATUS_PREFIX_RE.sub("", v) if isinstance(v, str) else v
    )

    df["DOA"] = pd.to_datetime(df["DOA"], errors="coerce")
    df["Onboard_Month"] = df["DOA"].dt.to_period("M").dt.to_timestamp()

    df["Training Staus"] = df["Training Staus"].fillna("Not Started")
    df["Completion %"] = pd.to_numeric(df["Completion %"], errors="coerce").fillna(0)

    for col in ["Zone", "Zones"]:
        if col in df.columns:
            df[col] = df[col].fillna("Unknown")

    return df
