"""Attrition & Hiring Analysis — who's leaving, who's joining, and why, for the
selected period.

Merged from two separate tabs (Attrition Analysis + Hiring Analysis) after review
feedback that Active/Inactive-flavored trend data was showing up in too many
overlapping charts (a % attrition trend, a separate exits-count trend, and a
combined hires-vs-exits trend all covered the same underlying numbers). Consolidated
down to exactly one Active-side chart and one Inactive-side chart per pairing
(Monthly Hires vs Monthly Exits, Tenure vs Exit Tenure) instead of three-plus views
of the same thing.
"""
import pandas as pd
import plotly.express as px
import streamlit as st

from data_loader import TENURE_BUCKET_ORDER, ZONE_ORDER
import metrics as m
from ui_helpers import (
    CHART_TEMPLATE,
    HIRE_EXIT_COLORS,
    HIRE_TYPE_COLORS,
    PLOTLY_CONFIG,
    blank_zero,
    full_table_height,
    kpi_card,
    require_ctx,
    section_title,
    style_fig,
)

ctx = require_ctx()
df, period_label, as_of = ctx["df"], ctx["period_label"], ctx["as_of"]
month_order, sel_period_asof, sel_period_bucket = ctx["month_order"], ctx["sel_period_asof"], ctx["sel_period_bucket"]
facet_row_height = ctx["facet_row_height"]

# ---------- KPI row: selected period ----------
hires, exits = ctx["selected_hires"], ctx["selected_exits"]
net = hires - exits
hire_mix = m.hire_type_trend(df, sel_period_bucket)
mix_totals = hire_mix.groupby("New / Replacement / Rejoining")["Count"].sum()
replacement_share = (mix_totals.get("Replacement", 0) / hires * 100) if hires else float("nan")

k1, k2, k3, k4, k5 = st.columns(5)
kpi_card(k1, f"New Hires – {period_label}", f"{hires:,}", sub="Joiners in selected period")
kpi_card(k2, f"Exits – {period_label}", f"{exits:,}", sub="Separations in selected period")
kpi_card(k3, "Net Headcount Change", f"{net:+,}", sub="Hires minus exits, selected period")
kpi_card(k4, f"Attrition Rate – {period_label}",
          f"{ctx['selected_attrition']:.1f}%" if pd.notna(ctx["selected_attrition"]) else "—",
          sub="Exits ÷ avg headcount × 100", highlight=True)
kpi_card(k5, "Replacement Share", f"{replacement_share:.0f}%" if pd.notna(replacement_share) else "—",
          sub="Share of hires replacing someone who left")

st.write("")

# ---------- Row: Monthly Hires (Active) vs Monthly Exits (Inactive) — trailing 12 months ----------
trend_12 = ctx["trend"]
trend_12 = trend_12[trend_12["HR_Month"] <= ctx["current_bucket"]].tail(12).copy()
trend_12["Month"] = trend_12["HR_Month"].dt.strftime("%b-%y")
month_seq = trend_12["Month"].tolist()

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        section_title("Monthly Hires (Active) — Trailing 12 Months")
        st.caption("New joiners per HR month, trailing 12 months regardless of the Period picked above.")
        if not trend_12.empty:
            fig = px.bar(
                trend_12, x="Month", y="Hires", text=blank_zero(trend_12["Hires"]), template=CHART_TEMPLATE,
                color_discrete_sequence=[HIRE_EXIT_COLORS["Hires"]], category_orders={"Month": month_seq},
            )
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(xaxis_title=None, yaxis_title="Hires", showlegend=False)
            fig.update_yaxes(rangemode="tozero")
            st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
        else:
            st.info("No monthly hiring data available for the current filters.")

with c2:
    with st.container(border=True):
        section_title("Monthly Exits (Inactive) — Trailing 12 Months")
        st.caption("Separations per HR month, trailing 12 months regardless of the Period picked above.")
        if not trend_12.empty:
            fig = px.bar(
                trend_12, x="Month", y="Exits", text=blank_zero(trend_12["Exits"]), template=CHART_TEMPLATE,
                color_discrete_sequence=[HIRE_EXIT_COLORS["Exits"]], category_orders={"Month": month_seq},
            )
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(xaxis_title=None, yaxis_title="Exits", showlegend=False)
            fig.update_yaxes(rangemode="tozero")
            st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
        else:
            st.info("No monthly exit data available for the current filters.")

st.write("")

# ---------- Row: Attrition by reason — selected period + trailing 12 months ----------
with st.container(border=True):
    section_title(f"Top Attrition Reasons — {period_label}")
    data = m.attrition_reason_trend(df, sel_period_bucket, top_n=10)
    if not data.empty:
        fig = px.bar(data, x="Count", y="Reason", orientation="h", text=blank_zero(data["Count"]),
                     facet_row="Month", template=CHART_TEMPLATE, color_discrete_sequence=[HIRE_EXIT_COLORS["Exits"]],
                     category_orders={"Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_yaxes(categoryorder="total ascending", title=None)
        fig.update_xaxes(title="Exits", showticklabels=False, dtick=1)
        st.plotly_chart(style_fig(fig, height=facet_row_height, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("No exit data in current filter.")

    st.write("")
    st.markdown("**Top Attrition Reasons — Trailing 12 Months**")
    st.caption(
        "Same trailing 12 months as the charts above, regardless of the single month picked in "
        "Period — one combined ranking across the full year, not faceted by month."
    )
    year_buckets = [(b.strftime("%b-%y"), b) for b in trend_12["HR_Month"]]
    year_data = m.attrition_reason_trend(df, year_buckets, top_n=10)
    if not year_data.empty:
        year_agg = year_data.groupby("Reason", as_index=False)["Count"].sum()
        fig_year = px.bar(year_agg, x="Count", y="Reason", orientation="h", text=blank_zero(year_agg["Count"]),
                           template=CHART_TEMPLATE, color_discrete_sequence=[HIRE_EXIT_COLORS["Hires"]])
        fig_year.update_traces(textposition="outside", cliponaxis=False)
        fig_year.update_yaxes(categoryorder="total ascending", title=None)
        fig_year.update_xaxes(title="Exits")
        st.plotly_chart(style_fig(fig_year, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("No exit data in the trailing 12 months for the current filters.")

st.write("")

# ---------- Row: Tenure Distribution (Active) vs Exit Tenure Distribution (Inactive) ----------
c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        section_title(f"Tenure Distribution (Active) — {period_label}")
        st.caption("Active employees only, tenure recomputed as of each month's closing date.")
        data = m.tenure_bucket_trend(df, sel_period_asof)
        fig = px.bar(data, x="Tenure Bucket", y="Count", text=blank_zero(data["Count"]),
                     facet_row="Month", template=CHART_TEMPLATE, color_discrete_sequence=[HIRE_EXIT_COLORS["Hires"]],
                     category_orders={"Tenure Bucket": TENURE_BUCKET_ORDER, "Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_layout(xaxis_title=None, yaxis_title="Headcount")
        fig.update_xaxes(tickangle=-35)
        st.plotly_chart(style_fig(fig, height=facet_row_height, gridlines=False), width="stretch", config=PLOTLY_CONFIG)

with c2:
    with st.container(border=True):
        section_title(f"Exit Tenure Distribution (Inactive) — {period_label}")
        st.caption("How long people had been with the company when they left.")
        data = m.exit_tenure_bracket_trend(df, sel_period_bucket)
        fig = px.bar(data, x="Exit Tenure Bracket", y="Count", text=blank_zero(data["Count"]),
                     facet_row="Month", template=CHART_TEMPLATE, color_discrete_sequence=[HIRE_EXIT_COLORS["Exits"]],
                     category_orders={"Exit Tenure Bracket": TENURE_BUCKET_ORDER, "Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_layout(xaxis_title=None, yaxis_title="Exits")
        fig.update_xaxes(tickangle=-35)
        st.plotly_chart(style_fig(fig, height=facet_row_height, gridlines=False), width="stretch", config=PLOTLY_CONFIG)

st.write("")

# ---------- Row: Hire type split — selected period ----------
with st.container(border=True):
    section_title(f"Hire Type Split (New vs Replacement vs Rejoining) — {period_label}")
    if not hire_mix.empty and hires:
        fig = px.bar(
            hire_mix, x="Count", y="New / Replacement / Rejoining", orientation="h",
            text=blank_zero(hire_mix["Count"]), facet_row="Month", template=CHART_TEMPLATE,
            color="New / Replacement / Rejoining", color_discrete_map=HIRE_TYPE_COLORS,
            category_orders={"Month": month_order, "New / Replacement / Rejoining": ["New", "Replacement", "Rejoining"]},
        )
        fig.update_traces(textposition="outside", cliponaxis=False, showlegend=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_yaxes(title=None)
        fig.update_xaxes(title="Hires")
        st.plotly_chart(style_fig(fig, height=max(240, 90 * len(month_order)), gridlines=False),
                         width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("No hires in current filter.")

st.write("")

# ---------- Row: Hiring mix by Zone / Department — selected period ----------
c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        section_title(f"Hiring Mix by Zone (New vs Replacement) — {period_label}")
        data = m.hiring_mix_zone_trend(df, sel_period_bucket)
        fig = px.bar(data, x="Zone", y="Count", color="New / Replacement / Rejoining", barmode="group",
                     text=blank_zero(data["Count"]), facet_col="Month", template=CHART_TEMPLATE,
                     color_discrete_map=HIRE_TYPE_COLORS,
                     category_orders={"Zone": ZONE_ORDER, "Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_layout(yaxis_title="Headcount", legend_title_text="")
        fig.update_xaxes(title=None)
        st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)

with c2:
    with st.container(border=True):
        section_title(f"Hiring Mix by Department (New vs Replacement) — {period_label}")
        data = m.hiring_mix_department_trend(df, sel_period_bucket)
        fig = px.bar(data, x="Department", y="Count", color="New / Replacement / Rejoining", barmode="group",
                     text=blank_zero(data["Count"]), facet_col="Month", template=CHART_TEMPLATE,
                     color_discrete_map=HIRE_TYPE_COLORS, category_orders={"Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_layout(yaxis_title="Headcount", legend_title_text="")
        fig.update_xaxes(title=None, tickangle=-35)
        st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)

st.write("")

# ---------- Row: On Notice — who's leaving next, not yet counted as an exit ----------
on_notice_zone = m.on_notice_by_dimension(df, "Zone")
c1, c2 = st.columns([2, 3])
with c1:
    with st.container(border=True):
        section_title("On Notice by Zone")
        st.caption(
            "Still active — serving out a notice period, not yet an exit. Excluded from every Exits/"
            "Attrition figure on this page until their last working day actually passes."
        )
        if not on_notice_zone.empty:
            fig = px.bar(on_notice_zone, x="Zone", y="Count", text=blank_zero(on_notice_zone["Count"]),
                         template=CHART_TEMPLATE, color_discrete_sequence=[HIRE_TYPE_COLORS["Replacement"]])
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(xaxis_title=None, yaxis_title="On Notice", showlegend=False)
            st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
        else:
            st.info("Nobody is currently on notice in the current filters.")

with c2:
    with st.container(border=True):
        section_title("Who's On Notice")
        st.caption("Soonest last working day first — the handover/backfill-planning list.")
        detail = m.on_notice_detail(df, as_of)
        if not detail.empty:
            st.dataframe(detail, width="stretch", hide_index=True, height=full_table_height(detail))
        else:
            st.info("Nobody is currently on notice in the current filters.")
