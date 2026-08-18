"""Workforce Category classification for the Operations dashboard.

Business rule (from the Operations Director's brief): every employee must fall
into exactly one of four categories — Supervisor, Telecaller, Area Manager, or
Backend. Backend is the explicit residual/catch-all category for anything that
isn't Supervisor/Telecaller/Area Manager (e.g. MIS, Backend Support, Rider ID &
Follow-Up Handler, Rider Grievance Handler, and every corporate/support function
in the roster) — landing in Backend is not a data-quality problem, it's the
intended design. Only a genuinely *blank* Final Role on Ground is a data-quality
issue, since there's nothing to classify — that's the separate "Unmapped" label.

Classification is intentionally exact-match (not loose substring matching) for
Supervisor and the named Telecaller roles: a role like "Associate - Supervisor
Payroll" contains the word "supervisor" but is a payroll back-office role, not
a field Supervisor — a substring rule would misclassify it. "telecaller" as a
bare substring is kept because it's a single unambiguous domain word with no
observed false positives in the roster (checked against the full active-role
list before shipping this). Area Manager uses a prefix match since the source
data already has an open "Area Manager - <suffix>" naming convention (Billed /
Unbilled / TAS) that this should extend to automatically.
"""
from __future__ import annotations

import pandas as pd

WORKFORCE_CATEGORY_ORDER = ["Supervisor", "Telecaller", "Area Manager", "Backend"]
UNMAPPED_LABEL = "Unmapped (blank role)"
CATEGORY_COL = "Workforce Category"

_SUPERVISOR_EXACT = {"supervisor", "field recruiter - sourcing", "frc"}
_TELECALLER_EXACT = {
    "telecaller", "telecaller - sourcing", "telecaller - retention",
    "rca - customer grievance executive",
}
_AREA_MANAGER_PREFIX = "area manager"


def classify_role(role: object) -> str:
    if not isinstance(role, str) or not role.strip():
        return UNMAPPED_LABEL
    normalized = " ".join(role.strip().lower().split())
    if normalized in _SUPERVISOR_EXACT:
        return "Supervisor"
    if normalized in _TELECALLER_EXACT or "telecaller" in normalized:
        return "Telecaller"
    if normalized.startswith(_AREA_MANAGER_PREFIX):
        return "Area Manager"
    return "Backend"


def add_workforce_category(df: pd.DataFrame, role_col: str) -> pd.DataFrame:
    """Adds a Workforce Category column without touching any original source column."""
    out = df.copy()
    out[CATEGORY_COL] = out[role_col].map(classify_role)
    return out


def category_role_breakdown(
    df: pd.DataFrame, category: str, role_col: str, designation_col: str
) -> pd.DataFrame:
    """Final Role on Ground x Designation on System headcount within one Workforce
    Category — built dynamically from whatever roles are actually present, never
    a hard-coded role list (Backend's composition especially varies over time)."""
    sub = df[df[CATEGORY_COL] == category]
    out = (
        sub.groupby([role_col, designation_col], observed=True, dropna=False)
        .size()
        .reset_index(name="Headcount")
        .sort_values("Headcount", ascending=False)
        .reset_index(drop=True)
    )
    return out
