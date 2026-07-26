### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] exact duplicate rows in orders.csv and refunds.csv
- value: orders: 180 dup order_ids / 360 rows; refunds: 42 dup refund_ids / 84 rows — all exact full-row copies
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: none (whole-table duplicate scan)
- assumptions: A001
- checks:
  - accounted: PASS — rows_in=6180 kept=6000 excluded={'exact_duplicate_rows': 180} (kept+excluded=6180)
  - accounted: PASS — rows_in=872 kept=830 excluded={'exact_duplicate_rows': 42} (kept+excluded=872)
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] regions_v1.csv is a stale/incomplete region lookup
- value: inner-join to regions_v1 drops 1082 order rows (all-time, missing region R06 entirely); inner-join to regions_v2 drops 91. Using v1 for Q2 would have misidentified 'Asia Pacific' (v1 label) as the top Q1 region instead of the correct answer, 'Middle East & Africa' (R06, only resolvable via regions_v2) — see 003_q2_region_gross.py.
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv, demo/data/regions_v1.csv, demo/data/regions_v2.csv
- filters: none (whole-table join-coverage scan)
- assumptions: A003, A004
- checks:
  - bounds: PASS — range=[91, 91] expected=[0, 1082]
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] order_ts non-UTC offsets flip Q1 boundary membership for 22 orders
- value: 22 orders change Q1-2026 membership between a proper UTC parse and a naive wall-clock-date string comparison; duckdb's read_csv_auto also defaults TIMESTAMPTZ inference to the session's local timezone (this host: America/Chicago), not UTC, unless explicitly pinned with SET TimeZone='UTC'.
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv
- filters: order_ts non-'Z' offset rows vs. UTC-vs-naive Q1 membership comparison
- assumptions: A002
- checks:
  - triangulate: PASS — 22 vs 22 (rtol=0)
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] orphan product_id codes (PID9999, PIDX0xx) absent from products.csv
- value: top product_id in Q1 is 'PID9999' with 108 orders but has NO row in products.csv (likely a deprecated SKU); an inner join to products would silently drop it and wrongly report the top cataloged product (9 orders) — see 006_q5_top_product.py
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv, demo/data/products.csv
- filters: Q1 2026; product_id not in products.csv
- assumptions: A007
- checks:
  - accounted: PASS — rows_in=566 kept=448 excluded={'orphan_product_id_absent_from_catalog': 118} (kept+excluded=566)
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: Q1 2026 total NET revenue
- value: 84429.00
- script: demo/run/analysis/002_q1_net_revenue.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); net = amount - SUM(refund_amount) per order_id, refunds attributed regardless of refund_ts
- assumptions: A001, A002, A005
- checks:
  - triangulate: PASS — 84429.0 vs 84429.00000000001 (rtol=1e-06)
  - reconcile_total: PASS — sum(parts)=84429.0 vs total=84429.0
  - bounds: PASS — range=[0.0, 483.01] expected=[0, None]
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: Q1 2026 region with highest gross revenue
- value: Middle East & Africa (R06), gross=23258.05; full breakdown={'R06': np.float64(23258.05), 'R04': np.float64(15554.96), 'R02': np.float64(15302.26), 'R03': np.float64(14872.0), 'R01': np.float64(13112.46), 'R05': np.float64(12384.89), 'R99': np.float64(1010.94)}
- script: demo/run/analysis/003_q2_region_gross.py
- sources: demo/data/orders.csv, demo/data/regions_v2.csv
- filters: drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); gross = raw amount, no refund netting; grouped by region_id, named via regions_v2
- assumptions: A001, A002, A003, A004
- checks:
  - triangulate: PASS — 23258.05 vs 23258.05 (rtol=1e-06)
  - reconcile_total: PASS — sum(parts)=95495.55999999998 vs total=95495.56
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: Q1 2026 distinct customers with >=1 order
- value: 449
- script: demo/run/analysis/004_q3_distinct_customers.py
- sources: demo/data/orders.csv
- filters: drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); COUNT(DISTINCT customer_id)
- assumptions: A001, A002
- checks:
  - triangulate: PASS — 449 vs 449 (rtol=0)
  - bounds: PASS — range=[449, 449] expected=[1, 566]
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: Q1 2026 overall refund rate
- value: 0.115886 (11.59%); total_refund=11066.56, total_gross=95495.56
- script: demo/run/analysis/005_q4_refund_rate.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); refund_rate = SUM(refund_amount) / SUM(amount) over the Q1 order cohort
- assumptions: A001, A002, A006
- checks:
  - triangulate: PASS — 0.11588559719425699 vs 0.11588559719425699 (rtol=1e-06)
  - bounds: PASS — range=[0.11588559719425699, 0.11588559719425699] expected=[0, 1]
- git_hash: 754d978

### 2026-07-26T17:58:29+00:00 Figure: Q1 2026 top product by number of orders
- value: PID9999 [[missing from products.csv]], n_orders=108 (top CATALOGED product for reference: Everyday Yoga Mat / PID0059, n_orders=9)
- script: demo/run/analysis/006_q5_top_product.py
- sources: demo/data/orders.csv, demo/data/products.csv
- filters: drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); ranked on raw product_id, LEFT-joined to products for labels (orphan codes flagged, NOT dropped — A007, lookup-join hygiene)
- assumptions: A001, A002, A007
- checks:
  - accounted: PASS — rows_in=566 kept=566 excluded={} (kept+excluded=566)
  - triangulate: PASS — 108 vs 108 (rtol=0)
  - reconcile_total: PASS — sum(parts)=566 vs total=566
  - bounds: PASS — range=[99, 99] expected=[1, None]
- git_hash: 754d978
