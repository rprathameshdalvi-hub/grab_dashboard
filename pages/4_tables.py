"""Detailed Analysis — full-page pivot tables plus the filtered raw-data export.

The summary tables (top 25 rows) are sized to show every row with no inner
scrollbar; only the raw-data dump (potentially thousands of rows) keeps a
scrollable, fixed-height view since showing all of it at once isn't practical.
"""
import streamlit as st

import metrics as m
from ui_helpers import append_total_row, full_table_height, require_ctx, styled_pivot_html

ctx = require_ctx()
df = ctx["df"]
category_label = ctx["category_label"]
win_end = ctx["win_end"]
period_label = ctx["period_label"]
period_buckets = [b for _, b in ctx["sel_period_bucket"]]

st.markdown(f"#### 🏢 {category_label} Active Headcount by Department × Zone — {period_label}")
st.caption(
    f"Active as of {win_end.strftime('%d %b %Y')} (the selected period's closing date) — reconstructed "
    "from join/exit dates, not just today's status. Follows the Category selector, Period, and "
    "Filters bar above."
)
active_dept_zone = m.department_zone_status_asof(df, win_end, "Active")
if not active_dept_zone.empty:
    st.markdown(styled_pivot_html(active_dept_zone, label_col="Department"), unsafe_allow_html=True)
else:
    st.info(f"No active {category_label} employees found for the current filters/period.")

st.write("")
st.markdown(f"#### ⏳ {category_label} Active Headcount by Department & Zone × Tenure Bucket — {period_label}")
st.caption(
    f"Active as of {win_end.strftime('%d %b %Y')}, tenure recomputed as of that same date. "
    "Department + Zone on rows, Tenure Bucket across the header, Grand Total column and row."
)
active_dept_zone_tenure = m.department_zone_tenure_active(df, win_end)
if not active_dept_zone_tenure.empty:
    st.dataframe(
        active_dept_zone_tenure, width="stretch", hide_index=True,
        height=full_table_height(active_dept_zone_tenure),
    )
else:
    st.info(f"No active {category_label} employees found for the current filters/period.")

st.write("")
st.markdown(f"#### ⏳ {category_label} Exits by Department & Zone × Exit Tenure Bracket — {period_label}")
st.caption(
    f"People who exited during {period_label}, grouped by how long they'd been with the company "
    "when they left. Department + Zone on rows, Exit Tenure Bracket across the header."
)
exits_dept_zone_tenure = m.department_zone_tenure_exits(df, period_buckets)
if not exits_dept_zone_tenure.empty:
    st.dataframe(
        exits_dept_zone_tenure, width="stretch", hide_index=True,
        height=full_table_height(exits_dept_zone_tenure),
    )
else:
    st.info(f"No {category_label} exits found for {period_label} with the current filters.")

st.write("")
st.markdown(f"#### 🏢 {category_label} Exits by Department × Zone — {period_label}")
st.caption(
    f"People who exited *during* {period_label} specifically (Last Working Day in that period) — "
    "not a running total of everyone inactive to date. Same Category/Period/Filters bar above."
)
inactive_dept_zone = m.department_zone_exits_in_period(df, period_buckets)
if not inactive_dept_zone.empty:
    st.markdown(
        styled_pivot_html(inactive_dept_zone, label_col="Department", header_bg="#5c5b56"),
        unsafe_allow_html=True,
    )
else:
    st.info(f"No {category_label} exits found for {period_label} with the current filters.")

st.write("")
st.markdown("#### 📍 Headcount by State & City (top 25, × Status)")
state_city = m.headcount_by_state_city(df)
st.dataframe(state_city, width="stretch", hide_index=True, height=full_table_height(state_city))

st.write("")
st.markdown("#### 👥 Reporting Manager — Active vs Inactive (Trailing 12 Months)")
st.caption(
    "Active headcount today (no time rule — active is active right now) alongside Inactive scoped to "
    "the trailing 12 HR months (only people who left in that window, not an all-time ever-exited "
    "count), regardless of the Period picked above. Every manager shown, scrollable — click a column "
    "header to re-sort, e.g. by Inactive to surface high-churn managers a small current team would "
    "otherwise bury."
)
_trend_12 = ctx["trend"]
_trend_12 = _trend_12[_trend_12["HR_Month"] <= ctx["current_bucket"]].tail(12)
_trailing_buckets = _trend_12["HR_Month"].tolist()
rm_active_inactive = m.reporting_manager_active_vs_exits(df, ctx["as_of"], _trailing_buckets)
if not rm_active_inactive.empty:
    rm_active_inactive = append_total_row(rm_active_inactive, "Reporting Manager Name")
    st.dataframe(rm_active_inactive, width="stretch", hide_index=True, height=500)
else:
    st.info(f"No {category_label} records found for the current filters.")

st.write("")
st.markdown("#### 🏢 Headcount by Department & Zone (top 25, × Status)")
by_dept_zone = m.headcount_by_department_zone(df)
st.dataframe(by_dept_zone, width="stretch", hide_index=True, height=full_table_height(by_dept_zone))

st.write("")
st.markdown("#### 📄 Filtered raw data")
st.caption(f"{len(df):,} records — scrollable, since showing all rows at once isn't practical.")
st.dataframe(df, width="stretch", hide_index=True)
csv = df.to_csv(index=False).encode("utf-8")
st.download_button("Download filtered data as CSV", data=csv,
                    file_name="freelancer_hris_filtered.csv", mime="text/csv")
