"""Department Headcount — Department x Workforce Category matrix and a Total-HC
bar chart. Responds to every filter in the bar above (including Workforce
Category), so no separate local filter is needed here."""
import plotly.express as px
import streamlit as st

import ops_metrics as om
from ui_helpers import PLOTLY_CONFIG, blank_zero, ops_require_ctx, section_title, style_fig, styled_pivot_html

ctx = ops_require_ctx()
df_active = ctx["df_active"]

st.markdown("#### Department Headcount")
st.caption(f"Active headcount as of {ctx['win_end'].strftime('%d %b %Y')} · {ctx['month_label']}")

matrix = om.category_pivot(df_active, om.DEPT_COL)

with st.container(border=True):
    section_title("Department × Workforce Category")
    if matrix.empty:
        st.info("No records in the current filter.")
    else:
        st.markdown(
            styled_pivot_html(matrix, label_col=om.DEPT_COL, total_col="Total"),
            unsafe_allow_html=True,
        )

st.write("")

with st.container(border=True):
    section_title("Total Headcount by Department")
    if matrix.empty:
        st.info("No records in the current filter.")
    else:
        fig = px.bar(
            matrix, x="Total", y=om.DEPT_COL, orientation="h", text=blank_zero(matrix["Total"]),
            color_discrete_sequence=["#1E5AA8"],
        )
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_yaxes(title=None, categoryorder="total ascending")
        fig.update_xaxes(title="Headcount")
        st.plotly_chart(
            style_fig(fig, height=max(340, 28 * len(matrix)), gridlines=False),
            width="stretch", config=PLOTLY_CONFIG, key="ops_dept_bar",
        )
