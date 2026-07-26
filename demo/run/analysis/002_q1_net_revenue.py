# %% [markdown]
# ## 002 — Q1 2026 total NET revenue
# Question: what was total NET revenue in Q1 2026 (2026-01-01 .. 2026-03-31)?
# Applies fixes from 001_data_quality_diagnosis.py: drop exact-duplicate rows
# in orders/refunds (A001), filter Q1 on a UTC-parsed order_ts (A002).
# NET revenue = gross amount minus refunds attributed to that order_id,
# regardless of the refund's own date (A005).
# Sources: demo/data/orders.csv, demo/data/refunds.csv

# %%
import sys
sys.path.insert(0, ".")

import duckdb
import pandas as pd
from helpers.checks import accounted, bounds, reconcile_total, triangulate

duckdb.sql("SET TimeZone='UTC'")

orders_raw = pd.read_csv("demo/data/orders.csv")
refunds_raw = pd.read_csv("demo/data/refunds.csv")
print(f"[provenance] sources=demo/data/orders.csv,demo/data/refunds.csv "
      f"rows_in=({len(orders_raw)},{len(refunds_raw)})")
orders_raw.shape

# %% [markdown]
# ### Clean: drop exact-duplicate rows (A001)

# %%
orders = orders_raw.drop_duplicates().copy()
refunds = refunds_raw.drop_duplicates().copy()
print(f"[provenance] filter='drop_duplicates() (exact full-row copies)' "
      f"orders rows_out={len(orders)} refunds rows_out={len(refunds)}")
check_dedup_orders = accounted(
    rows_in=len(orders_raw), kept=len(orders),
    excluded={"exact_duplicate_rows": len(orders_raw) - len(orders)},
)
check_dedup_refunds = accounted(
    rows_in=len(refunds_raw), kept=len(refunds),
    excluded={"exact_duplicate_rows": len(refunds_raw) - len(refunds)},
)
check_dedup_orders, check_dedup_refunds

# %% [markdown]
# ### Filter to Q1 2026, UTC (A002)

# %%
orders["ts_utc"] = pd.to_datetime(orders.order_ts, utc=True)
q1 = orders[(orders.ts_utc >= "2026-01-01T00:00:00Z") & (orders.ts_utc < "2026-04-01T00:00:00Z")]
print(f"[provenance] filter=\"ts_utc in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z)\" rows_out={len(q1)}")
check_accounted_q1 = accounted(
    rows_in=len(orders), kept=len(q1),
    excluded={"out_of_q1_date_range": len(orders) - len(q1)},
)
check_accounted_q1

# %% [markdown]
# ### Aggregate refunds per order_id, then join and compute net revenue

# %%
refunds_by_order = refunds.groupby("order_id", as_index=False).refund_amount.sum()
net = q1.merge(refunds_by_order, on="order_id", how="left")
net["refund_amount"] = net.refund_amount.fillna(0.0)
net["net_amount"] = net.amount - net.refund_amount
pandas_net_total = float(net.net_amount.sum())
print(f"pandas Q1 net revenue total = {pandas_net_total:.2f}")
net[["order_id", "amount", "refund_amount", "net_amount"]].head(5)

# %% [markdown]
# ### Check 1 — Triangulation: pandas vs. an independent duckdb SQL path
# The SQL path dedupes both tables, aggregates refunds per order_id BEFORE
# joining (avoiding the fan-out trap the skill's own worked example warns
# about), and filters on a UTC-normalized timestamp.

# %%
sql_net_total = duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         r AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/refunds.csv')),
         r_agg AS (SELECT order_id, SUM(refund_amount) AS refund_amount FROM r GROUP BY order_id),
         o_q1 AS (
             SELECT * FROM o
             WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
               AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
         )
    SELECT SUM(o_q1.amount - COALESCE(r_agg.refund_amount, 0)) AS net
    FROM o_q1 LEFT JOIN r_agg USING (order_id)
""").fetchone()[0]
sql_net_total = float(sql_net_total)
print(f"duckdb Q1 net revenue total = {sql_net_total:.2f}")
check_triangulate = triangulate(pandas_net_total, sql_net_total, rtol=1e-6)
check_triangulate

# %% [markdown]
# ### Check 2 — Reconciliation: per-region net sums must equal the same Q1 net total

# %%
by_region_net = net.groupby("region_id").net_amount.sum()
check_reconcile = reconcile_total(parts=by_region_net.values, total=pandas_net_total, rtol=1e-9)
check_reconcile

# %% [markdown]
# ### Check 3 — Bounds: gross amounts non-negative, net revenue non-negative
# (net_amount < 0 would mean a refund exceeded its order's gross amount —
# a real bug we already ruled out in profiling, but re-check here on the
# actual Q1-filtered population used for the reported figure.)

# %%
check_bounds_amount = bounds(q1.amount, lo=0, hi=None)
check_bounds_net = bounds(net.net_amount, lo=0, hi=None)
check_bounds_amount, check_bounds_net

# %% [markdown]
# ### Check 4 — Perturbation probe: shift the start boundary by +1 day
# Expect a small drop in row count (roughly one day's order volume), in the
# expected direction. A large or zero delta would indicate the filter is
# reading the wrong column or the boundary comparison is broken.

# %%
q1_shifted = orders[(orders.ts_utc >= "2026-01-02T00:00:00Z") & (orders.ts_utc < "2026-04-01T00:00:00Z")]
delta = len(q1) - len(q1_shifted)
avg_daily_volume = len(q1) / 90
print(f"[perturbation] shifting start date by +1 day dropped {delta} rows "
      f"(expect: small positive, ~{avg_daily_volume:.1f}/day)")
assert 0 < delta < len(q1) * 0.10, "unexpected magnitude — investigate date column"
delta

# %% [markdown]
# ### Check 5 — Known-answer spot check: trace 3 individual orders by hand

# %%
sample_ids = list(q1.order_id.head(2)) + [net.loc[net.refund_amount > 0, "order_id"].iloc[0]]
for oid in sample_ids:
    o = q1[q1.order_id == oid]
    r = refunds[refunds.order_id == oid]
    gross = float(o.amount.iloc[0])
    refund_sum = float(r.refund_amount.sum())
    print(f"order {oid}: order_ts={o.order_ts.iloc[0]} gross={gross:.2f} "
          f"refund_rows={len(r)} refund_sum={refund_sum:.2f} -> net={gross - refund_sum:.2f}")
sample_ids

# %% [markdown]
# ### Reported figure

# %%
print(f"REPORTED: Q1 2026 total NET revenue = {pandas_net_total:.2f}")
pandas_net_total
