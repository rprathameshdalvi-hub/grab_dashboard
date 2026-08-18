"""Overview — headline KPIs for the selected period, month-to-date band, infant attrition."""
import pandas as pd
import streamlit as st

from ui_helpers import kpi_card, require_ctx

ctx = require_ctx()
kpi, infant = ctx["kpi"], ctx["infant"]
period_label, period_window, period_tag = ctx["period_label"], ctx["period_window"], ctx["period_tag"]

# ---------- Header banner ----------
st.markdown(
    f"""
    <div style="background:linear-gradient(135deg,#0A3B6B,#1E5AA8);border-radius:14px;
                padding:20px 26px;margin-bottom:14px;box-shadow:0 4px 16px rgba(10,59,107,0.25);">
        <div style="color:#ffffff;font-size:1.55rem;font-weight:700;">📊 Executive HR Dashboard</div>
        <div style="color:#cfe0f5;font-size:0.85rem;margin-top:4px;">
            Period: {period_label} ({period_window}){period_tag}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- KPI row: selected period (sidebar From/To Year+Month range) ----------
# Color is scarce and deliberate: Attrition Rate is the one KPI on this page that
# should draw the eye first (gold), everything else is a plain white card.
k1, k2, k3, k4, k5 = st.columns(5)
kpi_card(k1, "Total Active Headcount", f"{ctx['selected_closing_hc']:,}",
          sub=f"Active employees as of {ctx['win_end'].strftime('%d %b %Y')}")
kpi_card(k2, f"Exits – {period_label}", f"{ctx['selected_exits']:,}",
          sub="Separations in selected period")
kpi_card(k3, f"Attrition Rate – {period_label}",
          f"{ctx['selected_attrition']:.1f}%" if pd.notna(ctx["selected_attrition"]) else "—",
          sub="Exits ÷ avg headcount × 100", highlight=True)
kpi_card(k4, "Avg Tenure (Months)",
          f"{ctx['avg_tenure_months']:.1f}" if pd.notna(ctx["avg_tenure_months"]) else "—",
          sub=f"Active as of {ctx['win_end'].strftime('%d %b %Y')}")
kpi_card(k5, f"New Hires – {period_label}", f"{ctx['selected_hires']:,}",
          sub="Joiners in selected period")

# ---------- In-progress period band ----------
st.markdown(
    f"""<div class="mtd-band">
            IN-PROGRESS PERIOD &nbsp;•&nbsp; {ctx['current_bucket'].strftime('%b %Y').upper()}
            ({ctx['cur_start'].strftime('%d-%b')} → {ctx['cur_end'].strftime('%d-%b-%Y')}) &nbsp;•&nbsp;
            month-to-date as of {ctx['as_of'].strftime('%d-%b-%Y')} &nbsp;•&nbsp;
            day {ctx['day_of_period']} of {ctx['days_in_period']}
        </div>""",
    unsafe_allow_html=True,
)

j1, j2, j3, j4, j5, j6 = st.columns(6)
kpi_card(j1, "Headcount Today", f"{kpi['active']:,}")
kpi_card(j2, "Exits MTD", f"{ctx['mtd_exits']:,}")
kpi_card(j3, "Attrition MTD", f"{ctx['mtd_attrition']:.1f}%" if pd.notna(ctx["mtd_attrition"]) else "—")
kpi_card(j4, "Net Change MTD", f"{ctx['mtd_net']:+,}")
kpi_card(j5, "New Hires MTD", f"{ctx['mtd_hires']:,}")
kpi_card(j6, "On Notice Today", f"{kpi['on_notice']:,}", warning=True)

st.write("")

# ---------- Infant attrition ----------
with st.container(border=True):
    st.markdown(
        '<div class="section-title">Infant Attrition (share of exits in current filter)</div>',
        unsafe_allow_html=True,
    )
    st.caption("Tiers are mutually exclusive exit-tenure bands — they add up to Total Exits.")
    i1, i2, i3, i4, i5 = st.columns(5)
    kpi_card(i1, "Total Exits", f"{infant['total_exits']:,}")
    kpi_card(i2, "Tier 1 (≤7 days)", f"{infant['tier1_7d']:,}")
    kpi_card(i3, "Tier 2 (≤15 days: 8–15)", f"{infant['tier2_15d']:,}")
    kpi_card(i4, "Tier 3 (≤30 days: 16–30)", f"{infant['tier3_30d']:,}")
    kpi_card(i5, "Tier 4 (>30 days)", f"{infant['tier4_gt30d']:,}")
