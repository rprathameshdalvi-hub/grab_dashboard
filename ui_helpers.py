"""Shared chart/KPI styling helpers and constants, used by app.py (the entry point /
shared filter bar) and every page under pages/. Keeping these in one place means every
page renders with the same look without re-declaring the palette or CSS classes."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from data_loader import ZONE_ORDER

# ---------- Brand palette (extracted from the logo) ----------
# Structural/UI roles only (banner, KPI-card accents, section headers, buttons/active
# states) — the categorical PALETTE below is a separate, chart-specific system and is
# deliberately not built from these same five colors (a chart with 5-8 categories
# needs more distinguishable hues than a brand kit provides).
BRAND_NAVY = "#0A3B6B"      # primary / headers
BRAND_BLUE = "#1E5AA8"      # secondary
BRAND_GOLD = "#F6C500"      # accent — buttons, active states, highlights
BRAND_ORANGE = "#E06A2E"    # warning indicators only
BRAND_RED = "#C0392B"       # attrition / negative

# ---------- Validated palette (see dataviz skill: references/palette.md) ----------
PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
STATUS_COLORS = {"Active": "#0ca30c", "On Notice": "#fab219", "Inactive": "#898781"}
ZONE_COLORS = {zone: PALETTE[i % len(PALETTE)] for i, zone in enumerate(ZONE_ORDER)}
HIRE_TYPE_COLORS = {"New": PALETTE[0], "Replacement": PALETTE[1], "Rejoining": PALETTE[2]}
# Operations dashboard's 4 Workforce Categories (see ops_mapping.WORKFORCE_CATEGORY_ORDER,
# not imported here to avoid coupling ui_helpers to the Operations-specific module).
OPS_CATEGORY_COLORS = {
    "Supervisor": PALETTE[0], "Telecaller": PALETTE[1],
    "Area Manager": PALETTE[2], "Backend": PALETTE[3],
}
# Same green/red used by the Hires/Exits KPI tiles on Overview — keep the gain/loss
# color identity consistent wherever hires and exits appear side by side.
HIRE_EXIT_COLORS = {"Hires": "#1baf7a", "Exits": "#d03b3b"}
# Learning & Development (rider training) — same good/bad green/red identity as above.
TRAINING_STATUS_COLORS = {"Completed": "#1baf7a", "Not Started": "#d03b3b"}
CHART_TEMPLATE = "plotly_white"

PAGE_BG = "#F4F6F8"
SURFACE = "#ffffff"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
GRIDLINE = "#e1e0d9"
AXIS_LINE = "#c3c2b7"
PLOTLY_CONFIG = {"displayModeBar": False}

PAGE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Roboto:wght@700&display=swap');

.block-container { padding-top: 2.2rem; padding-bottom: 2rem; }

.app-title {
    font-family: 'Roboto', sans-serif;
    font-weight: 700;
    font-size: 2.1rem;
    text-transform: uppercase;
    letter-spacing: 0.02em;
    color: #0A3B6B;
}
#MainMenu, footer { visibility: hidden; }

/* Light-gray page canvas; white content surfaces (KPI cards, chart containers,
   insight cards, tables) float on top of it via their own background + shadow. */
[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {
    background: #F4F6F8;
}

/* Universal alignment: every KPI-card row stretches to the tallest card in it,
   so values line up on the same baseline even when labels/captions wrap differently. */
div[data-testid="stHorizontalBlock"] { align-items: stretch; }
div[data-testid="stHorizontalBlock"] > div[data-testid="column"] { display: flex; }
div[data-testid="column"] > div { width: 100%; }
div[data-testid="column"] div[data-testid="stVerticalBlock"] { height: 100%; }
div[data-testid="column"] div[data-testid="stMarkdownContainer"] { height: 100%; }

/* Default KPI card: white, soft drop shadow, no border — color is reserved for the
   rare highlight/warning card (see kpi_card() in ui_helpers.py), so a plain card
   here means "just a number," not "ignore me." */
.kpi-card {
    background: #ffffff;
    border-radius: 12px;
    padding: 16px 18px;
    box-shadow: 0 2px 10px rgba(11,11,11,0.08);
    min-height: 108px;
    height: 100%;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.kpi-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 22px rgba(11,11,11,0.12);
}
.kpi-label {
    font-size: 0.72rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.05em; color: #5a6472; text-align: left;
}
.kpi-value { font-size: 1.75rem; font-weight: 700; color: #0b0b0b; margin-top: 3px; text-align: left; }
.kpi-sub { font-size: 0.72rem; color: #8b93a1; margin-top: 6px; text-align: left; }

.mtd-band {
    background: linear-gradient(90deg, #fdf3d7, #fefaec);
    border: 1px solid #f0dd9e; border-left: 5px solid #F6C500; border-radius: 8px;
    padding: 10px 18px; margin: 14px 0 14px 0;
    font-size: 0.78rem; font-weight: 600; color: #6b551a; letter-spacing: 0.02em;
}

.section-title {
    font-size: 1.05rem; font-weight: 700; color: #0b0b0b;
    margin: 4px 0 12px 0; padding-left: 10px;
    border-left: 4px solid #0A3B6B;
}

div[data-testid="stVerticalBlockBorderWrapper"] {
    background: #ffffff;
    border-radius: 14px !important;
    box-shadow: 0 2px 10px rgba(11,11,11,0.08);
}

/* Primary buttons (st.button(type="primary")), e.g. "Refresh Now" — gold fill,
   dark text for contrast against it (white-on-gold fails contrast). */
button[kind="primary"], button[data-testid="stBaseButton-primary"] {
    background-color: #F6C500 !important;
    border-color: #F6C500 !important;
    color: #0A3B6B !important;
}
button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {
    background-color: #ddad00 !important;
    border-color: #ddad00 !important;
    color: #0A3B6B !important;
}

/* Active top-nav tab — gold underline, matches "gold = active state" everywhere else. */
a[data-testid="stTopNavLink"][aria-current="page"] {
    border-bottom: 3px solid #F6C500 !important;
}

/* Make the filters-panel expander's toggle unmistakably clickable */
div[data-testid="stExpander"] summary {
    background: linear-gradient(90deg, #eaf1fb, #f7fbff);
    border: 1px solid rgba(10,59,107,0.3);
    border-radius: 10px;
    padding: 12px 16px !important;
}
div[data-testid="stExpander"] summary:hover {
    background: linear-gradient(90deg, #dde9fa, #eef6ff);
    border-color: rgba(10,59,107,0.5);
}
div[data-testid="stExpander"] summary p {
    font-weight: 700 !important;
    font-size: 1rem !important;
    color: #0A3B6B !important;
}
div[data-testid="stExpander"] summary svg {
    width: 26px !important;
    height: 26px !important;
    color: #0A3B6B !important;
}

/* Top page-navigation bar (st.navigation position="top") — align it with the rest
   of the header instead of the default full-bleed strip. */
div[data-testid="stNavigation"] {
    padding-top: 4px;
    margin-bottom: 6px;
}

.insight-card {
    background: #ffffff;
    border: 1px solid rgba(11,11,11,0.06);
    border-left: 5px solid #0A3B6B;
    border-radius: 12px;
    padding: 16px 20px;
    box-shadow: 0 1px 3px rgba(11,11,11,0.06);
    height: 100%;
    box-sizing: border-box;
}
.insight-card .insight-icon { font-size: 1.25rem; line-height: 1; }
.insight-card .insight-headline {
    font-size: 1.02rem; font-weight: 700; color: #0b0b0b; margin: 8px 0 5px 0; line-height: 1.3;
}
.insight-card .insight-body { font-size: 0.83rem; color: #52514e; line-height: 1.5; }

.exec-summary {
    background: linear-gradient(135deg, #0A3B6B, #1E5AA8);
    border-radius: 14px;
    padding: 22px 26px;
    margin-bottom: 20px;
    box-shadow: 0 4px 16px rgba(10,59,107,0.22);
}
.exec-summary .exec-summary-label {
    font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.08em; color: #a9c8ef; margin-bottom: 10px;
}
.exec-summary .exec-summary-text {
    font-size: 1.02rem; color: #ffffff; line-height: 1.7;
}
.exec-summary .exec-summary-text strong { color: #F6C500; font-weight: 700; }
.exec-summary .exec-summary-para { margin: 0 0 12px 0; }
.exec-summary .exec-summary-para:last-child { margin-bottom: 0; }
</style>
"""


def kpi_card(col, label: str, value: str, sub: str = "", highlight: bool = False, warning: bool = False) -> None:
    """White card, soft drop shadow, black bold value, gray caption — the default for
    the vast majority of KPI cards. Color is scarce on purpose:

    - `highlight=True` — the single highest-priority KPI on the page (e.g. Attrition
      Rate). Gold left border + gold value, meant to draw the eye first. Use on at
      most one card per row.
    - `warning=True` — a genuine warning-threshold indicator (e.g. On Notice count,
      a rate that's crossed into risk territory). Orange left border; the value
      stays black — only the highlight card gets a colored number.

    A plain call (neither flag) is a plain white card. Don't pass a one-off hex
    color here — if a new card needs color, it needs one of these two categories,
    or the categories need revisiting, not a third ad hoc accent."""
    if highlight:
        border = "border-left:4px solid #F6C500;"
        value_style = "color:#F6C500;"
    elif warning:
        border = "border-left:4px solid #E06A2E;"
        value_style = ""
    else:
        border = ""
        value_style = ""
    sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
    html = (
        f'<div class="kpi-card" style="{border}">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value" style="{value_style}">{value}</div>'
        f'{sub_html}'
        f'</div>'
    )
    col.markdown(html, unsafe_allow_html=True)


def hr_window(bucket: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First/last calendar date covered by an HR-month bucket (25th prev -> 24th current)."""
    start = (bucket - pd.DateOffset(months=1)).replace(day=25)
    end = bucket.replace(day=24)
    return start, end


def calendar_window(bucket: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First/last calendar date covered by a plain calendar-month bucket (1st -> end of month)."""
    return bucket, bucket + pd.offsets.MonthEnd(0)


def section_title(text: str) -> None:
    st.markdown(f'<div class="section-title">{text}</div>', unsafe_allow_html=True)


def blank_zero(series: pd.Series) -> pd.Series:
    """Value labels with zeros blanked out so charts don't clutter with '0' text."""
    return series.where(series != 0, "")


def style_fig(fig, height: int = 340, gridlines: bool = True):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=INK_PRIMARY, size=13),
        plot_bgcolor=SURFACE,
        paper_bgcolor=SURFACE,
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS_LINE, tickfont=dict(color=INK_SECONDARY))
    fig.update_yaxes(showgrid=gridlines, gridcolor=GRIDLINE, zeroline=False, tickfont=dict(color=INK_SECONDARY))
    return fig


def require_ctx() -> dict:
    """Fetch the shared context app.py computes before routing to a page. If a page
    loads without it — e.g. a browser tab reconnecting to a freshly restarted server
    while parked on a non-default page — send it back through app.py to rebuild it,
    rather than crashing with a KeyError."""
    if "ctx" not in st.session_state:
        st.switch_page("app.py")
        st.stop()
    return st.session_state["ctx"]


def ops_require_ctx() -> dict:
    """Same pattern as require_ctx(), for the Operations dashboard's own context key
    (kept separate from "ctx" so switching modes never mixes up HR and Operations
    filter state)."""
    if "ops_ctx" not in st.session_state:
        st.switch_page("app.py")
        st.stop()
    return st.session_state["ops_ctx"]


def full_table_height(df: pd.DataFrame, row_px: int = 35, header_px: int = 38, pad_px: int = 3) -> int:
    """Height (px) that fits every row of `df` in st.dataframe with no inner scrollbar."""
    return header_px + row_px * max(len(df), 1) + pad_px


def append_total_row(df: pd.DataFrame, label_col: str, label: str = "TOTAL") -> pd.DataFrame:
    """Appends a grand-total row summing every numeric column, for the plain
    st.dataframe tables that don't already go through styled_pivot_html (which bakes
    its own grand-total row in). Note: st.dataframe's built-in column-header sort is
    client-side and would move this row out of last place — it's meant for tables
    presented in a fixed rank order, not ones a viewer re-sorts by clicking headers."""
    if df.empty:
        return df
    numeric_cols = df.select_dtypes(include="number").columns
    total_row = pd.DataFrame([{**{c: df[c].sum() for c in numeric_cols}, label_col: label}])[df.columns]
    return pd.concat([df, total_row], ignore_index=True)


def styled_pivot_html(
    pivot: pd.DataFrame,
    label_col: str,
    total_col: str = "Grand Total",
    show_pct_row: bool = True,
    header_bg: str = "#0A3B6B",
) -> str:
    """Render a `label_col` x Zone-style pivot (with a Grand Total column already
    present) as a standalone HTML table: navy header, a navy Grand Total row (column
    sums), and — when `show_pct_row` — a trailing '% of Total' row showing each
    column's share of the overall grand total. Matches the source workbook's pivot
    table styling so exports/screenshots line up with what stakeholders already see."""
    value_cols = [c for c in pivot.columns if c != label_col]
    col_totals = pivot[value_cols].sum()
    grand_total = col_totals[total_col]

    head_cells = "".join(
        f'<th style="padding:11px 14px;text-align:{"left" if c == label_col else "center"};'
        f'color:#ffffff;font-weight:700;white-space:nowrap;">{c}</th>'
        for c in pivot.columns
    )

    body_rows = ""
    for _, row in pivot.iterrows():
        cells = f'<td style="padding:9px 14px;text-align:left;">{row[label_col]}</td>'
        cells += "".join(
            f'<td style="padding:9px 14px;text-align:center;">{int(row[c])}</td>' for c in value_cols
        )
        body_rows += f'<tr style="border-bottom:1px solid #e1e0d9;">{cells}</tr>'

    total_cells = f'<td style="padding:10px 14px;text-align:left;color:#fff;font-weight:700;">{total_col}</td>'
    total_cells += "".join(
        f'<td style="padding:10px 14px;text-align:center;color:#fff;font-weight:700;">{int(col_totals[c])}</td>'
        for c in value_cols
    )
    total_row_html = f'<tr style="background:{header_bg};">{total_cells}</tr>'

    pct_row_html = ""
    if show_pct_row and grand_total:
        pct_cells = (
            '<td style="padding:9px 14px;text-align:left;font-style:italic;font-weight:600;">% of Total</td>'
        )
        pct_cells += "".join(
            f'<td style="padding:9px 14px;text-align:center;font-style:italic;font-weight:600;">'
            f'{col_totals[c] / grand_total * 100:.1f}%</td>'
            for c in value_cols
        )
        pct_row_html = f'<tr style="background:#eef3f8;">{pct_cells}</tr>'

    return f"""
    <div style="overflow-x:auto;border-radius:10px;border:1px solid #e1e0d9;">
    <table style="width:100%;border-collapse:collapse;font-size:0.88rem;">
      <thead><tr style="background:{header_bg};">{head_cells}</tr></thead>
      <tbody>{body_rows}{total_row_html}{pct_row_html}</tbody>
    </table>
    </div>
    """


def exec_summary_banner(label: str, paragraphs: list[list[str]]) -> None:
    """Plain-language paragraphs — the 'read this first' narrative that sits above
    the detail cards on the Insights page, aimed at a reader who wants the story in
    one pass rather than a stack of separate metric call-outs to piece together.
    Each inner list is one paragraph (its sentences are joined with a space); empty
    paragraphs are skipped."""
    paras_html = "".join(f'<p class="exec-summary-para">{" ".join(p)}</p>' for p in paragraphs if p)
    html = (
        '<div class="exec-summary">'
        f'<div class="exec-summary-label">📋 Executive Summary — {label}</div>'
        f'<div class="exec-summary-text">{paras_html}</div>'
        '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def insight_card(col, icon: str, headline: str, body: str, accent: str = "#0A3B6B") -> None:
    html = (
        f'<div class="insight-card" style="border-left-color:{accent};">'
        f'<div class="insight-icon">{icon}</div>'
        f'<div class="insight-headline">{headline}</div>'
        f'<div class="insight-body">{body}</div>'
        f'</div>'
    )
    col.markdown(html, unsafe_allow_html=True)
