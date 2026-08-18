"""Demographics — headcount composition by vertical, geography, zone, employment type, department."""
import plotly.express as px
import streamlit as st

from data_loader import EMPLOYMENT_TYPE_ORDER, STATUS_ORDER, ZONE_ORDER
import metrics as m
from ui_helpers import (
    CHART_TEMPLATE,
    PALETTE,
    PLOTLY_CONFIG,
    STATUS_COLORS,
    blank_zero,
    require_ctx,
    section_title,
    style_fig,
)

ctx = require_ctx()
df, period_label = ctx["df"], ctx["period_label"]
month_order, sel_period_asof = ctx["month_order"], ctx["sel_period_asof"]

# ---------- Row: Vertical | Metro — selected period ----------
c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        section_title(f"Headcount by Business Vertical — {period_label}")
        st.caption("Active employees only, as of each month's closing date. Top 8 verticals shown.")
        data = m.business_vertical_trend(df, sel_period_asof, top_n=8)
        fig = px.bar(data, x="Count", y="BusinessVertical", orientation="h", text=blank_zero(data["Count"]),
                     facet_row="Month", template=CHART_TEMPLATE, color_discrete_sequence=[PALETTE[0]],
                     category_orders={"Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_yaxes(categoryorder="total ascending", title=None)
        fig.update_xaxes(title="Headcount")
        st.plotly_chart(style_fig(fig, height=ctx["facet_row_height"], gridlines=False), width="stretch",
                         config=PLOTLY_CONFIG, key="demo_vertical_chart")

with c2:
    with st.container(border=True):
        section_title(f"Headcount by Metro / Non-Metro — {period_label}")
        st.caption("Active employees only, as of each month's closing date.")
        data = m.metro_trend(df, sel_period_asof)
        fig = px.bar(data, x="Metro or Non-Metro", y="Count", color="Month", barmode="group",
                     text=blank_zero(data["Count"]), template=CHART_TEMPLATE,
                     color_discrete_sequence=PALETTE, category_orders={"Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title="Headcount", legend_title_text="")
        st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG,
                         key="demo_metro_chart")

st.write("")

# ---------- Row: Zone × Status / Employment Type — selected period ----------
c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        section_title(f"Headcount by Zone × Status — {period_label}")
        st.caption("Reconstructed Active/Inactive as of each month's closing date.")
        data = m.zone_status_trend(df, sel_period_asof)
        fig = px.bar(data, x="Zone", y="Count", color="Status", barmode="group",
                     text=blank_zero(data["Count"]), facet_col="Month", template=CHART_TEMPLATE,
                     color_discrete_map=STATUS_COLORS,
                     category_orders={"Zone": ZONE_ORDER, "Status": STATUS_ORDER, "Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_layout(yaxis_title="Headcount", legend_title_text="")
        fig.update_xaxes(title=None)
        st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG,
                         key="demo_zone_status_chart")

with c2:
    with st.container(border=True):
        section_title(f"Headcount by Employment Type — {period_label}")
        st.caption("Active employees only, as of each month's closing date.")
        data = m.employment_type_trend(df, sel_period_asof)
        fig = px.bar(data, x=m.EMP_TYPE_COL, y="Count", color="Month", barmode="group",
                     text=blank_zero(data["Count"]), template=CHART_TEMPLATE,
                     color_discrete_sequence=PALETTE,
                     category_orders={m.EMP_TYPE_COL: EMPLOYMENT_TYPE_ORDER, "Month": month_order})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title="Headcount", legend_title_text="")
        st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG,
                         key="demo_emp_type_chart")

st.write("")

# ---------- Row: Department × Status — selected period ----------
with st.container(border=True):
    section_title(f"Headcount by Department × Status — {period_label}")
    st.caption("Reconstructed Active/Inactive as of each month's closing date.")
    data = m.department_status_trend(df, sel_period_asof)
    fig = px.bar(data, x="Department", y="Count", color="Status", barmode="group",
                 text=blank_zero(data["Count"]), facet_col="Month", template=CHART_TEMPLATE,
                 color_discrete_map=STATUS_COLORS,
                 category_orders={"Status": STATUS_ORDER, "Month": month_order})
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
    fig.update_layout(yaxis_title="Headcount", legend_title_text="")
    fig.update_xaxes(title=None)
    st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG,
                     key="demo_dept_status_chart")

st.write("")

# ---------- Row: Top Roles by Category ----------
with st.container(border=True):
    section_title("Top 10 Roles by Category (Final Role on Ground)")
    st.caption(
        "Top 10 roles within each category, combined into one chart and color-coded by category. "
        "A role that shows up in more than one color (e.g. a support/coordinator title used by both "
        "On Roll and Freelancer) is a genuine overlap, not a repeated row."
    )
    role_data = m.role_counts_by_category(df, top_n=10)
    if not role_data.empty:
        present_cats = [c for c in EMPLOYMENT_TYPE_ORDER if (role_data[m.EMP_TYPE_COL] == c).any()]
        emp_type_colors = {cat: PALETTE[i % len(PALETTE)] for i, cat in enumerate(EMPLOYMENT_TYPE_ORDER)}
        fig = px.bar(
            role_data, x="Count", y="Role", orientation="h", color=m.EMP_TYPE_COL, barmode="group",
            text=blank_zero(role_data["Count"]), template=CHART_TEMPLATE,
            color_discrete_map=emp_type_colors, category_orders={m.EMP_TYPE_COL: present_cats},
        )
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_yaxes(categoryorder="total ascending", title=None)
        fig.update_xaxes(title="Headcount")
        fig.update_layout(legend_title_text="")
        n_roles = role_data["Role"].nunique()
        st.plotly_chart(
            style_fig(fig, height=max(420, 34 * n_roles + 100), gridlines=False),
            width="stretch", config=PLOTLY_CONFIG, key="demo_roles_chart",
        )
    else:
        st.info("No role data available for the current filters.")
