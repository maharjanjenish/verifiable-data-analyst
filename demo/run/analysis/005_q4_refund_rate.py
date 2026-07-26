# %% [markdown]
# ## 005 — Q1 2026 overall refund rate
# Question: total refund amount / total gross order amount for Q1 2026.
# Same cleaning (A001), Q1 UTC filter (A002). Refunds are attributed to the
# Q1 order cohort regardless of the refund's own timestamp (A005/A006), so
# numerator and denominator describe the exact same set of orders.
# Sources: demo/data/orders.csv, demo/data/refunds.csv

# %%
import sys
sys.path.insert(0, ".")

import duckdb
import pandas as pd
from helpers.checks import accounted, bounds, triangulate

duckdb.sql("SET TimeZone='UTC'")

orders_raw = pd.read_csv("demo/data/orders.csv")
refunds_raw = pd.read_csv("demo/data/refunds.csv")
print(f"[provenance] sources=demo/data/orders.csv,demo/data/refunds.csv "
      f"rows_in=({len(orders_raw)},{len(refunds_raw)})")
orders_raw.shape

# %% [markdown]
# ### Clean + filter to Q1 2026

# %%
orders = orders_raw.drop_duplicates().copy()
refunds = refunds_raw.drop_duplicates().copy()
orders["ts_utc"] = pd.to_datetime(orders.order_ts, utc=True)
q1 = orders[(orders.ts_utc >= "2026-01-01T00:00:00Z") & (orders.ts_utc < "2026-04-01T00:00:00Z")]
print(f"[provenance] filter='drop_duplicates() then ts_utc in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z)' "
      f"rows_out={len(q1)}")
q1.shape

# %% [markdown]
# ### Refunds attributed to the Q1 order cohort (regardless of refund_ts)

# %%
refunds_by_order = refunds.groupby("order_id", as_index=False).refund_amount.sum()
q1_with_refunds = q1.merge(refunds_by_order, on="order_id", how="left")
q1_with_refunds["refund_amount"] = q1_with_refunds.refund_amount.fillna(0.0)
q1_with_refunds[["order_id", "amount", "refund_amount"]].head(5)

# %% [markdown]
# ### Compute the rate

# %%
total_refund = float(q1_with_refunds.refund_amount.sum())
total_gross = float(q1_with_refunds.amount.sum())
refund_rate_pandas = total_refund / total_gross
print(f"pandas: total_refund={total_refund:.2f} total_gross={total_gross:.2f} "
      f"refund_rate={refund_rate_pandas:.6f}")
refund_rate_pandas

# %% [markdown]
# ### Check 1 — Triangulation: pandas vs. independent duckdb SQL path

# %%
sql_result = duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         r AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/refunds.csv')),
         r_agg AS (SELECT order_id, SUM(refund_amount) AS refund_amount FROM r GROUP BY order_id),
         o_q1 AS (
             SELECT * FROM o
             WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
               AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
         )
    SELECT SUM(COALESCE(r_agg.refund_amount, 0)) AS total_refund, SUM(o_q1.amount) AS total_gross
    FROM o_q1 LEFT JOIN r_agg USING (order_id)
""").fetchone()
sql_total_refund, sql_total_gross = float(sql_result[0]), float(sql_result[1])
refund_rate_sql = sql_total_refund / sql_total_gross
print(f"duckdb: total_refund={sql_total_refund:.2f} total_gross={sql_total_gross:.2f} "
      f"refund_rate={refund_rate_sql:.6f}")
check_triangulate = triangulate(refund_rate_pandas, refund_rate_sql, rtol=1e-6)
check_triangulate

# %% [markdown]
# ### Check 2 — Bounds: a rate must be in [0, 1]; refund never exceeds gross per order

# %%
check_bounds_rate = bounds([refund_rate_pandas], lo=0, hi=1)
check_bounds_per_order = bounds(
    q1_with_refunds.refund_amount / q1_with_refunds.amount, lo=0, hi=1
)
check_bounds_rate, check_bounds_per_order

# %% [markdown]
# ### Check 3 — Accounted: every Q1 order is either refunded (any amount) or not

# %%
n_refunded = int((q1_with_refunds.refund_amount > 0).sum())
n_not_refunded = int((q1_with_refunds.refund_amount == 0).sum())
check_accounted = accounted(
    rows_in=len(q1_with_refunds), kept=n_refunded,
    excluded={"no_refund": n_not_refunded},
)
check_accounted

# %% [markdown]
# ### Check 4 — Known-answer spot check: one refunded order traced by hand

# %%
sample_oid = q1_with_refunds.loc[q1_with_refunds.refund_amount > 0, "order_id"].iloc[0]
o = q1_with_refunds[q1_with_refunds.order_id == sample_oid].iloc[0]
r_rows = refunds[refunds.order_id == sample_oid]
print(f"order {sample_oid}: gross={o.amount:.2f} refund_rows={len(r_rows)} "
      f"individual_refunds={list(r_rows.refund_amount)} sum={o.refund_amount:.2f} "
      f"implied per-order rate={o.refund_amount / o.amount:.4f}")
sample_oid

# %% [markdown]
# ### Reported figure

# %%
print(f"REPORTED: Q1 2026 overall refund rate = {refund_rate_pandas:.6f} "
      f"({refund_rate_pandas*100:.2f}%)  [total_refund={total_refund:.2f}, total_gross={total_gross:.2f}]")
refund_rate_pandas
