# %% [markdown]
# ## 001 — Data quality diagnosis
# Following the disagreement-handling / data-intake protocol: before answering
# any stakeholder question, chase every anomaly the 000_profile_* scripts
# surfaced to root cause. This script is the diagnosis; the fixes it derives
# are then applied consistently in every downstream Q-script.
#
# Findings to chase, each in its own cell below:
# 1. orders.csv: 180 order_ids are duplicated -> are these double-ingested
#    exact copies, or genuine same-key-different-data grain violations?
# 2. refunds.csv: 42 refund_ids are duplicated -> same question.
# 3. orders.region_id has value "R99" (91 rows) which is not a key in either
#    regions_v1.csv or regions_v2.csv -> orphan region code.
# 4. regions_v1.csv vs regions_v2.csv disagree on region_id coverage (v1 is
#    missing R06 entirely) and on names for R03/R04/R05 -> which is current?
# 5. orders.product_id has 201 rows (11 distinct codes) not present in
#    products.csv (PID9999, PIDX001..PIDX010) -> orphan product codes, and
#    PID9999 alone dominates order counts (108 in Q1 alone) which would
#    corrupt a naive "top product" answer.
# 6. order_ts sometimes carries a non-UTC offset; duckdb's read_csv_auto
#    infers TIMESTAMPTZ using the *session* local timezone (this machine:
#    America/Chicago) rather than UTC -> a naive/undeclared-timezone
#    comparison against Q1 boundaries is both host-dependent and wrong for
#    22 boundary-adjacent rows.
# Sources: demo/data/orders.csv, demo/data/refunds.csv, demo/data/products.csv,
#          demo/data/regions_v1.csv, demo/data/regions_v2.csv

# %%
import sys
sys.path.insert(0, ".")

import duckdb
import pandas as pd

duckdb.sql("SET TimeZone='UTC'")  # pin session tz for deterministic, host-independent results

orders_raw = pd.read_csv("demo/data/orders.csv")
refunds_raw = pd.read_csv("demo/data/refunds.csv")
products = pd.read_csv("demo/data/products.csv")
regions_v1 = pd.read_csv("demo/data/regions_v1.csv")
regions_v2 = pd.read_csv("demo/data/regions_v2.csv")
print(f"[provenance] sources=orders.csv,refunds.csv,products.csv,regions_v1.csv,regions_v2.csv "
      f"rows_in=({len(orders_raw)},{len(refunds_raw)},{len(products)},{len(regions_v1)},{len(regions_v2)})")
orders_raw.shape

# %% [markdown]
# ### Finding 1 — orders.csv duplicate order_ids: exact copies or real conflicts?
# Compare "rows sharing a duplicated order_id" against "exact full-row
# duplicates". If they're equal, every duplicate is a byte-for-byte copy
# (safe to drop_duplicates()); if not, some order_ids have genuinely
# conflicting data (would need manual resolution).

# %%
dup_key_rows = int(orders_raw.duplicated(subset=["order_id"], keep=False).sum())
full_row_dups = int(orders_raw.duplicated(keep=False).sum())
print(f"orders: rows sharing a duplicated order_id = {dup_key_rows}, exact full-row dups = {full_row_dups}")
assert dup_key_rows == full_row_dups, "some duplicate order_ids carry CONFLICTING data — investigate further"
print("CONCLUSION: all 180 duplicated order_ids are exact double-ingested copies -> safe to drop_duplicates()")
orders_raw.duplicated(subset=["order_id"], keep=False).sum(), full_row_dups

# %% [markdown]
# ### Finding 2 — refunds.csv duplicate refund_ids: exact copies or real conflicts?

# %%
dup_key_rows_r = int(refunds_raw.duplicated(subset=["refund_id"], keep=False).sum())
full_row_dups_r = int(refunds_raw.duplicated(keep=False).sum())
print(f"refunds: rows sharing a duplicated refund_id = {dup_key_rows_r}, exact full-row dups = {full_row_dups_r}")
assert dup_key_rows_r == full_row_dups_r, "some duplicate refund_ids carry CONFLICTING data — investigate further"
print("CONCLUSION: all 42 duplicated refund_ids are exact double-ingested copies -> safe to drop_duplicates()")
dup_key_rows_r, full_row_dups_r

# %% [markdown]
# ### Finding 3 — orphan region_id "R99"
# Confirm R99 is absent from BOTH region lookups (not just one), and size it.

# %%
r99_orders = orders_raw[orders_raw.region_id == "R99"]
in_v1 = "R99" in set(regions_v1.region_id)
in_v2 = "R99" in set(regions_v2.region_id)
print(f"R99 rows in orders.csv: {len(r99_orders)}  present in regions_v1: {in_v1}  present in regions_v2: {in_v2}")
print(f"R99 gross amount (all-time, not yet Q1-filtered): {r99_orders.amount.sum():.2f}")
r99_orders.head(3)

# %% [markdown]
# ### Finding 4 — regions_v1 vs regions_v2 coverage and naming disagreement
# v1 has 5 rows (missing R06 entirely); v2 has 6 rows and different display
# names for R03/R04/R05. Demonstrate the concrete hazard: an INNER join to
# v1 for region names silently drops every R06 order from any name-keyed
# region aggregation.

# %%
order_region_counts = orders_raw.region_id.value_counts()
missing_from_v1 = [r for r in order_region_counts.index if r not in set(regions_v1.region_id)]
missing_from_v2 = [r for r in order_region_counts.index if r not in set(regions_v2.region_id)]
print(f"region_ids used in orders.csv but absent from regions_v1.csv: {missing_from_v1}")
print(f"region_ids used in orders.csv but absent from regions_v2.csv: {missing_from_v2}")
inner_join_v1_dropped = len(orders_raw) - len(orders_raw.merge(regions_v1, on="region_id", how="inner"))
inner_join_v2_dropped = len(orders_raw) - len(orders_raw.merge(regions_v2, on="region_id", how="inner"))
print(f"rows silently dropped by an INNER join to regions_v1: {inner_join_v1_dropped}")
print(f"rows silently dropped by an INNER join to regions_v2: {inner_join_v2_dropped}")
assert inner_join_v1_dropped > inner_join_v2_dropped, "expected v1 to be the less complete lookup"
print("CONCLUSION: regions_v1 is stale (missing R06 = 'Middle East & Africa'); "
      "regions_v2 is the more complete/current lookup and is adopted for region naming. "
      "R99 resolves in NEITHER and is kept as its own 'Unmapped' bucket rather than dropped, "
      "since its orders/revenue are real and must not silently vanish from totals.")

# %% [markdown]
# ### Finding 5 — orphan product_ids, and whether the top one is a real product
# products.csv defines the catalog (150 rows, product_id unique). Some order
# rows reference product_ids absent from that catalog. Size the problem and
# check whether the single largest orphan code would corrupt a naive
# "top product by order count" answer if not excluded.

# %%
orphan_mask = ~orders_raw.product_id.isin(products.product_id)
orphan_counts = orders_raw.loc[orphan_mask, "product_id"].value_counts()
real_top_count = orders_raw.loc[~orphan_mask, "product_id"].value_counts().max()
print(f"order rows with a product_id not in products.csv: {int(orphan_mask.sum())} "
      f"({orders_raw.loc[orphan_mask, 'product_id'].nunique()} distinct orphan codes)")
print(orphan_counts)
print(f"largest orphan code count (all-time) = {orphan_counts.max()} vs "
      f"largest REAL product count (all-time) = {real_top_count}")
print("CONCLUSION: PID9999 (and PIDX0xx codes) do not resolve to any catalog product — "
      "these look like a placeholder/'unknown or discontinued product' code, not a genuine "
      "top seller. They must be excluded from a 'top product' ranking, and flagged separately "
      "as a data-quality issue rather than silently reported as the answer.")

# %% [markdown]
# ### Finding 6 — order_ts timezone handling
# Confirm duckdb's default (session-local) timezone inference differs from a
# pinned-UTC parse, and that this flips Q1 membership for the 22 rows that
# carry a non-'Z' offset landing exactly on a quarter boundary in local time
# but the other side of it in UTC.

# %%
orders_raw["ts_utc"] = pd.to_datetime(orders_raw.order_ts, utc=True)
non_z = orders_raw[~orders_raw.order_ts.str.endswith("Z")]
naive_date_part = orders_raw.order_ts.str.slice(0, 10)  # wall-clock date, ignoring the offset entirely
q1_utc = (orders_raw.ts_utc >= "2026-01-01T00:00:00Z") & (orders_raw.ts_utc < "2026-04-01T00:00:00Z")
q1_naive = (naive_date_part >= "2026-01-01") & (naive_date_part < "2026-04-01")
flipped = orders_raw[q1_utc != q1_naive]
print(f"rows with a non-UTC-literal offset in order_ts: {len(non_z)}")
print(f"rows whose Q1-2026 membership FLIPS between a proper UTC parse and a naive wall-clock-date "
      f"string comparison: {len(flipped)}")
assert len(flipped) == len(non_z), "expected every offset-carrying row to be a boundary-flip case"
print("CONCLUSION: every non-UTC-offset row sits exactly at a quarter boundary. All downstream "
      "Q1 filtering must parse order_ts with pd.to_datetime(..., utc=True) / duckdb with session "
      "TimeZone pinned to UTC, and compare against UTC instants — never a raw string/date-prefix "
      "comparison.")
flipped[["order_id", "order_ts", "ts_utc"]]
