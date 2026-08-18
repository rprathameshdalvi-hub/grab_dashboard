"""Workforce Intelligence Dashboard — Streamlit app.

Recreates the 12 pivot blocks from the source Excel workbook's Pivot_Data
sheet, computed live from Master_Data so it never goes stale or inherits a
broken cached formula.

This entry script holds everything shared across pages — data loading, the
Category/Period/Filters bar, and the derived KPI/trend numbers — and stores
the result in st.session_state for pages/*.py to read. It re-runs in full on
every page navigation (that's how Streamlit's multipage model works), so the
filter bar and its selections stay put no matter which page you're on.

Learning & Development is the one exception: it reads a separate workbook with
its own schema (riders, not the HR employee roster) and manages its own
filters entirely within pages/6_learning_development.py, so the Freelancer-HRIS
Category/Period/Filters bar below is skipped while that page is active.

Run with: streamlit run app.py
"""
import base64
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

import auth
import metrics as m
import ops_mapping
import ops_metrics as om
from data_loader import (
    DEFAULT_SOURCE_PATH,
    STATUS_ORDER,
    calendar_month,
    hr_month,
    load_master_data,
    snapshot_as_of,
)
from ui_helpers import PAGE_CSS, calendar_window, hr_window

LOGO_PATH = Path(__file__).parent / "assets" / "grab_logo.png"

st.set_page_config(
    page_title="Workforce Intelligence Dashboard", layout="wide",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "📊",
    initial_sidebar_state="collapsed",
)
st.markdown(PAGE_CSS, unsafe_allow_html=True)

_logo_b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii") if LOGO_PATH.exists() else None

# ---------- Dashboard picker (HR vs Operations) ----------
# Gates everything below it: nothing else in this script runs until a mode is chosen,
# so HR keeps 100% of its existing behavior (nothing downstream changed) and Operations
# gets its own, currently-placeholder, page set. "Switch Dashboard" just clears this and
# reruns — session_state for filters etc. is left alone, so flipping back to HR restores
# whatever was selected before.
st.session_state.setdefault("dashboard_mode", None)
st.session_state.setdefault("login_target", None)

if st.session_state["dashboard_mode"] is None:
    def _render_header() -> None:
        if _logo_b64:
            st.markdown(
                f"""
                <div style="display:flex;flex-direction:column;align-items:center;margin:48px 0 8px;">
                    <img src="data:image/png;base64,{_logo_b64}" width="150" />
                    <div class="app-title" style="margin-top:14px;">Workforce Intelligence Dashboard</div>
                    <div style="color:#5c6672;font-size:1rem;margin-top:6px;">Select a dashboard to continue</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="app-title" style="text-align:center;margin:48px 0 8px;">'
                         'Workforce Intelligence Dashboard</div>', unsafe_allow_html=True)

    def _render_picker() -> None:
        _render_header()
        _MODE_CARDS = [
            ("HR", "🧑‍💼", "HR Dashboard", "One Dashboard. Complete Workforce Intelligence."),
            ("Operations", "⚙️", "Operations Dashboard", "Workforce Intelligence. Operational Excellence."),
        ]
        _card_cols = st.columns(2)
        for col, (mode_value, icon, title, description) in zip(_card_cols, _MODE_CARDS):
            with col:
                with st.container(border=True):
                    st.markdown(
                        f"""
                        <div style="text-align:center;padding:20px 12px 6px;">
                            <div style="font-size:2.6rem;">{icon}</div>
                            <div style="font-size:1.3rem;font-weight:700;color:#0A3B6B;margin-top:8px;">{title}</div>
                            <div style="color:#5c6672;font-size:0.9rem;margin-top:10px;min-height:44px;">
                                {description}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    if st.button(f"Enter {title} →", key=f"enter_{mode_value}", width="stretch", type="primary"):
                        st.session_state["login_target"] = mode_value
                        st.rerun()

    def _render_login() -> None:
        _render_header()
        mode_value = st.session_state["login_target"]
        title = "HR Dashboard" if mode_value == "HR" else "Operations Dashboard"
        _, mid, _ = st.columns([1, 1.2, 1])
        with mid:
            with st.container(border=True):
                st.markdown(
                    f'<div style="text-align:center;font-size:1.2rem;font-weight:700;color:#0A3B6B;'
                    f'margin-bottom:14px;">🔒 Sign in to {title}</div>',
                    unsafe_allow_html=True,
                )
                with st.form(f"login_form_{mode_value}"):
                    email = st.text_input("Email")
                    password = st.text_input("Password", type="password")
                    submitted = st.form_submit_button("Log In", width="stretch", type="primary")
                if submitted:
                    if auth.verify(mode_value, email, password):
                        st.session_state["dashboard_mode"] = mode_value
                        st.session_state["login_target"] = None
                        st.rerun()
                    else:
                        st.error("Invalid email or password.")
                if st.button("← Back", key=f"login_back_{mode_value}", width="stretch"):
                    st.session_state["login_target"] = None
                    st.rerun()

    def _render_landing() -> None:
        if st.session_state["login_target"] is None:
            _render_picker()
        else:
            _render_login()

    # A real st.navigation() call, even for this single pseudo-page, is required here —
    # not just cosmetic. Streamlit falls back to its own automatic sidebar-based page nav
    # (built from every file under pages/, filenames as labels) on any run that never calls
    # st.navigation() itself, since it has no other way to know navigation is being managed
    # manually. Without this, the landing screen leaked a raw sidebar listing every HR and
    # Operations page by filename. A single-page st.navigation() also renders no visible top
    # nav strip (confirmed via screenshot when Operations was a single placeholder page),
    # so this doesn't add any visible chrome to the landing screen.
    st.navigation([st.Page(_render_landing, title="Select Dashboard")], position="top").run()
    st.stop()

dashboard_mode = st.session_state["dashboard_mode"]

# ---------- Brand header (shown on every page, above the Category selector) ----------
# Title on the left, logo + Switch-Dashboard control on the right, in one flex row.
# Deliberately not st.columns: the global KPI-card alignment CSS below (div[data-testid=
# "column"] { height/width: 100% }) applies to every st.columns() row in the app and would
# distort a plain st.image dropped into one. Embedding the logo as a base64 data URI inside
# a single markdown block sidesteps that CSS entirely.
_header_title = "Workforce Intelligence Dashboard" + (" · Operations" if dashboard_mode == "Operations" else "")
_logo_html = f'<img src="data:image/png;base64,{_logo_b64}" width="180" />' if _logo_b64 else ""
st.markdown(
    f"""
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">
        <div class="app-title">
            {_header_title}
        </div>
        {_logo_html}
    </div>
    """,
    unsafe_allow_html=True,
)
_switch_col = st.columns([6, 1])[1]
with _switch_col:
    # A plain <a> tag, not st.button + st.rerun(): st.navigation's position="top" nav
    # bar is path-routed (e.g. /demographics), and since the landing screen never calls
    # st.navigation() again, a script-only rerun leaves the frontend with nothing telling
    # it to drop the old page list — the stale HR tab strip stays stuck on screen above
    # the landing cards. A real browser navigation is required to reset it, which rules
    # out st.link_button too (it force-opens a new tab, no same-tab option) and a JS
    # redirect via st.iframe (its sandbox blocks top-level navigation — confirmed via a
    # browser console error, not a guess). A plain anchor rendered straight into the
    # main page's DOM has none of those restrictions. Session state naturally resets
    # since Streamlit doesn't persist it across a full page reload.
    st.markdown(
        '<a href="/" target="_self" style="display:block;text-align:center;'
        'text-decoration:none;background:#ffffff;color:#0A3B6B;font-weight:600;'
        'font-size:0.95rem;padding:0.45rem 0.75rem;border-radius:8px;'
        'border:1px solid rgba(10,59,107,0.35);">🔀 Switch Dashboard</a>',
        unsafe_allow_html=True,
    )

# ---------- Page navigation ----------
# Resolved up front (position="top" pins the tab strip to the page's top chrome
# regardless of call order) so we know which page is selected before deciding
# whether to render/compute the Freelancer-HRIS filter bar below.
if dashboard_mode == "HR":
    pages = [
        st.Page("pages/1_overview.py", title="Overview", icon=":material/dashboard:", default=True),
        st.Page("pages/5_insights.py", title="Insights", icon=":material/lightbulb:"),
        st.Page("pages/2_attrition.py", title="Attrition & Hiring Analysis", icon=":material/swap_vert:"),
        st.Page("pages/3_demographics.py", title="Demographics", icon=":material/public:"),
        st.Page("pages/4_tables.py", title="Detailed Analysis", icon=":material/table_chart:"),
        st.Page("pages/6_learning_development.py", title="Learning & Development", icon=":material/school:"),
    ]
else:
    pages = [
        st.Page("pages/8_ops_overview.py", title="Executive Overview", icon=":material/dashboard:", default=True),
        st.Page("pages/9_ops_category.py", title="Workforce Category", icon=":material/groups:"),
        st.Page("pages/10_ops_department.py", title="Department", icon=":material/apartment:"),
        st.Page("pages/11_ops_geography.py", title="Geographic View", icon=":material/public:"),
        st.Page("pages/12_ops_manager.py", title="Reporting Manager", icon=":material/supervisor_account:"),
        st.Page("pages/13_ops_employees.py", title="Employee Details", icon=":material/badge:"),
        st.Page("pages/6_learning_development.py", title="Learning & Development", icon=":material/school:"),
    ]
pg = st.navigation(pages, position="top")

# ---------- Shared workbook load (both HR and Operations read the same source file) ----------
AUTO_REFRESH_SECONDS = 30


@st.cache_data(show_spinner="Loading workbook...")
def _load(path: str, mtime: float) -> pd.DataFrame:
    # `mtime` must NOT be underscore-prefixed: a leading underscore tells
    # st.cache_data to exclude that argument from the cache key, which would
    # silently defeat the whole point of passing it (busting the cache when the
    # file changes on disk).
    return load_master_data(path)


source_path = DEFAULT_SOURCE_PATH
try:
    file_mtime = Path(source_path).stat().st_mtime
except FileNotFoundError:
    st.error(f"File not found: {source_path}")
    st.stop()

# Poll the workbook's modified time on a timer so an Excel save is picked up even if
# nobody's clicking anything — @st.fragment(run_every=...) reruns just this function on
# its own schedule; when it notices a newer mtime it triggers a full app rerun (default
# st.rerun() scope), which busts the _load cache below since file_mtime becomes its key.
st.session_state.setdefault("_last_seen_mtime", file_mtime)


@st.fragment(run_every=AUTO_REFRESH_SECONDS)
def _watch_for_source_updates() -> None:
    try:
        latest = Path(source_path).stat().st_mtime
    except FileNotFoundError:
        return
    if latest != st.session_state["_last_seen_mtime"]:
        st.session_state["_last_seen_mtime"] = latest
        st.rerun()
    st.caption(
        f"🟢 Live — auto-checks the workbook every {AUTO_REFRESH_SECONDS}s "
        f"· last checked {datetime.now().strftime('%H:%M:%S')}"
    )


refresh_col, status_col = st.columns([1, 4])
with refresh_col:
    # Bypasses the mtime check entirely (.clear() empties the cache outright) so it
    # always re-reads the file, even if Excel hasn't changed the mtime yet (e.g. the
    # save hasn't fully flushed) or you just want to be sure without waiting on the timer.
    if st.button("🔄 Refresh Now", width="stretch", type="primary"):
        _load.clear()
        try:
            st.session_state["_last_seen_mtime"] = Path(source_path).stat().st_mtime
        except FileNotFoundError:
            pass
        st.rerun()

with status_col:
    _watch_for_source_updates()

try:
    df_raw = _load(source_path, file_mtime)
except Exception as e:
    st.error(f"Failed to load workbook: {e}")
    st.stop()

as_of = snapshot_as_of(df_raw)

if dashboard_mode == "HR" and pg.title != "Learning & Development":
    # ---------- Category slicer (Freelancer / On Roll / Consultant) — always visible up top ----------
    # Multi-select: any combination, including all three (the old "All" radio option is just
    # "everything selected" here, with no separate sentinel value needed).
    CATEGORY_OPTIONS = ["Freelancer", "On Roll", "Consultant"]
    st.markdown("#### 🗂️ Select Category")
    # st.pills renders as a row of toggle-able buttons (visually close to the old radio
    # row) but, with selection_mode="multi", allows more than one to be active at once —
    # a plain st.radio can't do that (it's single-select by definition).
    _category_selection = st.pills(
        "Category", CATEGORY_OPTIONS, selection_mode="multi", default=CATEGORY_OPTIONS,
        label_visibility="collapsed",
    ) or []
    # Keep a stable, option-list-ordered view for labels/keys/logic below — st.pills
    # returns picks in click order, which would otherwise make labels like "On Roll +
    # Freelancer" vs "Freelancer + On Roll" depend on the order they happened to be clicked.
    emp_types = [c for c in CATEGORY_OPTIONS if c in _category_selection]
    if emp_types == CATEGORY_OPTIONS:
        category_label = "All Employment Types"
    elif emp_types:
        category_label = " + ".join(emp_types)
    else:
        category_label = "No Employment Type Selected"
    st.write("")

    if not emp_types:
        st.warning("No Category selected — every table/chart below will be empty. Pick at least one above.")

    # On Roll is bucketed by calendar month (1st-30th/31st); Freelancer/Consultant keep the
    # 25th-to-24th HR-month convention — matches per-row bucketing in data_loader.clean().
    # Only a pure On-Roll-only selection gets the calendar-month treatment; any mix (including
    # "all three") falls back to HR-month and gets the blending caveat below.
    bucket_fn = calendar_month if emp_types == ["On Roll"] else hr_month
    window_fn = calendar_window if emp_types == ["On Roll"] else hr_window
    if "On Roll" in emp_types and len(emp_types) > 1:
        st.caption(
            "ℹ️ This selection blends two different month-boundary conventions: On Roll rows bucket "
            "by plain calendar month, Freelancer/Consultant by the 25th–24th HR month. Someone joining "
            "on, say, the 27th can land in a different monthly bucket than an On Roll hire on the same "
            "date. Select On Roll alone for a boundary-consistent trend."
        )

    with st.expander("⚙️ Period & Filters  —  click to expand / collapse", expanded=False):
        st.markdown("**Select Period**")
        _current_bucket = bucket_fn(as_of)
        _min_hire_month = bucket_fn(df_raw["DOJ"].min()) if df_raw["DOJ"].notna().any() else pd.NaT
        all_months = (
            list(pd.date_range(_min_hire_month, _current_bucket, freq="MS"))
            if pd.notna(_min_hire_month) else [_current_bucket]
        )
        # Default to the latest *completed* month (the last bucket is always still in progress).
        _complete_months = all_months[:-1] if len(all_months) > 1 else all_months
        default_bucket = _complete_months[-1] if _complete_months else all_months[-1]
        _years = sorted({d.year for d in all_months})

        p1, p2 = st.columns(2)
        year = p1.selectbox("Year", _years, index=_years.index(default_bucket.year))
        months_in_year = [d for d in all_months if d.year == year]
        month_labels = [d.strftime("%B") for d in months_in_year]
        default_idx = (
            months_in_year.index(default_bucket) if default_bucket in months_in_year else len(months_in_year) - 1
        )
        month_label = p2.selectbox("Month", month_labels, index=default_idx)
        from_bucket = to_bucket = months_in_year[month_labels.index(month_label)]
        selected_buckets = [from_bucket]

        st.markdown("**Filters**")
        st.caption("Employment Type is controlled by the Category selector above.")
        f1, f2, f3, f4 = st.columns(4)
        zones = f1.multiselect("Zone", sorted(df_raw["Zone"].dropna().unique()))
        # Role options are scoped to the selected Category (so a Freelancer role never shows up
        # while only On Roll/Consultant is selected) — keying the widget on the category
        # combination forces Streamlit to reset the selection (rather than silently drop stale
        # picks) whenever that combination changes.
        _role_pool = df_raw[df_raw[m.EMP_TYPE_COL].isin(emp_types)] if emp_types else df_raw.iloc[0:0]
        roles = f2.multiselect(
            "Role (Final Role on Ground)",
            sorted(_role_pool[m.ROLE_COL].dropna().unique()),
            key=f"role_filter_{'_'.join(emp_types)}",
        )
        verticals = f3.multiselect("Business Vertical", sorted(df_raw["BusinessVertical"].dropna().unique()))
        statuses = f4.multiselect("Status", STATUS_ORDER)

        f5, f6, f7, f8 = st.columns(4)
        states = f5.multiselect("State", sorted(df_raw["State"].dropna().unique()))
        cities = f6.multiselect("City", sorted(df_raw["City"].dropna().unique()))
        metros = f7.multiselect("Metro / Non-Metro", sorted(df_raw["Metro or Non-Metro"].dropna().unique()))
        hire_types = f8.multiselect("Hire Type", sorted(df_raw["New / Replacement / Rejoining"].dropna().unique()))

        date_min, date_max = df_raw["DOJ"].min(), df_raw["DOJ"].max()
        date_range = None
        if pd.notna(date_min) and pd.notna(date_max):
            date_range = st.date_input("Joining date range", value=(date_min.date(), date_max.date()))

        df = df_raw.copy()
        if zones:
            df = df[df["Zone"].isin(zones)]
        # Unlike the other filters, an empty selection here means "show nothing" (the user
        # explicitly deselected every category), not "no filter" — so this one always applies,
        # never behind an `if emp_types:` guard.
        df = df[df[m.EMP_TYPE_COL].isin(emp_types)]
        if roles:
            df = df[df[m.ROLE_COL].isin(roles)]
        if verticals:
            df = df[df["BusinessVertical"].isin(verticals)]
        if statuses:
            df = df[df[m.STATUS_COL].isin(statuses)]
        if states:
            df = df[df["State"].isin(states)]
        if cities:
            df = df[df["City"].isin(cities)]
        if metros:
            df = df[df["Metro or Non-Metro"].isin(metros)]
        if hire_types:
            df = df[df["New / Replacement / Rejoining"].isin(hire_types)]
        if date_range and len(date_range) == 2:
            start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
            df = df[df["DOJ"].isna() | ((df["DOJ"] >= start) & (df["DOJ"] <= end))]

        st.caption(f"Data as of {as_of.strftime('%d %b %Y')} · {len(df):,} of {len(df_raw):,} records shown")

    # ---------- KPI data ----------
    kpi = m.kpi_summary(df)
    infant = m.infant_attrition_summary(df)
    trend = m.monthly_trend(df, as_of, bucket_fn=bucket_fn)

    win_start, win_end = window_fn(from_bucket)[0], window_fn(to_bucket)[1]
    period_label = (
        to_bucket.strftime("%b %Y") if from_bucket == to_bucket
        else f"{from_bucket.strftime('%b %Y')} → {to_bucket.strftime('%b %Y')}"
    )
    period_window = f"{win_start.strftime('%d-%b')} → {win_end.strftime('%d-%b-%Y')}"
    period_tag = " · in progress" if to_bucket == _current_bucket else ""

    # ---------- Selected period (one or more HR months), driving every chart below ----------
    month_order = [b.strftime("%b-%y") for b in selected_buckets]
    # "as of" snapshot points (closing date of each HR month) — for headcount composition charts
    sel_period_asof = [(b.strftime("%b-%y"), window_fn(b)[1]) for b in selected_buckets]
    # The HR-month buckets themselves — for hire/exit flow charts (Hire_HR_Month / Exit_HR_Month)
    sel_period_bucket = [(b.strftime("%b-%y"), b) for b in selected_buckets]
    facet_row_height = max(340, 260 * len(selected_buckets))

    sel_rows = trend[trend["HR_Month"].isin(selected_buckets)]
    last_row = trend[trend["HR_Month"] == to_bucket]
    if not sel_rows.empty:
        selected_hires = int(sel_rows["Hires"].sum())
        selected_exits = int(sel_rows["Exits"].sum())
        selected_closing_hc = int(last_row["Closing_HC"].iloc[0]) if not last_row.empty else 0
        _avg_active_mean = sel_rows["Avg_Active_HC"].mean()
        selected_attrition = (selected_exits / _avg_active_mean * 100) if _avg_active_mean else float("nan")
    else:
        selected_hires = selected_exits = selected_closing_hc = 0
        selected_attrition = float("nan")

    # Tenure of everyone still active as of the latest month's closing date in the selected range.
    tenure_mask = df["DOJ"].notna() & (df["DOJ"] <= win_end) & (df["LWD"].isna() | (df["LWD"] > win_end))
    avg_tenure_months = (
        ((win_end - df.loc[tenure_mask, "DOJ"]).dt.days / 30.44).mean() if tenure_mask.any() else float("nan")
    )

    # ---------- In-progress period band ----------
    current_bucket = bucket_fn(as_of)
    cur_start, cur_end = window_fn(current_bucket)
    day_of_period = (as_of - cur_start).days + 1
    days_in_period = (cur_end - cur_start).days + 1
    cur_row = trend[trend["HR_Month"] == current_bucket]
    mtd_hires = int(cur_row["Hires"].iloc[0]) if not cur_row.empty else 0
    mtd_exits = int(cur_row["Exits"].iloc[0]) if not cur_row.empty else 0
    mtd_attrition = cur_row["Attrition_%"].iloc[0] if not cur_row.empty else float("nan")
    mtd_net = mtd_hires - mtd_exits

    # ---------- Hand everything shared off to the pages ----------
    st.session_state["ctx"] = dict(
        df=df, df_raw=df_raw, as_of=as_of, category=emp_types, category_label=category_label,
        kpi=kpi, infant=infant, trend=trend,
        period_label=period_label, period_window=period_window, period_tag=period_tag,
        month_order=month_order, sel_period_asof=sel_period_asof, sel_period_bucket=sel_period_bucket,
        facet_row_height=facet_row_height,
        selected_hires=selected_hires, selected_exits=selected_exits,
        selected_closing_hc=selected_closing_hc, selected_attrition=selected_attrition,
        avg_tenure_months=avg_tenure_months, win_start=win_start, win_end=win_end,
        current_bucket=current_bucket, cur_start=cur_start, cur_end=cur_end,
        day_of_period=day_of_period, days_in_period=days_in_period,
        mtd_hires=mtd_hires, mtd_exits=mtd_exits, mtd_attrition=mtd_attrition, mtd_net=mtd_net,
        bucket_fn=bucket_fn, window_fn=window_fn,
    )

elif dashboard_mode == "Operations" and pg.title != "Learning & Development":
    # ---------- Workforce Category classification (headcount only — no attrition/cost/
    # performance; see ops_mapping.py for the exact-match rule and why it's exact, not a
    # loose substring match). Runs on the full population regardless of status, so Data
    # Quality below reflects the whole roster, not just whoever the filters currently show.
    df_classified = ops_mapping.add_workforce_category(df_raw, role_col=m.ROLE_COL)
    data_quality = om.data_quality_summary(df_classified)

    # Horizontal filter bar, not a sidebar (per the brief) — two rows of st.columns,
    # collapsed by default in an expander (matches the HR "Period & Filters" pattern)
    # so the filter bar doesn't permanently eat vertical space above every page.
    _current_bucket = hr_month(as_of)
    _min_month = hr_month(df_classified["DOJ"].min()) if df_classified["DOJ"].notna().any() else pd.NaT
    _all_months = (
        list(pd.date_range(_min_month, _current_bucket, freq="MS")) if pd.notna(_min_month) else [_current_bucket]
    )
    _complete_months = _all_months[:-1] if len(_all_months) > 1 else _all_months
    _default_bucket = _complete_months[-1] if _complete_months else _all_months[-1]
    _years = sorted({d.year for d in _all_months})

    with st.expander("🗂️ Operations Filters — click to expand / collapse", expanded=False):
        # Zone -> State -> City are interconnected: each option list is scoped to
        # whatever's already picked upstream, same pattern as the HR Role filter's
        # category scoping.
        row1 = st.columns(4)
        cat_sel = row1[0].multiselect(
            "Workforce Category", ops_mapping.WORKFORCE_CATEGORY_ORDER, key="ops_filter_category"
        )
        dept_sel = row1[1].multiselect(
            "Department", sorted(df_classified[om.DEPT_COL].dropna().unique()), key="ops_filter_department"
        )
        zone_sel = row1[2].multiselect(
            "Zone", sorted(df_classified[om.ZONE_COL].dropna().unique()), key="ops_filter_zone"
        )
        _state_pool = df_classified[df_classified[om.ZONE_COL].isin(zone_sel)] if zone_sel else df_classified
        state_sel = row1[3].multiselect(
            "State", sorted(_state_pool[om.STATE_COL].dropna().unique()), key="ops_filter_state"
        )

        row2 = st.columns(5)
        _city_pool = _state_pool[_state_pool[om.STATE_COL].isin(state_sel)] if state_sel else _state_pool
        city_sel = row2[0].multiselect(
            "City", sorted(_city_pool[om.CITY_COL].dropna().unique()), key="ops_filter_city"
        )
        rm_sel = row2[1].multiselect(
            "Reporting Manager", sorted(df_classified[om.RM_COL].dropna().unique()), key="ops_filter_rm"
        )
        year_sel = row2[2].selectbox(
            "Year", _years, index=_years.index(_default_bucket.year), key="ops_filter_year"
        )
        _months_in_year = [d for d in _all_months if d.year == year_sel]
        _month_labels = [d.strftime("%B") for d in _months_in_year]
        _default_idx = (
            _months_in_year.index(_default_bucket) if _default_bucket in _months_in_year else len(_months_in_year) - 1
        )
        month_label = row2[3].selectbox("Month", _month_labels, index=_default_idx, key="ops_filter_month")
        as_of_bucket = _months_in_year[_month_labels.index(month_label)]
        with row2[4]:
            st.markdown('<div style="height:1.85rem;"></div>', unsafe_allow_html=True)
            if st.button("↺ Reset Filters", key="ops_reset_filters", width="stretch"):
                for _k in ["ops_filter_category", "ops_filter_department", "ops_filter_zone", "ops_filter_state",
                           "ops_filter_city", "ops_filter_rm", "ops_filter_year", "ops_filter_month"]:
                    st.session_state.pop(_k, None)
                st.rerun()

    win_end = hr_window(as_of_bucket)[1]

    df_ops = df_classified.copy()
    if cat_sel:
        df_ops = df_ops[df_ops[ops_mapping.CATEGORY_COL].isin(cat_sel)]
    if dept_sel:
        df_ops = df_ops[df_ops[om.DEPT_COL].isin(dept_sel)]
    if zone_sel:
        df_ops = df_ops[df_ops[om.ZONE_COL].isin(zone_sel)]
    if state_sel:
        df_ops = df_ops[df_ops[om.STATE_COL].isin(state_sel)]
    if city_sel:
        df_ops = df_ops[df_ops[om.CITY_COL].isin(city_sel)]
    if rm_sel:
        df_ops = df_ops[df_ops[om.RM_COL].isin(rm_sel)]

    # Point-in-time active headcount as of the selected month's closing date — reconstructed
    # from DOJ/LWD (same approach as the HR side), not just today's live status field, so a
    # past month picked from the Year/Month filter shows that month's true headcount.
    df_ops_active = df_ops[m.active_mask_asof(df_ops, win_end)]

    st.session_state["ops_ctx"] = dict(
        df_all=df_ops, df_active=df_ops_active, df_raw=df_classified,
        as_of=as_of, as_of_bucket=as_of_bucket, win_end=win_end,
        month_label=as_of_bucket.strftime("%b %Y"),
        filters=dict(
            category=cat_sel, department=dept_sel, zone=zone_sel,
            state=state_sel, city=city_sel, reporting_manager=rm_sel,
        ),
        data_quality=data_quality,
    )

pg.run()
