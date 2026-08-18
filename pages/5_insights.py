"""Insights — auto-generated narrative callouts for the selected period.

Every number here is derived from the same filtered `df` and period selection
the other pages use (metrics.py aggregations, no separate data path). The page
leads with a plain-language executive-summary paragraph (the "read this first"
story), then breaks the same numbers out into individual cards below for anyone
who wants the supporting detail.
"""
import pandas as pd
import streamlit as st

import metrics as m
from ui_helpers import exec_summary_banner, insight_card, require_ctx, section_title

ctx = require_ctx()
df = ctx["df"]
period_label = ctx["period_label"]
sel_period_bucket = ctx["sel_period_bucket"]
period_buckets = [b for _, b in sel_period_bucket]
to_bucket = period_buckets[-1]

st.markdown(f"#### 💡 Key Insights — {period_label}")
st.caption("Auto-generated from the current Category/Period/Filters selection above.")
st.write("")

trend_sorted = ctx["trend"].reset_index(drop=True)
_idx = trend_sorted.index[trend_sorted["HR_Month"] == to_bucket].tolist()
cur_idx = _idx[0] if _idx else None
has_prev = cur_idx is not None and cur_idx > 0
prev_bucket = trend_sorted.loc[cur_idx - 1, "HR_Month"] if has_prev else None
prev_label = prev_bucket.strftime("%b %Y") if has_prev else None
# Full month names read as a proper written report ("July 2026") — used only in the
# executive-summary narrative below; every other label in the app keeps the compact
# "Jul 2026" form, which is what card titles/chart axes are sized for.
full_period_label = to_bucket.strftime("%B %Y")
full_prev_label = prev_bucket.strftime("%B %Y") if has_prev else None

period_exits_df = df[df["Exit_HR_Month"].isin(period_buckets)]

# =====================================================================================
# 1. Compute every metric first (no rendering yet) — the executive summary and the
#    detail cards below both read from these same variables, so the narrative can
#    never drift out of sync with the numbers underneath it.
# =====================================================================================

# ---------- Attrition this period, vs prior period ----------
cur_att = ctx["selected_attrition"]
prev_att = trend_sorted.loc[cur_idx - 1, "Attrition_%"] if has_prev else float("nan")

# ---------- Net headcount change ----------
net = ctx["selected_hires"] - ctx["selected_exits"]

# ---------- Top attrition reason ----------
top_reasons = m.attrition_reason_trend(df, sel_period_bucket, top_n=1)
has_top_reason = not top_reasons.empty and bool(ctx["selected_exits"])
if has_top_reason:
    reason_totals = top_reasons.groupby("Reason")["Count"].sum().sort_values(ascending=False)
    top_reason, top_reason_count = reason_totals.index[0], int(reason_totals.iloc[0])
    top_reason_share = top_reason_count / ctx["selected_exits"] * 100

# ---------- Zone attrition hotspot ----------
exits_by_zone = period_exits_df.groupby("Zone").size()
active_by_zone = df[df[m.STATUS_COL] == "Active"].groupby("Zone").size()
zone_cmp = pd.DataFrame({"exits": exits_by_zone, "active": active_by_zone}).dropna()
zone_cmp = zone_cmp[zone_cmp["active"] > 0]
has_hotspot = not zone_cmp.empty
if has_hotspot:
    zone_cmp["rate"] = zone_cmp["exits"] / zone_cmp["active"] * 100
    hot_zone = zone_cmp["rate"].idxmax()
    hot_exits = int(zone_cmp.loc[hot_zone, "exits"])

# ---------- Infant attrition share ----------
infant_period = m.infant_attrition_summary(period_exits_df)
infant_30d = infant_period["tier1_7d"] + infant_period["tier2_15d"] + infant_period["tier3_30d"]
has_infant = bool(infant_period["total_exits"])
if has_infant:
    infant_share = infant_30d / infant_period["total_exits"] * 100

# ---------- Tenure risk pool (active workforce under 6 months) ----------
tenure_dist = m.tenure_bucket_trend(df, [(period_label, ctx["win_end"])])
total_active = int(tenure_dist["Count"].sum())
under6 = int(tenure_dist[tenure_dist["Tenure Bucket"].isin(["0–3 Months", "3–6 Months"])]["Count"].sum())
has_tenure_risk = bool(total_active)
if has_tenure_risk:
    tenure_risk_pct = under6 / total_active * 100

# ---------- Hiring mix (replacement share) ----------
hire_split = m.hire_type_trend(df, sel_period_bucket)
hire_totals = hire_split.groupby("New / Replacement / Rejoining")["Count"].sum()
hires_total = int(hire_totals.sum())
has_hiring_mix = bool(hires_total)
if has_hiring_mix:
    replacement = int(hire_totals.get("Replacement", 0))
    repl_share = replacement / hires_total * 100

# ---------- Vertical contribution (biggest mover, previous vs current share) ----------
has_vertical_mover = False
if has_prev:
    periods = [(prev_label, ctx["window_fn"](prev_bucket)[1]), (period_label, ctx["win_end"])]
    vert = m.business_vertical_trend(df, periods, top_n=8)
    vert_pivot = vert.pivot_table(index="BusinessVertical", columns="Month", values="Count", fill_value=0)
    vert_cur_total = ctx["selected_closing_hc"]
    vert_prev_total = int(trend_sorted.loc[cur_idx - 1, "Closing_HC"])
    has_vertical_mover = (
        period_label in vert_pivot.columns and prev_label in vert_pivot.columns
        and not vert_pivot.empty and vert_cur_total and vert_prev_total
    )
    if has_vertical_mover:
        vert_delta = vert_pivot[period_label] - vert_pivot[prev_label]
        top_vert = vert_delta.abs().idxmax()
        top_vert_delta = int(vert_delta[top_vert])
        vert_cur_count = int(vert_pivot.loc[top_vert, period_label])
        vert_prev_count = int(vert_pivot.loc[top_vert, prev_label])
        vert_cur_pct = vert_cur_count / vert_cur_total * 100
        vert_prev_pct = vert_prev_count / vert_prev_total * 100

# =====================================================================================
# 2. Executive summary — two short paragraphs: headcount/attrition, then exit detail.
# =====================================================================================
exits, hires, closing = ctx["selected_exits"], ctx["selected_hires"], ctx["selected_closing_hc"]

# ---------- Paragraph 1: headcount movement + attrition rate ----------
para1 = []

exits_clause = "no exits" if exits == 0 else f"{exits:,} exit{'s' if exits != 1 else ''}"
joiners_clause = "no new joiners" if hires == 0 else f"{hires:,} new joiner{'s' if hires != 1 else ''}"
if net > 0:
    net_clause = f"resulting in a net addition of {net:,} employee{'s' if net != 1 else ''}"
elif net < 0:
    net_clause = f"resulting in a net reduction of {abs(net):,} employee{'s' if abs(net) != 1 else ''}"
else:
    net_clause = "leaving headcount unchanged"
para1.append(
    f"The closing headcount stood at <strong>{closing:,}</strong> in {full_period_label}, with "
    f"{exits_clause} and {joiners_clause}, {net_clause}."
)

if pd.notna(cur_att):
    if pd.notna(prev_att):
        diff = cur_att - prev_att
        if abs(diff) < 0.3:
            para1.append(
                f"Overall attrition was <strong>{cur_att:.1f}%</strong>, roughly in line with "
                f"{prev_att:.1f}% in {full_prev_label}."
            )
        else:
            direction = "improvement" if diff < 0 else "increase"
            # "Significant" by absolute point move OR by relative move — 1.9% -> 0.3%
            # is only 1.6 points but an 84% relative drop, and reads as significant.
            relative_move = abs(diff) / prev_att if prev_att else float("inf")
            magnitude = "significant" if abs(diff) >= 2 or relative_move >= 0.3 else "slight"
            para1.append(
                f"Overall attrition was <strong>{cur_att:.1f}%</strong>, showing a {magnitude} {direction} "
                f"from {prev_att:.1f}% in {full_prev_label}."
            )
    else:
        para1.append(f"Overall attrition was <strong>{cur_att:.1f}%</strong> this period.")

# ---------- Paragraph 2: exit detail — reason, zone, early-tenure share ----------
para2 = []

if has_top_reason:
    if exits == 1:
        zone_clause = f", with the exit occurring in the <strong>{hot_zone}</strong> Zone" if has_hotspot else ""
        para2.append(f"The month recorded 1 exit due to <strong>{top_reason}</strong>{zone_clause}.")
    else:
        para2.append(
            f"The month recorded <strong>{exits:,}</strong> exits, most commonly due to "
            f"<strong>{top_reason}</strong> ({top_reason_share:.0f}% of exits)."
        )
        if has_hotspot:
            para2.append(f"The <strong>{hot_zone}</strong> Zone saw the most exits ({hot_exits:,}).")
elif exits:
    para2.append(f"The month recorded <strong>{exits:,}</strong> exits this period.")

if has_infant:
    if infant_share == 0:
        para2.append("There were no exits within the first 30 days of joining during the period.")
    else:
        para2.append(
            f"<strong>{infant_share:.0f}%</strong> of this period's exits occurred within the first "
            "30 days of joining."
        )

if not para2:
    para2.append("No exits were recorded this period.")

exec_summary_banner(period_label, [para1, para2])

# =====================================================================================
# 3. Supporting detail — the same numbers as individual, scannable cards.
# =====================================================================================
section_title("📌 Supporting detail")

r1c1, r1c2 = st.columns(2)
r2c1, r2c2 = st.columns(2)
r3c1, r3c2 = st.columns(2)
r4c1, r4c2 = st.columns(2)

if pd.notna(cur_att):
    insight_card(
        r1c1, "📉", f"{cur_att:.1f}% attrition this period",
        f"Exits ÷ average active headcount for {period_label}.",
        "#eb6834",
    )
else:
    insight_card(
        r1c1, "📉", "Attrition rate unavailable",
        "No exits/active headcount data for this period+filter combination.",
        "#898781",
    )

accent = "#1baf7a" if net > 0 else "#d03b3b" if net < 0 else "#898781"
insight_card(
    r1c2, "⚖️", f"Headcount net {net:+,} this period",
    f"{ctx['selected_hires']:,} hires vs {ctx['selected_exits']:,} exits — "
    f"closing headcount {ctx['selected_closing_hc']:,}.",
    accent,
)

if has_top_reason:
    insight_card(
        r2c1, "🔍", f"'{top_reason}' leads exits this period",
        f"{top_reason_count:,} of {ctx['selected_exits']:,} exits ({top_reason_share:.0f}%) were for this reason.",
        "#eb6834",
    )
else:
    insight_card(r2c1, "🔍", "No exits this period", "Nothing to attribute a leading reason to.", "#898781")

if has_hotspot:
    insight_card(
        r2c2, "🌡️", f"{hot_zone} is the attrition hotspot",
        f"{hot_exits:,} exits this period against current active headcount.",
        "#d03b3b",
    )
else:
    insight_card(r2c2, "🌡️", "No zone-level exit data", "Not enough data this period to rank zones.", "#898781")

if has_infant:
    insight_card(
        r3c1, "🚪", f"{infant_share:.0f}% of exits are within 30 days",
        f"{infant_30d:,} of {infant_period['total_exits']:,} exits this period happened inside the first "
        f"month (Tier 1: {infant_period['tier1_7d']}, Tier 2: {infant_period['tier2_15d']}, "
        f"Tier 3: {infant_period['tier3_30d']}).",
        "#fab219" if infant_share < 50 else "#d03b3b",
    )
else:
    insight_card(r3c1, "🚪", "No exits this period", "No infant-attrition tiers to report.", "#898781")

if has_tenure_risk:
    insight_card(
        r3c2, "⏳", f"{tenure_risk_pct:.0f}% of active staff have <6 months tenure",
        f"{under6:,} of {total_active:,} active as of {ctx['win_end'].strftime('%d %b %Y')} joined within "
        "the last 6 months — this pool carries the highest infant-attrition risk.",
        "#eda100",
    )
else:
    insight_card(r3c2, "⏳", "No active headcount", "Nothing to assess tenure risk on.", "#898781")

if has_hiring_mix:
    insight_card(
        r4c1, "🔁", f"{repl_share:.0f}% of hires are Replacements",
        f"{replacement:,} of {hires_total:,} hires this period were Replacements rather than net-new "
        "or rejoining headcount.",
        "#4a3aa7",
    )
else:
    insight_card(r4c1, "🔁", "No hires this period", "Nothing to assess hire-type mix on.", "#898781")

if has_vertical_mover:
    insight_card(
        r4c2, "🏢", f"{top_vert}: {vert_cur_pct:.1f}% of active headcount",
        f"{vert_cur_count:,} active ({vert_cur_pct:.1f}% of {vert_cur_total:,}) this period vs {vert_prev_count:,} "
        f"({vert_prev_pct:.1f}% of {vert_prev_total:,}) in {prev_label} — "
        f"{'grew' if top_vert_delta > 0 else 'shrunk' if top_vert_delta < 0 else 'held flat'} by {abs(top_vert_delta):,}.",
        "#1baf7a" if top_vert_delta > 0 else "#d03b3b" if top_vert_delta < 0 else "#898781",
    )
elif has_prev:
    insight_card(r4c2, "🏢", "Not enough data", "Can't compare verticals across periods yet.", "#898781")
else:
    insight_card(r4c2, "🏢", "No prior period", "Select a later month to see vertical contribution.", "#898781")
