# %% [markdown]
# ## 000c — Profile products.csv
# Sources: demo/data/products.csv, demo/data/orders.csv (for FK check)

# %%
import sys
sys.path.insert(0, ".")

import pandas as pd
from helpers.profile import profile_source

products = pd.read_csv("demo/data/products.csv")
orders = pd.read_csv("demo/data/orders.csv")
print(f"[provenance] sources=demo/data/products.csv,demo/data/orders.csv "
      f"rows_in=({len(products)},{len(orders)})")
products.shape

# %% [markdown]
# ### Full profile

# %%
profile = profile_source(
    "demo/data/products.csv",
    key="product_id",
    null_check_cols=["product_id", "product_name", "category"],
    categorical_cols=["category"],
    name="products",
    docs_dir="demo/run",
)
profile

# %% [markdown]
# ### Referential check — every orders.product_id resolves to a product?
# This is a foreign-key check, not just a null-rate check: a non-null
# product_id can still be an orphan if it doesn't exist in products.csv.

# %%
missing_mask = ~orders.product_id.isin(products.product_id)
print(f"order rows whose product_id has no match in products.csv: {missing_mask.sum()}")
orders.loc[missing_mask, "product_id"].value_counts().head(20)
