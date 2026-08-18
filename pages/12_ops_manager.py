"""Reporting Manager Headcount — who owns the workforce. One scrollable Reporting
Manager x Workforce Category matrix (300+ managers) with trailing-12-month exits
folded in as one extra column (not a second table repeating the same Active
number), sorted by Total Active descending, plus a per-manager summary card."""
import streamlit as st

import metrics as m
import ops_metrics as om
from data_loader import hr_month
from ui_helpers import append_total_row, kpi_card, ops_require_ctx, section_title

ctx = ops_require_ctx()
df_active = ctx["df_active"]
df_all = ctx["df_all"]

st.markdown("#### Reporting Manager Headcount")
st.caption(
    f"Active headcount as of {ctx['win_end'].strftime('%d %b %Y')} · {ctx['month_label']} · "
    "sorted by Total Active"
)

matrix = om.category_pivot(df_active, om.RM_COL).rename(columns={"Total": "Total Active"})
trailing_buckets = m.monthly_trend(df_all, ctx["as_of"], bucket_fn=hr_month).tail(12)["HR_Month"].tolist()
rm_exits = m.reporting_manager_active_vs_exits(df_all, ctx["as_of"], trailing_buckets)[
    [om.RM_COL, "Inactive (Last 12 Months)"]
]
# Outer merge, not left: a manager with 0 currently-active reports but exits in the
# trailing 12 months (a team that got fully wound down or reassigned) would otherwise
# silently drop off this table entirely, hiding a genuine churn signal.
full_matrix = matrix.merge(rm_exits, on=om.RM_COL, how="outer")
_numeric_cols = [c for c in full_matrix.columns if c != om.RM_COL]
full_matrix[_numeric_cols] = full_matrix[_numeric_cols].fillna(0).astype(int)
full_matrix["Total"] = full_matrix["Total Active"] + full_matrix["Inactive (Last 12 Months)"]
full_matrix = full_matrix.sort_values("Total Active", ascending=False).reset_index(drop=True)

with st.container(border=True):
    section_title("Reporting Manager × Workforce Category")
    st.caption(
        "Category breakdown of today's active headcount (no time rule — active is active right now), "
        "plus Inactive scoped to the trailing 12 HR months (only people who left in that window, not "
        "all-time) for the same manager — one table, not two with the same Active number repeated. "
        "Click a column header to re-sort (e.g. by Inactive, to surface high-churn managers a small "
        "current team would otherwise bury)."
    )
    if full_matrix.empty:
        st.info("No records in the current filter.")
    else:
        # A display-only copy — the Manager Summary selectbox below reads manager
        # names from full_matrix itself, which must stay free of the "TOTAL" label.
        st.dataframe(append_total_row(full_matrix, om.RM_COL), width="stretch", hide_index=True, height=500)

st.write("")

with st.container(border=True):
    section_title("Manager Summary")
    manager_options = full_matrix[om.RM_COL].tolist() if not full_matrix.empty else []
    if not manager_options:
        st.info("No managers available in the current filter.")
    else:
        picked_manager = st.selectbox("Select a Reporting Manager", manager_options, key="ops_manager_pick")
        summary = om.manager_summary(df_active, picked_manager)
        st.markdown(f"**REPORTING MANAGER**  \n{summary['manager']}")
        m_cols = st.columns(5)
        kpi_card(m_cols[0], "TOTAL HC", f"{summary['total']:,}", highlight=True)
        kpi_card(m_cols[1], "SUPERVISORS", f"{summary['Supervisor']:,}")
        kpi_card(m_cols[2], "TELECALLER", f"{summary['Telecaller']:,}")
        kpi_card(m_cols[3], "AREA MANAGER", f"{summary['Area Manager']:,}")
        kpi_card(m_cols[4], "BACKEND", f"{summary['Backend']:,}")
