"""Workforce Category — the 4-category summary, a bar chart, and a role-level
drill-down within whichever category the Director picks."""
import plotly.express as px
import streamlit as st

import ops_metrics as om
from ops_mapping import CATEGORY_COL, WORKFORCE_CATEGORY_ORDER, category_role_breakdown
from ui_helpers import (
    OPS_CATEGORY_COLORS,
    PLOTLY_CONFIG,
    blank_zero,
    full_table_height,
    ops_require_ctx,
    section_title,
    style_fig,
)

ctx = ops_require_ctx()
df_active = ctx["df_active"]
recon = om.reconciliation_summary(df_active)

st.markdown("#### Workforce Category")
st.caption(f"Active headcount as of {ctx['win_end'].strftime('%d %b %Y')} · {ctx['month_label']}")

with st.container(border=True):
    section_title("Category Summary")
    summary = om.category_summary(df_active)
    display = summary.copy()
    display["Headcount"] = display["Headcount"].map(lambda v: f"{v:,}")
    display["% of Total"] = display["% of Total"].map(lambda v: f"{v:.1f}%")
    st.dataframe(display, width="stretch", hide_index=True, height=full_table_height(display))

    if not recon["reconciles"]:
        st.warning(
            f"⚠ {recon['unmapped']} record(s) have a blank Final Role on Ground and aren't in any "
            f"of the 4 categories above — that's why the category total falls short of Total Active "
            f"HC. See the affected records below."
        )

st.write("")

with st.container(border=True):
    section_title("Headcount by Workforce Category")
    bar_data = summary[summary["Category"] != "TOTAL"]
    fig = px.bar(
        bar_data, x="Headcount", y="Category", orientation="h",
        text=blank_zero(bar_data["Headcount"]), color="Category",
        color_discrete_map=OPS_CATEGORY_COLORS, category_orders={"Category": WORKFORCE_CATEGORY_ORDER},
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(title=None, categoryorder="array", categoryarray=WORKFORCE_CATEGORY_ORDER[::-1])
    fig.update_xaxes(title="Headcount")
    st.plotly_chart(style_fig(fig, height=320, gridlines=False), width="stretch",
                     config=PLOTLY_CONFIG, key="ops_category_bar")

st.write("")

with st.container(border=True):
    section_title("Category Sub-Breakdown")
    selected_category = st.radio(
        "Category", WORKFORCE_CATEGORY_ORDER, horizontal=True, label_visibility="collapsed",
        key="ops_category_drilldown",
    )
    st.caption(f"{selected_category} — Final Role on Ground × Designation on System, dynamically from the data.")
    breakdown = category_role_breakdown(df_active, selected_category, om.ROLE_COL, om.DESIGNATION_COL)
    breakdown = breakdown.rename(columns={om.ROLE_COL: "Final Role on Ground", om.DESIGNATION_COL: "Designation on System"})
    if breakdown.empty:
        st.info(f"No {selected_category} records in the current filter.")
    else:
        st.dataframe(breakdown, width="stretch", hide_index=True, height=full_table_height(breakdown))

if recon["unmapped"]:
    with st.container(border=True):
        section_title("Unmapped Records (blank Final Role on Ground)")
        unmapped = df_active[df_active[CATEGORY_COL].str.startswith("Unmapped")]
        cols = [c for c in ["ST ID", "Name", "Department", "Zone", "Reporting Manager Name"] if c in unmapped.columns]
        st.dataframe(unmapped[cols], width="stretch", hide_index=True, height=full_table_height(unmapped))
