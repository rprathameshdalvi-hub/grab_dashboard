"""Geographic Workforce Distribution — Zone -> State -> City drill-down, each
level a Workforce Category matrix built the same way as Department's."""
import streamlit as st

import ops_metrics as om
from ui_helpers import full_table_height, ops_require_ctx, section_title, styled_pivot_html

ctx = ops_require_ctx()
df_active = ctx["df_active"]

st.markdown("#### Geographic Workforce Distribution")
st.caption(f"Active headcount as of {ctx['win_end'].strftime('%d %b %Y')} · {ctx['month_label']} · Zone → State → City")

with st.container(border=True):
    section_title("Zone × Workforce Category")
    zone_matrix = om.category_pivot(df_active, om.ZONE_COL)
    if zone_matrix.empty:
        st.info("No records in the current filter.")
    else:
        st.markdown(styled_pivot_html(zone_matrix, label_col=om.ZONE_COL, total_col="Total"), unsafe_allow_html=True)

st.write("")

zone_options = sorted(df_active[om.ZONE_COL].dropna().unique())

with st.container(border=True):
    section_title("Drill Down — State")
    if not zone_options:
        st.info("No Zone data available in the current filter.")
    else:
        picked_zone = st.selectbox("Select a Zone", zone_options, key="ops_geo_zone_pick")
        state_pool = df_active[df_active[om.ZONE_COL] == picked_zone]
        state_matrix = om.category_pivot(state_pool, om.STATE_COL)
        if state_matrix.empty:
            st.info(f"No State-level records for {picked_zone}.")
        else:
            st.markdown(
                styled_pivot_html(state_matrix, label_col=om.STATE_COL, total_col="Total"),
                unsafe_allow_html=True,
            )

st.write("")

with st.container(border=True):
    section_title("Drill Down — City")
    state_options = sorted(state_pool[om.STATE_COL].dropna().unique()) if zone_options else []
    if not state_options:
        st.info("Select a Zone above with State-level records to drill into City.")
    else:
        picked_state = st.selectbox("Select a State", state_options, key="ops_geo_state_pick")
        city_pool = state_pool[state_pool[om.STATE_COL] == picked_state]
        city_matrix = om.category_pivot(city_pool, om.CITY_COL)
        if city_matrix.empty:
            st.info(f"No City-level records for {picked_state}.")
        else:
            st.dataframe(city_matrix, width="stretch", hide_index=True, height=full_table_height(city_matrix))
