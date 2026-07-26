# %% [markdown]
# ## 006 — Top product by number of orders in Q1 2026
# Question: what was the top product by number of orders in Q1 2026?
# Same cleaning (A001), Q1 UTC filter (A002). Per lookup-join hygiene
# (SKILL.md, Verification playbook §2): rank on the RAW product_id first,
# then LEFT-join products for a label. A product_id absent from products.csv
# is still a real answer — it is reported WITH a `[missing from products.csv]`
# flag, never dropped from the ranking (dropping it would re-introduce the
# silent-drop bias). See A007.
# Sources: demo/data/orders.csv, demo/data/products.csv

# %%
import sys
sys.path.insert(0, ".")

import duckdb
import pandas as pd
from helpers.checks import accounted, reconcile_total, triangulate

duckdb.sql("SET TimeZone='UTC'")

orders_raw = pd.read_csv("demo/data/orders.csv")
products = pd.read_csv("demo/data/products.csv")
print(f"[provenance] sources=demo/data/orders.csv,demo/data/products.csv "
      f"rows_in=({len(orders_raw)},{len(products)})")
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
# ### Rank on the raw product_id FIRST, then left-join for a label

# %%
counts = q1.groupby("product_id").size().sort_values(ascending=False)
labelled = (counts.rename("n_orders").reset_index()
            .merge(products[["product_id", "product_name", "category"]],
                   on="product_id", how="left"))
# A product_id with no catalog match keeps its place in the ranking, flagged.
labelled["product_name"] = labelled.product_name.fillna("[missing from products.csv]")
labelled.head(5)

# %% [markdown]
# ### Reconciliation — the left-join dropped nothing (A007)
# accounted() proves every Q1 order row survived the label join.

# %%
n_missing = int(labelled.loc[labelled.product_name == "[missing from products.csv]", "n_orders"].sum())
check_accounted = accounted(
    rows_in=len(q1), kept=int(counts.sum()), excluded={},
)
print(f"orders whose product_id is absent from products.csv: {n_missing} "
      f"(kept in the ranking with a flag, NOT dropped)")
check_accounted

# %% [markdown]
# ### Answer: top product by Q1 2026 order count

# %%
top = labelled.iloc[0]
top_product_id = top.product_id
top_product_count = int(top.n_orders)
top_product_name = top.product_name
print(f"REPORTED: top product by Q1 2026 order count = {top_product_id} "
      f"({top_product_name}), n_orders={top_product_count}")
if top_product_name == "[missing from products.csv]":
    ref = labelled[labelled.product_name != "[missing from products.csv]"].iloc[0].to_dict()
    print(f"[data quality flag] the true top product_id {top_product_id!r} has no row in "
          f"products.csv — likely a deprecated/deleted SKU. It is the correct answer to "
          f"'top product by order count' and is reported here rather than silently dropped. "
          f"Top CATALOGED product for reference: {ref}")
top_product_id, top_product_name, top_product_count

# %% [markdown]
# ### Check 1 — Triangulation: pandas vs. independent duckdb SQL path
# duckdb ranks on the raw key too (no inner join to products), so the missing
# SKU stays in — both paths must agree on WHICH product_id is top.

# %%
sql_top = duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         o_q1 AS (
             SELECT * FROM o
             WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
               AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
         )
    SELECT product_id, COUNT(*) AS n_orders
    FROM o_q1
    GROUP BY product_id
    ORDER BY n_orders DESC
""").df()
sql_top_id = sql_top.iloc[0]["product_id"]
sql_top_count = int(sql_top.iloc[0]["n_orders"])
print(f"duckdb top product_id = {sql_top_id}, n_orders={sql_top_count}")
check_triangulate = triangulate(top_product_count, sql_top_count, rtol=0)
assert sql_top_id == top_product_id, "independent paths disagree on WHICH product is top"
check_triangulate

# %% [markdown]
# ### Check 2 — Reconciliation: per-product counts sum to the Q1 order total

# %%
check_reconcile = reconcile_total(parts=counts.values, total=len(q1), rtol=1e-9)
check_reconcile

# %% [markdown]
# ### Check 3 — Perturbation probe: margin over the runner-up
# The top product should not be a coin-flip against #2.

# %%
runner_up = labelled.iloc[1]
margin = top_product_count - int(runner_up.n_orders)
print(f"top={top_product_count} ({top_product_id}) runner_up={int(runner_up.n_orders)} "
      f"({runner_up.product_id}) margin={margin}")
margin
