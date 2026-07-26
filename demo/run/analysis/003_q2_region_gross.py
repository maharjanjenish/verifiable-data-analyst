# %% [markdown]
# ## 003 — Q1 2026 gross revenue by region; which region is highest?
# Question: which region had the highest GROSS revenue in Q1 2026?
# Gross = raw order `amount`, no refund netting. Same cleaning (A001) and Q1
# UTC filter (A002) as 002. Region naming resolved via regions_v2.csv (A003);
# region_id "R99" (unmapped in both lookups) kept as its own bucket (A004).
# Sources: demo/data/orders.csv, demo/data/regions_v1.csv, demo/data/regions_v2.csv

# %%
import sys
sys.path.insert(0, ".")

import duckdb
import pandas as pd
from helpers.checks import bounds, reconcile_total, triangulate

duckdb.sql("SET TimeZone='UTC'")

orders_raw = pd.read_csv("demo/data/orders.csv")
regions_v1 = pd.read_csv("demo/data/regions_v1.csv")
regions_v2 = pd.read_csv("demo/data/regions_v2.csv")
print(f"[provenance] sources=demo/data/orders.csv,demo/data/regions_v1.csv,demo/data/regions_v2.csv "
      f"rows_in=({len(orders_raw)},{len(regions_v1)},{len(regions_v2)})")
orders_raw.shape

# %% [markdown]
# ### Clean + filter to Q1 2026 (same logic as 002)

# %%
orders = orders_raw.drop_duplicates().copy()
orders["ts_utc"] = pd.to_datetime(orders.order_ts, utc=True)
q1 = orders[(orders.ts_utc >= "2026-01-01T00:00:00Z") & (orders.ts_utc < "2026-04-01T00:00:00Z")]
print(f"[provenance] filter='drop_duplicates() then ts_utc in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z)' "
      f"rows_out={len(q1)}")
q1.shape

# %% [markdown]
# ### Gross revenue by region_id (correct: group by ID first, name is cosmetic)

# %%
by_region_id = q1.groupby("region_id").amount.sum().sort_values(ascending=False)
by_region_id

# %% [markdown]
# ### Attach region names via regions_v2 (A003), label unmapped R99 explicitly (A004)

# %%
name_map = dict(zip(regions_v2.region_id, regions_v2.region_name))
by_region_named = by_region_id.rename(index=lambda r: name_map.get(r, f"{r} (Unmapped)"))
by_region_named

# %% [markdown]
# ### Answer: top region

# %%
top_region_id = by_region_id.index[0]
top_region_name = name_map.get(top_region_id, f"{top_region_id} (Unmapped)")
top_region_amount = float(by_region_id.iloc[0])
print(f"REPORTED: highest-gross-revenue region in Q1 2026 = {top_region_name} "
      f"({top_region_id}), gross={top_region_amount:.2f}")
top_region_id, top_region_name, top_region_amount

# %% [markdown]
# ### Check 1 — Triangulation: pandas vs. independent duckdb SQL path

# %%
sql_top = duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         o_q1 AS (
             SELECT * FROM o
             WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
               AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
         )
    SELECT region_id, SUM(amount) AS gross FROM o_q1 GROUP BY region_id ORDER BY gross DESC
""").df()
sql_top_region_id = sql_top.iloc[0]["region_id"]
sql_top_amount = float(sql_top.iloc[0]["gross"])
print(f"duckdb top region = {sql_top_region_id}, gross={sql_top_amount:.2f}")
check_triangulate = triangulate(top_region_amount, sql_top_amount, rtol=1e-6)
assert sql_top_region_id == top_region_id, "independent paths disagree on WHICH region is top"
check_triangulate

# %% [markdown]
# ### Check 2 — Reconciliation: region parts must sum back to the Q1 grand total

# %%
q1_grand_total_gross = float(q1.amount.sum())
check_reconcile = reconcile_total(parts=by_region_id.values, total=q1_grand_total_gross, rtol=1e-9)
check_reconcile

# %% [markdown]
# ### Check 3 — Bounds: gross amounts non-negative

# %%
check_bounds = bounds(q1.amount, lo=0, hi=None)
check_bounds

# %% [markdown]
# ### Check 4 — Disagreement demonstration: what if regions_v1 (stale) had been used?
# regions_v1 is missing region R06 entirely (001_data_quality_diagnosis.py
# finding 4). Show concretely that an INNER join to v1 for region naming
# would silently drop all of R06's revenue and change the apparent winner.

# %%
q1_named_v1_inner = q1.merge(regions_v1, on="region_id", how="inner")
by_region_v1_inner = q1_named_v1_inner.groupby("region_name").amount.sum().sort_values(ascending=False)
rows_dropped_by_v1 = len(q1) - len(q1_named_v1_inner)
print(f"rows silently dropped by an INNER join to regions_v1 in the Q1 window: {rows_dropped_by_v1}")
print(f"revenue silently dropped: {q1_grand_total_gross - by_region_v1_inner.sum():.2f}")
print("naive (v1-inner-joined) ranking:")
print(by_region_v1_inner)
naive_top_name = by_region_v1_inner.index[0]
print(f"naive top region name = {naive_top_name!r} vs correct top region = {top_region_name!r} ({top_region_id})")
assert naive_top_name != top_region_name, (
    "expected the stale-lookup path to misidentify the top region — if this assertion "
    "fails the two paths happen to agree this run, but the join-drop hazard is still real"
)
by_region_v1_inner
