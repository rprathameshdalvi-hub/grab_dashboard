"""Executive Overview — Operations Workforce Intelligence.

Headcount only: total active headcount, the 4 Workforce Category KPIs, monthly
headcount movement (Opening/Joiners/Exits/Closing), and a 12-month trend the
Director can switch between Total and any one category. No attrition/cost/
performance metrics — see ops_mapping.py and ops_metrics.py for why.
"""
import plotly.graph_objects as go
import streamlit as st

import ops_metrics as om
from ops_mapping import WORKFORCE_CATEGORY_ORDER
from ui_helpers import (
    OPS_CATEGORY_COLORS,
    PLOTLY_CONFIG,
    kpi_card,
    ops_require_ctx,
    section_title,
    style_fig,
)

ctx = ops_require_ctx()
df_active = ctx["df_active"]
df_all = ctx["df_all"]

st.markdown(
    """
    <div style="background:linear-gradient(135deg,#0A3B6B,#1E5AA8);border-radius:14px;
                padding:22px 28px;margin-bottom:16px;box-shadow:0 4px 16px rgba(10,59,107,0.25);">
        <div style="color:#ffffff;font-size:1.7rem;font-weight:700;letter-spacing:0.02em;">
            OPERATIONS WORKFORCE INTELLIGENCE
        </div>
        <div style="color:#cfe0f5;font-size:0.95rem;margin-top:4px;">Headcount Control Center</div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption(f"Headcount as of {ctx['win_end'].strftime('%d %b %Y')} · {ctx['month_label']}")

# ---------- Data Quality warning (prominent, never silently hidden) ----------
recon = om.reconciliation_summary(df_active)
if not recon["reconciles"]:
    st.warning(
        f"⚠ Data Quality: {recon['unmapped']} record(s) have a blank Final Role on Ground and "
        f"can't be assigned a Workforce Category — Supervisors + Telecaller + Area Manager + "
        f"Backend = {recon['category_total']:,}, which is short of Total Active HC "
        f"({recon['total_active_hc']:,}). See the affected roles on the Workforce Category page."
    )

# ---------- Total Active Headcount ----------
st.markdown("")
total_col = st.columns([1, 3])[0]
kpi_card(total_col, "TOTAL ACTIVE HEADCOUNT", f"{len(df_active):,}", sub=ctx["month_label"], highlight=True)

st.write("")
summary = om.category_summary(df_active)
cat_row = summary[summary["Category"] != "TOTAL"]
cols = st.columns(4)
for col, (_, row) in zip(cols, cat_row.iterrows()):
    kpi_card(
        col, row["Category"].upper(), f"{int(row['Headcount']):,}",
        sub=f"{row['% of Total']:.1f}% of total",
    )

st.write("")

# ---------- Headcount Movement ----------
with st.container(border=True):
    section_title("Headcount Movement")
    movement = om.headcount_movement(df_all, ctx["as_of"])
    if movement is None:
        st.info("Not enough joining-date history in the current filter to compute headcount movement.")
    else:
        st.caption(f"Opening + New Joiners − Exits = Closing, for {movement['month_label']} (latest complete month)")
        mv_cols = st.columns(4)
        kpi_card(mv_cols[0], "Opening Headcount", f"{movement['opening_hc']:,}")
        kpi_card(mv_cols[1], "New Joiners", f"{movement['joiners']:,}")
        kpi_card(mv_cols[2], "Exits", f"{movement['exits']:,}")
        kpi_card(mv_cols[3], "Closing Headcount", f"{movement['closing_hc']:,}", highlight=True)

st.write("")

# ---------- 12-Month Headcount Trend ----------
with st.container(border=True):
    section_title("Total Active Headcount — 12 Month Trend")
    trend_choice = st.radio(
        "Trend view", ["Total"] + WORKFORCE_CATEGORY_ORDER, horizontal=True, label_visibility="collapsed",
        key="ops_trend_choice",
    )
    trend = om.category_trend_12mo(df_all, ctx["as_of"], trend_choice)
    if trend.empty:
        st.info("Not enough history in the current filter to draw a trend.")
    else:
        color = "#0A3B6B" if trend_choice == "Total" else OPS_CATEGORY_COLORS.get(trend_choice, "#0A3B6B")
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=trend["HR_Month"], y=trend["Closing_HC"], mode="lines+markers+text",
            line=dict(color=color, width=3), marker=dict(size=7, color=color),
            text=trend["Closing_HC"].map(lambda v: f"{v:,}"), textposition="top center",
            name=trend_choice,
        ))
        fig.update_layout(showlegend=False)
        fig.update_xaxes(title=None, tickformat="%b %Y")
        fig.update_yaxes(title="Headcount")
        st.plotly_chart(style_fig(fig, height=360), width="stretch", config=PLOTLY_CONFIG, key="ops_trend_chart")

st.write("")

# ---------- Data Quality ----------
with st.expander("📋 Data Quality — source workbook health check (full roster, not just this filter)"):
    dq = ctx["data_quality"]
    dq_cols = st.columns(3)
    dq_cols[0].metric("Total records", f"{dq['total_records']:,}")
    dq_cols[1].metric("Active records", f"{dq['active_records']:,}")
    dq_cols[2].metric("Inactive records", f"{dq['inactive_records']:,}")
    dq_cols2 = st.columns(3)
    dq_cols2[0].metric("Missing ST ID", f"{dq['missing_st_id']:,}")
    dq_cols2[1].metric("Missing Name", f"{dq['missing_name']:,}")
    dq_cols2[2].metric("Missing Department", f"{dq['missing_department']:,}")
    dq_cols3 = st.columns(3)
    dq_cols3[0].metric("Missing Zone", f"{dq['missing_zone']:,}")
    dq_cols3[1].metric("Missing State", f"{dq['missing_state']:,}")
    dq_cols3[2].metric("Missing Reporting Manager", f"{dq['missing_reporting_manager']:,}")
    if dq["unmapped_category"]:
        st.warning(f"⚠ {dq['unmapped_category']:,} record(s) require Workforce Category mapping (blank role).")
        st.caption("Affected Final Role on Ground values: " + ", ".join(dq["unmapped_roles"]))
    else:
        st.success("✓ Every record with a Final Role on Ground is mapped to a Workforce Category.")
