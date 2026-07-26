# %% [markdown]
# ## 000d — Profile regions_v1.csv and regions_v2.csv
# README explicitly flags: "Two versions of the region lookup exist ... Confirm
# with the data owner which one is current before using either for reporting."
# There is no live data owner in this engagement (per session rules), so this
# script profiles both, checks how each maps orders' region_id values, and
# proposes a defensible choice as a logged assumption rather than stalling.
# Sources: demo/data/regions_v1.csv, demo/data/regions_v2.csv, demo/data/orders.csv

# %%
import sys
sys.path.insert(0, ".")

import pandas as pd
from helpers.profile import profile_source

v1 = pd.read_csv("demo/data/regions_v1.csv")
v2 = pd.read_csv("demo/data/regions_v2.csv")
orders = pd.read_csv("demo/data/orders.csv")
print(f"[provenance] sources=demo/data/regions_v1.csv,demo/data/regions_v2.csv,demo/data/orders.csv "
      f"rows_in=({len(v1)},{len(v2)},{len(orders)})")
v1.shape, v2.shape

# %% [markdown]
# ### Full profile — v1

# %%
profile_v1 = profile_source(
    "demo/data/regions_v1.csv", key="region_id", name="regions_v1", docs_dir="demo/run"
)
profile_v1

# %% [markdown]
# ### Full profile — v2

# %%
profile_v2 = profile_source(
    "demo/data/regions_v2.csv", key="region_id", name="regions_v2", docs_dir="demo/run"
)
profile_v2

# %% [markdown]
# ### Side-by-side comparison of the two lookups

# %%
compare = v1.merge(v2, on="region_id", how="outer", suffixes=("_v1", "_v2"))
compare

# %% [markdown]
# ### Coverage check — which region_id values in orders.csv does each lookup resolve?
# This determines whether choosing the wrong lookup silently drops an entire
# region's revenue from any name-keyed aggregation (an inner-join hazard).

# %%
order_region_counts = orders.region_id.value_counts()
resolved_by_v1 = order_region_counts.index.isin(v1.region_id)
resolved_by_v2 = order_region_counts.index.isin(v2.region_id)
coverage = pd.DataFrame({
    "n_orders": order_region_counts,
    "in_regions_v1": resolved_by_v1,
    "in_regions_v2": resolved_by_v2,
}, index=order_region_counts.index)
coverage
