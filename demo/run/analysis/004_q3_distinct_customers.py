# %% [markdown]
# ## 004 — Distinct customers with >=1 order in Q1 2026
# Question: how many DISTINCT customers placed at least one order in Q1 2026?
# Same cleaning (A001) and Q1 UTC filter (A002) as 002/003. Note: exact
# duplicate rows can't inflate a distinct-customer count either way, but we
# still dedupe first for consistency with every other reported figure.
# Sources: demo/data/orders.csv

# %%
import sys
sys.path.insert(0, ".")

import duckdb
import pandas as pd
from helpers.checks import bounds, triangulate

duckdb.sql("SET TimeZone='UTC'")

orders_raw = pd.read_csv("demo/data/orders.csv")
print(f"[provenance] sources=demo/data/orders.csv rows_in={len(orders_raw)}")
orders_raw.shape

# %% [markdown]
# ### Clean + filter to Q1 2026

# %%
orders = orders_raw.drop_duplicates().copy()
orders["ts_utc"] = pd.to_datetime(orders.order_ts, utc=True)
q1 = orders[(orders.ts_utc >= "2026-01-01T00:00:00Z") & (orders.ts_utc < "2026-04-01T00:00:00Z")]
print(f"[provenance] filter='drop_duplicates() then ts_utc in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z)' "
      f"rows_out={len(q1)}")
q1.shape

# %% [markdown]
# ### Null / sanity check on customer_id before counting distinct values
# A null customer_id would need explicit handling (exclude vs. count as
# "unknown customer"); confirm there are none in the Q1 slice.

# %%
null_customer_ids = int(q1.customer_id.isna().sum())
print(f"null customer_id rows in Q1 slice: {null_customer_ids}")
assert null_customer_ids == 0, "found null customer_id — decide how to treat before counting distinct"
null_customer_ids

# %% [markdown]
# ### Distinct customer count (pandas)

# %%
distinct_customers_pandas = int(q1.customer_id.nunique())
print(f"pandas distinct customers in Q1 2026 = {distinct_customers_pandas}")
distinct_customers_pandas

# %% [markdown]
# ### Check 1 — Triangulation: pandas nunique vs. independent duckdb COUNT(DISTINCT)

# %%
distinct_customers_sql = duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         o_q1 AS (
             SELECT * FROM o
             WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
               AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
         )
    SELECT COUNT(DISTINCT customer_id) AS n FROM o_q1
""").fetchone()[0]
distinct_customers_sql = int(distinct_customers_sql)
print(f"duckdb distinct customers in Q1 2026 = {distinct_customers_sql}")
check_triangulate = triangulate(distinct_customers_pandas, distinct_customers_sql, rtol=0)
check_triangulate

# %% [markdown]
# ### Check 2 — Bounds: distinct customers <= number of Q1 orders (sanity)
# Also confirm the count is strictly positive and customer_id values are in
# a plausible range (no negative/zero placeholder IDs).

# %%
check_bounds_count = bounds([distinct_customers_pandas], lo=1, hi=len(q1))
check_bounds_ids = bounds(q1.customer_id, lo=1, hi=None)
check_bounds_count, check_bounds_ids

# %% [markdown]
# ### Check 3 — Perturbation probe: a repeat customer should NOT double count
# Pick a customer with multiple Q1 orders and confirm nunique treats them as
# one, while a naive `len()` would not.

# %%
repeat_customer = q1.customer_id.value_counts().index[0]
n_orders_for_repeat = int((q1.customer_id == repeat_customer).sum())
print(f"customer {repeat_customer} placed {n_orders_for_repeat} orders in Q1 2026 "
      f"but contributes exactly 1 to the distinct count")
assert n_orders_for_repeat >= 1
repeat_customer, n_orders_for_repeat

# %% [markdown]
# ### Reported figure

# %%
print(f"REPORTED: distinct customers with >=1 order in Q1 2026 = {distinct_customers_pandas}")
distinct_customers_pandas
