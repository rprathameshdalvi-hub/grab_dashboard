"""Employee Details — the final drill-down level: who exactly makes up whatever
Workforce Category / Department / Zone / State / City / Reporting Manager slice
is currently selected. Responds to every filter in the bar above."""
import streamlit as st

from ops_mapping import CATEGORY_COL
from ui_helpers import ops_require_ctx

ctx = ops_require_ctx()
df_active = ctx["df_active"]

st.markdown("#### Employee Details")
st.caption(f"Active as of {ctx['win_end'].strftime('%d %b %Y')} · {ctx['month_label']} · {len(df_active):,} employees")

_DISPLAY_COLUMNS = {
    "ST ID": "ST ID",
    "GID": "GID",
    "Name": "Name",
    "Final Role on Ground": "Final Role on Ground",
    "Designation on System": "Designation on System",
    CATEGORY_COL: "Workforce Category",
    "Department": "Department",
    "Reporting Manager Name": "Reporting Manager Name",
    "Store_Code": "Store Code",
    "Store_name": "Store Name",
    "Zone": "Zone",
    "State": "State",
    "City": "City",
    "DOJ": "DOJ",
    "LWD": "LWD",
    "Employment Type (Freelancer/on roll)": "Employment Type",
    "Final Active/Inactive Status_HRBP": "Active/Inactive Status",
}
_available = [c for c in _DISPLAY_COLUMNS if c in df_active.columns]
table = df_active[_available].rename(columns=_DISPLAY_COLUMNS)

st.dataframe(table, width="stretch", hide_index=True)

csv = table.to_csv(index=False).encode("utf-8")
st.download_button("Download employee list as CSV", data=csv, file_name="operations_employee_details.csv",
                    mime="text/csv")
