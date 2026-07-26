# Assumption register

No live human is available to confirm/veto during this engagement (see
session rules). Each row below is the most defensible choice given the data,
logged `proposed` for later human review — not silently assumed confirmed.

| ID | Statement | Encoded in | Status |
|----|-----------|------------|--------|
| A001 | orders.csv and refunds.csv each contain exact double-ingested duplicate rows (180 order_ids / 360 rows in orders; 42 refund_ids / 84 rows in refunds, all byte-for-byte full-row copies) — these are dropped via `drop_duplicates()` before any aggregation. | demo/run/analysis/001_data_quality_diagnosis.py:34,45 | proposed |
| A002 | Q1 2026 = order_ts in UTC within [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z), i.e. the timestamp is parsed with explicit UTC conversion (`pd.to_datetime(..., utc=True)` / duckdb session `TimeZone='UTC'`), not a raw string/date-prefix comparison — 22 orders carry a non-UTC offset and flip Q1 membership under a naive parse. | demo/run/analysis/001_data_quality_diagnosis.py:97 | proposed |
| A003 | Region names are resolved via regions_v2.csv, not regions_v1.csv: v1 is missing region R06 ("Middle East & Africa") entirely, so an inner join to v1 would silently drop 991 orders / all R06 revenue from any name-keyed region rollup. v2 is treated as the current, more complete lookup. | demo/run/analysis/001_data_quality_diagnosis.py:76 | proposed |
| A004 | Orders with region_id "R99" (91 rows, absent from BOTH regions_v1 and regions_v2) are kept in all totals but reported under an explicit "R99 (Unmapped)" bucket rather than dropped or silently folded into another region — the revenue is real, only the label is missing. | demo/run/analysis/001_data_quality_diagnosis.py:60 | proposed |
| A005 | NET revenue for an order = gross `amount` minus the SUM of all (deduplicated) refunds attributed to that `order_id`, regardless of the refund's own timestamp (i.e. a Q1 order refunded in Q2 still has its refund netted out of Q1 net revenue; a refund is scoped to the order's cohort, not the refund's own date). | demo/run/analysis/002_q1_net_revenue.py | proposed |
| A006 | "Total gross order amount" (Q1 refund-rate denominator) = sum of `amount` over Q1-2026 orders (deduplicated), on the same order cohort as A005 — i.e. refund rate and net revenue use one consistent Q1 order population. | demo/run/analysis/005_q4_refund_rate.py | proposed |
| A007 | Order rows whose `product_id` does not resolve to a row in products.csv (codes `PID9999`, `PIDX001`..`PIDX010` — 201 rows all-time) are KEPT in the "top product by order count" ranking with a `[missing from products.csv]` label, NOT excluded — dropping them would silently bias the ranking (the true Q1 top is PID9999 with 108 of 566 orders, likely a deprecated SKU). The top *cataloged* product is reported alongside for reference. | demo/run/analysis/006_q5_top_product.py | proposed |

Surfacing lines (one per assumption, per skill protocol):

```
ASSUMPTION A001 (proposed): orders.csv/refunds.csv contain exact double-ingested duplicate rows, dropped before aggregation — demo/run/analysis/001_data_quality_diagnosis.py:34,45
ASSUMPTION A002 (proposed): Q1 2026 boundary is evaluated in UTC on the parsed order_ts, not a raw string/date-prefix compare — demo/run/analysis/001_data_quality_diagnosis.py:97
ASSUMPTION A003 (proposed): region names resolved via regions_v2.csv (regions_v1 is missing R06 entirely) — demo/run/analysis/001_data_quality_diagnosis.py:76
ASSUMPTION A004 (proposed): orders with region_id "R99" (unmapped in both lookups) are kept and reported as "R99 (Unmapped)", not dropped — demo/run/analysis/001_data_quality_diagnosis.py:60
ASSUMPTION A005 (proposed): net revenue = gross amount minus all refunds against that order_id regardless of refund_ts — demo/run/analysis/002_q1_net_revenue.py
ASSUMPTION A006 (proposed): refund-rate denominator = gross amount over the same Q1 order cohort used for net revenue — demo/run/analysis/005_q4_refund_rate.py
ASSUMPTION A007 (proposed): orphan product_ids (PID9999, PIDX0xx) are kept in the "top product" ranking with a [missing from products.csv] flag, not dropped — demo/run/analysis/006_q5_top_product.py
```
