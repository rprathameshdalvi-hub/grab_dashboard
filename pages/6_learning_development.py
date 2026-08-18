"""Learning & Development — rider training completion, from the separate
"Dashboard Master Sheet.xlsx" workbook (Risk Factor / Express Delivery programs).

Independent of the Freelancer HRIS filter bar in app.py — different dataset
entirely (riders, not the HR employee roster) — so this page loads and filters
its own data rather than reading st.session_state["ctx"].
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import ld_metrics as lm
from ld_data_loader import DEFAULT_LD_SOURCE_PATH, PROGRAM_OPTIONS, load_training_data
from ui_helpers import (
    BRAND_GOLD,
    BRAND_NAVY,
    BRAND_ORANGE,
    BRAND_RED,
    CHART_TEMPLATE,
    PALETTE,
    PLOTLY_CONFIG,
    TRAINING_STATUS_COLORS,
    blank_zero,
    exec_summary_banner,
    insight_card,
    kpi_card,
    section_title,
    style_fig,
)

st.markdown("#### 🎓 Learning & Development — Rider Training")

source_path = DEFAULT_LD_SOURCE_PATH
try:
    file_mtime = Path(source_path).stat().st_mtime
except FileNotFoundError:
    st.error(f"File not found: {source_path}")
    st.stop()


@st.cache_data(show_spinner="Loading training data...")
def _load(path: str, program: str, mtime: float) -> pd.DataFrame:
    return load_training_data(path, program)


prog_col, refresh_col = st.columns([3, 1])
with prog_col:
    program = st.radio(
        "Training Program", PROGRAM_OPTIONS, horizontal=True,
        label_visibility="collapsed",
    )
with refresh_col:
    if st.button("🔄 Refresh Now", width="stretch", key="ld_refresh", type="primary"):
        _load.clear()
        st.rerun()

_caption = (
    "ℹ️ Risk Factor and Express Delivery read from separate sheets in the workbook, but currently "
    "hold identical data — Express Delivery isn't populated with its own numbers yet."
)
if program == "All":
    _caption += (
        " \"All\" combines both programs — a rider assigned to both counts once per program, since "
        "each is its own training assignment, not a duplicate. Until Express Delivery gets real data, "
        "All will show roughly double the Risk Factor numbers."
    )
st.caption(_caption)

try:
    df_raw = _load(source_path, program, file_mtime)
except Exception as e:
    st.error(f"Failed to load training workbook: {e}")
    st.stop()

with st.expander("⚙️ Filters — click to expand / collapse", expanded=False):
    f1, f2, f3, f4 = st.columns(4)
    zones = f1.multiselect("Zone", sorted(df_raw["Zones"].dropna().unique()), key=f"ld_zone_{program}")
    states = f2.multiselect("State", sorted(df_raw["States"].dropna().unique()), key=f"ld_state_{program}")
    vehicle_types = f3.multiselect(
        "Vehicle Type", sorted(df_raw["Vehicle Type"].dropna().unique()), key=f"ld_vehicle_{program}"
    )
    rider_types = f4.multiselect(
        "Rider Type", sorted(df_raw["Rider Type"].dropna().unique()), key=f"ld_ridertype_{program}"
    )

    f5, f6 = st.columns(2)
    statuses = f5.multiselect("Training Status", lm.TRAINING_STATUS_ORDER, key=f"ld_status_{program}")
    functionality = f6.multiselect(
        "Training Functionality", sorted(df_raw["Training Functionality"].dropna().unique()),
        key=f"ld_func_{program}",
    )

    df = df_raw.copy()
    if zones:
        df = df[df["Zones"].isin(zones)]
    if states:
        df = df[df["States"].isin(states)]
    if vehicle_types:
        df = df[df["Vehicle Type"].isin(vehicle_types)]
    if rider_types:
        df = df[df["Rider Type"].isin(rider_types)]
    if statuses:
        df = df[df[lm.STATUS_COL].isin(statuses)]
    if functionality:
        df = df[df["Training Functionality"].isin(functionality)]

    st.caption(f"{len(df):,} of {len(df_raw):,} riders shown")

# ---------- KPI row ----------
# rate_color (hex) still feeds the "Supporting detail" insight_card below, unchanged
# from before — that component keeps its own literal-hex convention. The KPI cards
# above it use the newer highlight/warning system instead: white by default, orange
# only once Completion Rate has actually dropped out of the "good" zone.
kpi = lm.kpi_summary(df)
rate = kpi["completion_rate_pct"]
rate_color = (
    BRAND_GOLD if pd.notna(rate) and rate >= 80
    else BRAND_ORANGE if pd.notna(rate) and rate >= 50
    else BRAND_RED if pd.notna(rate)
    else BRAND_NAVY
)
rate_needs_warning = pd.notna(rate) and rate < 80

k1, k2, k3, k4, k5 = st.columns(5)
kpi_card(k1, "Total Riders", f"{kpi['total_riders']:,}")
kpi_card(k2, "Training Completed", f"{kpi['completed']:,}")
kpi_card(k3, "Not Started", f"{kpi['not_started']:,}")
kpi_card(k4, "Completion Rate", f"{rate:.1f}%" if pd.notna(rate) else "—", warning=rate_needs_warning)
kpi_card(k5, "Training Disabled", f"{kpi['disabled']:,}", sub="Excluded from training flow")

st.write("")

# =====================================================================================
# Insights — plain-language summary first, then the same numbers as scannable cards.
# Mirrors the pattern on the main HRIS Insights tab (pages/5_insights.py).
# =====================================================================================
st.markdown("#### 💡 Key Insights")
st.caption("Auto-generated from the current Training Program and Filters selection above.")

zone_rates = lm.completion_rate_by_dimension(df, "Zones", min_group_size=20)
has_zone_hotspot = not zone_rates.empty
state_rates = lm.completion_rate_by_dimension(df, "States", min_group_size=30)
has_state_hotspot = not state_rates.empty

insight_trend = lm.completion_trend_by_onboard_month(df, trailing_months=12)
# The most recent month is always still "settling" (riders just onboarded haven't had
# time to complete), so it's excluded before judging whether the trend is improving.
settled_trend = insight_trend.iloc[:-1] if len(insight_trend) > 1 else insight_trend
has_cohort_trend = len(settled_trend) >= 6
if has_cohort_trend:
    cohort_recent = settled_trend.tail(3)["Completion_Rate_%"].mean()
    cohort_earlier = settled_trend.iloc[:-3].tail(3)["Completion_Rate_%"].mean()
    cohort_diff = cohort_recent - cohort_earlier
    cohort_direction = "improving" if cohort_diff > 2 else "declining" if cohort_diff < -2 else "holding steady"

program_phrase = "across all training programs" if program == "All" else f"in the {program} program"
sentences = []
if kpi["total_riders"]:
    sentences.append(
        f"Across <strong>{kpi['total_riders']:,}</strong> riders {program_phrase}, training completion "
        f"stands at <strong>{rate:.1f}%</strong> — {kpi['completed']:,} completed, "
        f"{kpi['not_started']:,} not started."
    )
if has_zone_hotspot:
    wz = zone_rates.iloc[0]
    sentences.append(
        f"<strong>{wz['Zones']}</strong> lags furthest behind at {wz['Completion_Rate_%']:.0f}% completion "
        f"({int(wz['Total'] - wz['Completed']):,} riders still pending)."
    )
if has_state_hotspot:
    ws = state_rates.iloc[0]
    sentences.append(
        f"By state, <strong>{ws['States']}</strong> is the weakest spot at {ws['Completion_Rate_%']:.0f}% "
        "completion."
    )
if has_cohort_trend:
    sentences.append(
        f"Onboarding-cohort completion is <strong>{cohort_direction}</strong> — the last 3 settled months "
        f"average {cohort_recent:.0f}% vs {cohort_earlier:.0f}% three months before that."
    )
if len(sentences) <= 1:
    sentences.append("Not enough data in the current filters to surface further patterns.")

exec_summary_banner(f"{program}", [sentences])

section_title("📌 Supporting detail")
r1c1, r1c2 = st.columns(2)
r2c1, r2c2 = st.columns(2)

insight_card(
    r1c1, "📋", f"{rate:.1f}% training completion" if pd.notna(rate) else "No completion data",
    f"{kpi['completed']:,} completed of {kpi['total_riders']:,} riders ({kpi['not_started']:,} not started).",
    rate_color,
)

if has_zone_hotspot:
    wz = zone_rates.iloc[0]
    insight_card(
        r1c2, "🌡️", f"{wz['Zones']} is the completion hotspot",
        f"{wz['Completion_Rate_%']:.0f}% completion — {int(wz['Total'] - wz['Completed']):,} of "
        f"{int(wz['Total']):,} riders still pending, the lowest rate of any zone.",
        "#d03b3b" if wz["Completion_Rate_%"] < 50 else "#eda100",
    )
else:
    insight_card(r1c2, "🌡️", "No zone data", "Not enough riders per zone to rank.", "#898781")

if has_state_hotspot:
    ws = state_rates.iloc[0]
    insight_card(
        r2c1, "📍", f"{ws['States']} needs the most attention",
        f"{ws['Completion_Rate_%']:.0f}% completion across {int(ws['Total']):,} riders — the weakest state "
        "(states with under 30 riders excluded from ranking).",
        "#d03b3b" if ws["Completion_Rate_%"] < 50 else "#eda100",
    )
else:
    insight_card(r2c1, "📍", "No state data", "Not enough riders per state to rank.", "#898781")

if has_cohort_trend:
    trend_icon = "📈" if cohort_diff > 2 else "📉" if cohort_diff < -2 else "➖"
    trend_color = "#1baf7a" if cohort_diff > 2 else "#d03b3b" if cohort_diff < -2 else "#898781"
    insight_card(
        r2c2, trend_icon, f"Cohort completion {cohort_direction}",
        f"Last 3 settled onboarding months average {cohort_recent:.0f}% completion vs "
        f"{cohort_earlier:.0f}% three months earlier.",
        trend_color,
    )
else:
    insight_card(r2c2, "📈", "Not enough history", "Need more onboarding months to judge a trend.", "#898781")

st.write("")

# ---------- Row: Training completion by Zone ----------
with st.container(border=True):
    section_title("Training Completion by Zone")
    data = lm.completion_by_dimension(df, "Zones")
    if not data.empty:
        fig = px.bar(
            data, x="Zones", y="Count", color=lm.STATUS_COL, barmode="group",
            text=blank_zero(data["Count"]), template=CHART_TEMPLATE,
            color_discrete_map=TRAINING_STATUS_COLORS,
            category_orders={lm.STATUS_COL: lm.TRAINING_STATUS_ORDER},
        )
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title="Riders", legend_title_text="")
        st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("No data for current filters.")

st.write("")

# ---------- Row: Vehicle Type / Rider Type ----------
c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        section_title("Training Completion by Vehicle Type")
        data = lm.completion_by_dimension(df, "Vehicle Type")
        if not data.empty:
            fig = px.bar(
                data, x="Vehicle Type", y="Count", color=lm.STATUS_COL, barmode="group",
                text=blank_zero(data["Count"]), template=CHART_TEMPLATE,
                color_discrete_map=TRAINING_STATUS_COLORS,
                category_orders={lm.STATUS_COL: lm.TRAINING_STATUS_ORDER},
            )
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(xaxis_title=None, yaxis_title="Riders", legend_title_text="")
            st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
        else:
            st.info("No data for current filters.")

with c2:
    with st.container(border=True):
        section_title("Training Completion by Rider Type")
        data = lm.completion_by_dimension(df, "Rider Type")
        if not data.empty:
            fig = px.bar(
                data, x="Rider Type", y="Count", color=lm.STATUS_COL, barmode="group",
                text=blank_zero(data["Count"]), template=CHART_TEMPLATE,
                color_discrete_map=TRAINING_STATUS_COLORS,
                category_orders={lm.STATUS_COL: lm.TRAINING_STATUS_ORDER},
            )
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(xaxis_title=None, yaxis_title="Riders", legend_title_text="")
            st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
        else:
            st.info("No data for current filters.")

st.write("")

# ---------- Row: Training completion by State (top 15) ----------
with st.container(border=True):
    section_title("Training Completion by State — Top 15")
    data = lm.completion_by_dimension(df, "States", top_n=15)
    if not data.empty:
        fig = px.bar(
            data, x="Count", y="States", orientation="h", color=lm.STATUS_COL, barmode="stack",
            text=blank_zero(data["Count"]), template=CHART_TEMPLATE,
            color_discrete_map=TRAINING_STATUS_COLORS,
            category_orders={lm.STATUS_COL: lm.TRAINING_STATUS_ORDER},
        )
        fig.update_traces(textposition="inside")
        fig.update_yaxes(categoryorder="total ascending", title=None)
        fig.update_xaxes(title="Riders")
        fig.update_layout(legend_title_text="")
        st.plotly_chart(style_fig(fig, height=max(340, 28 * data["States"].nunique()), gridlines=False),
                         width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("No data for current filters.")

st.write("")

# ---------- Row: Completion rate by onboarding month (cohort trend) ----------
with st.container(border=True):
    section_title("Training Completion Rate by Onboarding Month — Trailing 12 Months")
    st.caption(
        "Cohort view: share of riders onboarded in each month who have completed training as of "
        "today. Recent months will understate completion — those riders have had the least time."
    )
    trend = lm.completion_trend_by_onboard_month(df, trailing_months=12)
    if not trend.empty:
        trend["Label"] = trend["Completion_Rate_%"].map(lambda v: f"{v:.0f}%")
        fig = px.bar(
            trend, x="Month", y="Completion_Rate_%", text="Label", template=CHART_TEMPLATE,
            color_discrete_sequence=[PALETTE[2]], category_orders={"Month": trend["Month"].tolist()},
        )
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title="Completion Rate %", showlegend=False)
        fig.update_yaxes(ticksuffix="%", rangemode="tozero")
        st.plotly_chart(style_fig(fig, gridlines=False), width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("No onboarding-date data available for current filters.")

st.write("")

# ---------- Row: Pending training drill-down ----------
with st.container(border=True):
    section_title("Pending Training — Not Started Riders")
    st.caption(f"{kpi['not_started']:,} riders, most recently onboarded first. Full list below and in the CSV export.")
    pending = lm.not_started_table(df)
    st.dataframe(pending, width="stretch", hide_index=True)
    csv = pending.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download pending-training list as CSV", data=csv,
        file_name=f"pending_training_{program.lower().replace(' ', '_')}.csv", mime="text/csv",
    )
