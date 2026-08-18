# Workforce Intelligence Dashboard

A standalone Streamlit dashboard built from the `Freelancer_HRIS.xlsx` workbook
(`Master_Data` sheet) on OneDrive. It recomputes, live from the raw data, the
same 12 views that the workbook's `Pivot_Data` sheet caches as Excel pivot
tables — so it stays correct even if a pivot formula in the source file
breaks.

Not part of the `HRIS` repo — this reads a real, sensitive employee data
export and is meant to run locally only. `*.xlsx` and `*.csv` are git-ignored.

## Run it

```
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

Opens at http://localhost:8501. The sidebar lets you point at a different
workbook path and reload after the source file changes.

## What it shows

- KPI row: total/active/on-notice/inactive headcount, latest-month and YTD
  attrition %
- Headcount by Zone × Status, by Employment Type, by Business Vertical, by
  Metro/Non-Metro
- Monthly Hiring vs Exit trend, using the workbook's **HR month** convention
  (25th of the previous calendar month through the 24th of the current one —
  not a plain calendar month)
- Attrition by reason and by separation type (Organic/Inorganic)
- Tenure bucket and exit-tenure-bracket distributions
- Infant attrition tiers (≤7 / ≤15 / ≤30 days from joining)
- Hire type split and hiring mix by zone (New vs Replacement)
- Drill-down tables for State & City and Reporting Manager team size, plus a
  filtered-data CSV export

## Files

| File | Purpose |
|---|---|
| `data_loader.py` | Copies the workbook to a temp file (avoids OneDrive/Excel file locks), reads `Master_Data`, cleans it, derives HR-month buckets and infant-attrition flags |
| `metrics.py` | All aggregations, one function per dashboard section |
| `app.py` | Streamlit UI — filters, KPI tiles, charts, tables |

## Notes

- The source file is frequently open in Excel; `data_loader.py` always reads
  a temp copy rather than the live file to avoid `PermissionError`.
- If your workbook path differs, either edit `DEFAULT_SOURCE_PATH` in
  `data_loader.py` or paste the path into the sidebar field at runtime.
- **Only `Freelancer_HRIS.xlsx` in the OneDrive `Freelancer HRIS` folder is a
  valid data source for this project** (its `Master_Data` + `Consultants`
  sheets). Other freelancer-data workbooks elsewhere on OneDrive — e.g.
  `Freelacer STID\New Joinee Freelancers.xlsx` — must never be read or merged
  in, even if their columns look similar.
