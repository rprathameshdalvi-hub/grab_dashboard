# Data QA Checklist — Dashboard vs. Excel Pivot_Data

## ⚠ Known issue (confirmed 2026-08-04): Pivot_Data is silently Freelancer-only
Inspected the workbook's pivot table XML directly (`xl/pivotTables/pivotTable*.xml`
+ `xl/pivotCache/pivotCacheDefinition1.xml`). **11 of the 12 pivot tables backing
`Pivot_Data` have a page-field filter locked to `Employment Type = Freelancer`**,
excluding On Roll and Consultant rows (512 of 6,357 people) — with no indication
in the block titles ("Headcount by Zone", "Monthly Hiring vs Exit Trend",
"Attrition by Separation Type & Reason", etc. all read as company-wide).
The sheet's own filter-caption cells even say "(Multiple Items)", which is
stale/wrong — the XML shows a single item (`Freelancer`) selected, not multiple.
Verified empirically: `metrics.headcount_by_zone_status(df[df["Employment Type
(Freelancer/on roll)"] == "Freelancer"])` reproduces the cached Zone numbers
exactly; full-population numbers run ~15% higher across the board.

Only pivot table 8 (`PT_EmpType`, "Headcount by Employment Type") has no filter.

**Implication for this checklist:** don't treat `Pivot_Data`'s cached numbers as
ground truth for "all employees" — they're Freelancer-only. Either (a) filter
the dashboard/manual pivot to Freelancer before comparing, or (b) fix the stuck
filter in the workbook (Data → all pivot tables → Employment Type filter → select
On Roll + Freelancer + Consultant) and refresh, then re-run comparisons. Flag
this to whoever owns the workbook — anyone reading `Pivot_Data` at face value is
undercounting total headcount/attrition by ~15%.

Verify the Streamlit dashboard's live-computed numbers reconcile with the
source workbook's `Pivot_Data` sheet (or, where `Pivot_Data` itself is stale/
broken, with a fresh manual pivot on `Master_Data` — that's the whole reason
this dashboard exists, so don't assume `Pivot_Data` is ground truth).

## 1. Row counts & source merge
- [ ] Total row count = `Master_Data` rows + `Consultants` rows not already
      present by `ST ID`, minus duplicates. Confirm no `Consultants` row was
      dropped or double-counted.
- [ ] Spot-check 3–5 `ST ID`s that exist in both sheets — confirm the
      `Master_Data` row wins (richer row), not the `Consultants` one.
- [ ] Confirm every row pulled in from `Consultants` shows
      `Employment Type = Consultant`, even if blank in the source.

## 2. Cleaning side effects (`data_loader.clean`)
- [ ] No column silently converted `"Not Found"` / blank string to null in a
      way that changes a pivot's grouping (e.g. check `Reason`, `Zone`,
      `Department`).
- [ ] Any column that mixes numeric and text values (e.g. `ST ID / EC`) got
      stringified — confirm this didn't split what should be one group into
      two (e.g. `123` vs `"123"`) in a pivot's row labels.
- [ ] `Zone`, `Employment Type`, `Department` blanks filled to `"Unknown"` —
      confirm `Pivot_Data`'s blank-row handling matches (some Excel pivots
      drop blanks instead of labeling them).
- [ ] Missing `Final Active/Inactive Status_HRBP` filled to `"Inactive"` —
      confirm this is actually the right default vs. the source pivot.

## 3. KPI row (`metrics.kpi_summary`)
- [ ] Total / Active / On Notice / Inactive headcount match workbook KPI
      tiles exactly.
- [ ] "Latest month attrition %" — confirm it's pulling the last *completed*
      HR month, not the in-progress one that just opened on the 25th.
- [ ] YTD attrition % — confirm YTD window is calendar-year of `as_of`, and
      matches how the workbook defines YTD (some workbooks use fiscal year).
- [ ] Freelancer share % denominator is total headcount, not just
      roll+freelancer.

## 4. HR-month convention edge cases
- [ ] Someone who joined/exited on the 24th lands in the *current* calendar
      month's bucket; someone on the 25th lands in *next* month's bucket —
      verify a few boundary-date rows land where the workbook puts them.
- [ ] Someone who joined and exited within the same HR month (short tenure)
      is counted correctly in both Hires and Exits for that month, not netted
      to zero.
- [ ] `Opening_HC` / `Closing_HC` / `Avg_Active_HC` reconcile month-over-month
      (this month's Closing = next month's Opening) across the full trend.

## 5. Each of the 12 pivot blocks — spot-check against `Pivot_Data`
For each block below, pick one non-trivial slice and hand-count it in Excel
(filter + count rows) to confirm the app's number matches:
- [ ] Headcount by Zone × Status
- [ ] Headcount by Employment Type
- [ ] Headcount by Business Vertical
- [ ] Headcount by Metro / Non-Metro
- [ ] Monthly Hiring vs Exit trend
- [ ] Attrition by Reason (top N — confirm N and tie-breaking match)
- [ ] Attrition by Separation Type (Organic/Inorganic) × Reason
- [ ] Tenure Bucket distribution
- [ ] Exit Tenure Bracket distribution
- [ ] Infant attrition tiers (≤7 / ≤15 / ≤30 / >30 days)
- [ ] Hire type split (New/Replacement/Rejoining)
- [ ] Hiring mix by Zone

## 6. Tenure & infant-attrition math
- [ ] Backfilled `Tenure Bucket` / `Exit Tenure Bracket` (rows the source left
      blank, e.g. Consultants) use the same day-count convention (`30.44`
      days/month) as the Excel-computed rows — check a boundary row near a
      bucket edge (e.g. exactly 3 or 12 months).
- [ ] The four infant-attrition tiers are mutually exclusive and sum to
      total exits (`tier1 + tier2 + tier3 + tier4 == total_exits`).
- [ ] Infant tiers are computed only on `LWD`-notna rows — confirm no
      still-active row leaks into a tier.

## 7. As-of / trend reconstruction (Zone, Department, Vertical, Metro,
   Employment Type, Tenure trends over time)
- [ ] `active_mask_asof` / `_roster_asof` correctly exclude people who join
      *after* the as-of date for a historical period (no future hires
      counted in a past month's snapshot).
- [ ] Someone who re-joined (rehire) after a prior exit is counted correctly
      in the period they're active in, not double-counted across two rows if
      the source has separate rows per stint.

## 8. Drill-down tables
- [ ] State & City table and Reporting Manager team-size table `Total`
      columns equal Active + On Notice + Inactive per row.
- [ ] `top_n` truncation (State/City, Reporting Manager) doesn't hide a row
      the workbook shows — confirm top_n is large enough or note the cutoff.

## 9. Environment / freshness
- [ ] Sidebar "reload" actually re-copies the workbook (confirm via
      `read_workbook_copy`) and isn't serving a stale cached copy from
      `%TEMP%\onedrive_dashboard_cache`.
- [ ] Confirm `snapshot_as_of` (latest DOJ/LWD capped at today) matches the
      as-of date the workbook's `Pivot_Data` was last refreshed against —
      otherwise you're comparing two different point-in-time snapshots.
