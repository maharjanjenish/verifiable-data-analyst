# LEDGER.md

One entry per reported figure. Append only — never edit a past entry in
place; a correction is a new entry that supersedes the old one, with a
note referencing it. Use `helpers/ledger.py` (`append`/`read`/`validate`)
to write and check entries programmatically. Validation rejects any entry
missing a script path or missing at least one check. See
`skill/SKILL.md`, section "Audit ledger", for the full format and rules.

<!--
Example entry (for reference only — real entries are appended below in
this exact format, one `###` block per reported figure):

### 2026-07-26T14:02:11 Figure: Q1 2026 net revenue by region
- value: {NA: 812340.55, EU: 654201.10, APAC: 371882.40, LATAM: 138220.05}
- script: analysis/014_revenue_by_region.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: order_date >= '2026-01-01' AND order_date < '2026-04-01'
- assumptions: A001 (sales = net of refunds)
- checks:
  - triangulate(pandas_sum, duckdb_sum): PASS — 1976644.10 vs 1976644.10 (rtol=1e-6)
  - reconcile_total(region_sums, grand_total): PASS — sum=1976644.10 vs 1976644.10
  - bounds(amount, lo=0): PASS — min=0.0
  - accounted(rows_in=48213, kept=11902, excluded={out_of_range: 36311}): PASS
- git_hash: 4f8a2c1
-->
