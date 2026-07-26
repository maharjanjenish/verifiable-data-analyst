# %% [markdown]
# ## 000b — Profile refunds.csv
# Sources: demo/data/refunds.csv

# %%
import sys
sys.path.insert(0, ".")

import pandas as pd
from helpers.profile import profile_source

refunds = pd.read_csv("demo/data/refunds.csv")
print(f"[provenance] sources=demo/data/refunds.csv rows_in={len(refunds)}")
refunds.shape

# %% [markdown]
# ### Full profile

# %%
profile = profile_source(
    "demo/data/refunds.csv",
    key="refund_id",
    date_col="refund_ts",
    null_check_cols=["refund_id", "order_id", "refund_amount", "refund_ts"],
    name="refunds",
    docs_dir="demo/run",
)
profile

# %% [markdown]
# ### Grain check detail — order_id is NOT the key (partial refunds expected)
# refund_id is the declared key. order_id duplicates are expected if an order
# can be partially refunded more than once — but we must also check whether
# refund_id itself is duplicated (double-ingestion), which would be a bug.

# %%
dup_refund_id = refunds.duplicated(subset=["refund_id"], keep=False).sum()
dup_order_id_in_refunds = refunds.duplicated(subset=["order_id"], keep=False).sum()
full_row_dups = refunds.duplicated(keep=False).sum()
print(f"rows sharing a duplicated refund_id: {dup_refund_id}")
print(f"rows sharing a duplicated order_id (may be legit partial refunds): {dup_order_id_in_refunds}")
print(f"exact full-row duplicates: {full_row_dups}")
refunds[refunds.duplicated(subset=["refund_id"], keep=False)].sort_values("refund_id").head(10)

# %% [markdown]
# ### Referential check — every refund.order_id exists in orders.csv?

# %%
orders = pd.read_csv("demo/data/orders.csv")
orphan_refunds = (~refunds.order_id.isin(orders.order_id)).sum()
print(f"refund rows whose order_id is not present in orders.csv: {orphan_refunds}")
orphan_refunds
