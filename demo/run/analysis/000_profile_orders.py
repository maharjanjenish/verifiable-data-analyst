# %% [markdown]
# ## 000 — Profile orders.csv
# Data intake protocol (skill/SKILL.md): profile every candidate source before
# answering any question. This script profiles `demo/data/orders.csv`, the
# order-grain fact table.
# Sources: demo/data/orders.csv

# %%
import sys
sys.path.insert(0, ".")

import pandas as pd
from helpers.profile import profile_source

orders = pd.read_csv("demo/data/orders.csv")
print(f"[provenance] sources=demo/data/orders.csv rows_in={len(orders)}")
orders.shape

# %% [markdown]
# ### Full profile: row count, dtypes, grain, dates, nulls, top categories

# %%
profile = profile_source(
    "demo/data/orders.csv",
    key="order_id",
    date_col="order_ts",
    null_check_cols=["order_id", "customer_id", "product_id", "order_ts", "region_id", "amount"],
    categorical_cols=["region_id"],
    name="orders",
    docs_dir="demo/run",
)
profile

# %% [markdown]
# ### Grain check detail — order_id duplicates
# profile_source flagged duplicates on order_id. Inspect whether these are
# exact full-row duplicates (double-ingestion) or same order_id with
# differing data (a real grain violation).

# %%
dup_order_ids = orders.duplicated(subset=["order_id"], keep=False).sum()
full_row_dups = orders.duplicated(keep=False).sum()
print(f"rows sharing a duplicated order_id: {dup_order_ids}")
print(f"rows that are exact full-row duplicates: {full_row_dups}")
orders[orders.duplicated(subset=["order_id"], keep=False)].sort_values("order_id").head(10)

# %% [markdown]
# ### region_id values against no lookup yet — sanity on cardinality
# Two region lookup files exist (regions_v1.csv, regions_v2.csv); this cell
# just inspects the raw region_id codes used in orders, unresolved.

# %%
orders.region_id.value_counts()

# %% [markdown]
# ### order_ts format check — any non-UTC offsets?
# README says order_ts "may carry a UTC offset". A naive string/date-prefix
# comparison against Q1 boundaries would silently mis-bucket any row whose
# offset shifts its UTC date across a boundary.

# %%
non_utc = orders[~orders.order_ts.str.endswith("Z")]
print(f"rows with a non-'Z' (non-UTC-literal) offset in order_ts: {len(non_utc)}")
non_utc[["order_id", "order_ts"]]
