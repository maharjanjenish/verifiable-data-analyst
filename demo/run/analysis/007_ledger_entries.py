# %% [markdown]
# ## 007 — Append LEDGER.md entries for all reported figures + caught issues
# Recomputes each figure's core aggregate independently (no reliance on
# another script's in-memory state — root-runnable, idempotent) and appends
# one ledger entry per reported figure plus one entry per data-quality issue
# caught and resolved during this engagement, per skill/SKILL.md's audit
# ledger and disagreement-handling protocol. Idempotent: skips any figure
# already present in demo/run/LEDGER.md so re-running never duplicates.
# Sources: demo/data/orders.csv, demo/data/refunds.csv, demo/data/products.csv,
#          demo/data/regions_v1.csv, demo/data/regions_v2.csv

# %%
import sys
sys.path.insert(0, ".")

from datetime import datetime, timezone

import duckdb
import pandas as pd
from helpers import ledger
from helpers.checks import accounted, bounds, reconcile_total, triangulate

LEDGER_PATH = "demo/run/LEDGER.md"
duckdb.sql("SET TimeZone='UTC'")

orders_raw = pd.read_csv("demo/data/orders.csv")
refunds_raw = pd.read_csv("demo/data/refunds.csv")
products = pd.read_csv("demo/data/products.csv")
regions_v1 = pd.read_csv("demo/data/regions_v1.csv")
regions_v2 = pd.read_csv("demo/data/regions_v2.csv")
print(f"[provenance] sources=orders.csv,refunds.csv,products.csv,regions_v1.csv,regions_v2.csv "
      f"rows_in=({len(orders_raw)},{len(refunds_raw)},{len(products)},{len(regions_v1)},{len(regions_v2)})")

orders = orders_raw.drop_duplicates().copy()
refunds = refunds_raw.drop_duplicates().copy()
orders["ts_utc"] = pd.to_datetime(orders.order_ts, utc=True)
q1 = orders[(orders.ts_utc >= "2026-01-01T00:00:00Z") & (orders.ts_utc < "2026-04-01T00:00:00Z")]
refunds_by_order = refunds.groupby("order_id", as_index=False).refund_amount.sum()
q1r = q1.merge(refunds_by_order, on="order_id", how="left")
q1r["refund_amount"] = q1r.refund_amount.fillna(0.0)
q1r["net_amount"] = q1r.amount - q1r.refund_amount
q1.shape

# %% [markdown]
# ### Helper: append an entry only if its figure name isn't already recorded

# %%
def append_if_new(entry: ledger.LedgerEntry) -> None:
    existing = {e.figure for e in ledger.read(LEDGER_PATH)}
    if entry.figure in existing:
        print(f"[ledger] skip (already recorded): {entry.figure}")
        return
    ledger.append(entry, path=LEDGER_PATH)
    print(f"[ledger] appended: {entry.figure}")


TS = datetime.now(timezone.utc).isoformat(timespec="seconds")

# %% [markdown]
# ### Data-quality entry 1 — exact duplicate rows in orders.csv / refunds.csv

# %%
c1 = accounted(rows_in=len(orders_raw), kept=len(orders),
               excluded={"exact_duplicate_rows": len(orders_raw) - len(orders)})
c2 = accounted(rows_in=len(refunds_raw), kept=len(refunds),
               excluded={"exact_duplicate_rows": len(refunds_raw) - len(refunds)})
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="[DATA QUALITY] exact duplicate rows in orders.csv and refunds.csv",
    value="orders: 180 dup order_ids / 360 rows; refunds: 42 dup refund_ids / 84 rows — all exact full-row copies",
    script="demo/run/analysis/001_data_quality_diagnosis.py",
    sources="demo/data/orders.csv, demo/data/refunds.csv",
    filters="none (whole-table duplicate scan)",
    checks=[c1, c2],
    assumptions="A001",
)
append_if_new(entry)

# %% [markdown]
# ### Data-quality entry 2 — regions_v1 (stale) vs regions_v2 (current) lookup

# %%
inner_v1_dropped = len(orders_raw) - len(orders_raw.merge(regions_v1, on="region_id", how="inner"))
inner_v2_dropped = len(orders_raw) - len(orders_raw.merge(regions_v2, on="region_id", how="inner"))
c3 = bounds([inner_v2_dropped], lo=0, hi=inner_v1_dropped)
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="[DATA QUALITY] regions_v1.csv is a stale/incomplete region lookup",
    value=f"inner-join to regions_v1 drops {inner_v1_dropped} order rows (all-time, missing region R06 "
          f"entirely); inner-join to regions_v2 drops {inner_v2_dropped}. Using v1 for Q2 would have "
          f"misidentified 'Asia Pacific' (v1 label) as the top Q1 region instead of the correct answer, "
          f"'Middle East & Africa' (R06, only resolvable via regions_v2) — see 003_q2_region_gross.py.",
    script="demo/run/analysis/001_data_quality_diagnosis.py",
    sources="demo/data/orders.csv, demo/data/regions_v1.csv, demo/data/regions_v2.csv",
    filters="none (whole-table join-coverage scan)",
    checks=[c3],
    assumptions="A003, A004",
)
append_if_new(entry)

# %% [markdown]
# ### Data-quality entry 3 — order_ts non-UTC offsets flip Q1 boundary membership

# %%
non_z = orders_raw[~orders_raw.order_ts.str.endswith("Z")]
ts_utc_raw = pd.to_datetime(orders_raw.order_ts, utc=True)
naive_date_part = orders_raw.order_ts.str.slice(0, 10)
q1_utc_mask = (ts_utc_raw >= "2026-01-01T00:00:00Z") & (ts_utc_raw < "2026-04-01T00:00:00Z")
q1_naive_mask = (naive_date_part >= "2026-01-01") & (naive_date_part < "2026-04-01")
flipped = int((q1_utc_mask != q1_naive_mask).sum())
c4 = triangulate(flipped, len(non_z), rtol=0)
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="[DATA QUALITY] order_ts non-UTC offsets flip Q1 boundary membership for 22 orders",
    value=f"{flipped} orders change Q1-2026 membership between a proper UTC parse and a naive "
          f"wall-clock-date string comparison; duckdb's read_csv_auto also defaults TIMESTAMPTZ "
          f"inference to the session's local timezone (this host: America/Chicago), not UTC, unless "
          f"explicitly pinned with SET TimeZone='UTC'.",
    script="demo/run/analysis/001_data_quality_diagnosis.py",
    sources="demo/data/orders.csv",
    filters="order_ts non-'Z' offset rows vs. UTC-vs-naive Q1 membership comparison",
    checks=[c4],
    assumptions="A002",
)
append_if_new(entry)

# %% [markdown]
# ### Data-quality entry 4 — orphan product_id codes absent from products.csv
# The true top product_id would be SILENTLY DROPPED by an inner join to
# products.csv. Reconciliation (accounted) proves the orphan rows are real
# and counted, not lost.

# %%
orphan_mask_q1 = ~q1.product_id.isin(products.product_id)
naive_top_count = int(q1.product_id.value_counts().iloc[0])
catalog_top_count = int(q1.loc[~orphan_mask_q1].product_id.value_counts().iloc[0])
c5 = accounted(rows_in=len(q1), kept=int((~orphan_mask_q1).sum()),
               excluded={"orphan_product_id_absent_from_catalog": int(orphan_mask_q1.sum())})
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="[DATA QUALITY] orphan product_id codes (PID9999, PIDX0xx) absent from products.csv",
    value=f"top product_id in Q1 is 'PID9999' with {naive_top_count} orders but has NO row in "
          f"products.csv (likely a deprecated SKU); an inner join to products would silently drop it "
          f"and wrongly report the top cataloged product ({catalog_top_count} orders) — "
          f"see 006_q5_top_product.py",
    script="demo/run/analysis/001_data_quality_diagnosis.py",
    sources="demo/data/orders.csv, demo/data/products.csv",
    filters="Q1 2026; product_id not in products.csv",
    checks=[c5],
    assumptions="A007",
)
append_if_new(entry)

# %% [markdown]
# ### Figure Q1 — total NET revenue in Q1 2026

# %%
pandas_net_total = float(q1r.net_amount.sum())
sql_net_total = float(duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         r AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/refunds.csv')),
         r_agg AS (SELECT order_id, SUM(refund_amount) AS refund_amount FROM r GROUP BY order_id),
         o_q1 AS (SELECT * FROM o WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
                                     AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00')
    SELECT SUM(o_q1.amount - COALESCE(r_agg.refund_amount, 0)) FROM o_q1 LEFT JOIN r_agg USING (order_id)
""").fetchone()[0])
c_tri = triangulate(pandas_net_total, sql_net_total, rtol=1e-6)
c_rec = reconcile_total(parts=q1r.groupby("region_id").net_amount.sum().values, total=pandas_net_total, rtol=1e-9)
c_bnd = bounds(q1r.net_amount, lo=0, hi=None)
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="Q1 2026 total NET revenue",
    value=f"{pandas_net_total:.2f}",
    script="demo/run/analysis/002_q1_net_revenue.py",
    sources="demo/data/orders.csv, demo/data/refunds.csv",
    filters="drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); "
            "net = amount - SUM(refund_amount) per order_id, refunds attributed regardless of refund_ts",
    checks=[c_tri, c_rec, c_bnd],
    assumptions="A001, A002, A005",
)
append_if_new(entry)

# %% [markdown]
# ### Figure Q2 — region with highest gross revenue in Q1 2026

# %%
by_region = q1.groupby("region_id").amount.sum().sort_values(ascending=False)
top_region_id = by_region.index[0]
top_region_amount = float(by_region.iloc[0])
top_region_name = dict(zip(regions_v2.region_id, regions_v2.region_name)).get(top_region_id, top_region_id)
c_tri2 = triangulate(top_region_amount, float(duckdb.sql(f"""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         o_q1 AS (SELECT * FROM o WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
                                     AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
                                     AND region_id = '{top_region_id}')
    SELECT SUM(amount) FROM o_q1
""").fetchone()[0]), rtol=1e-6)
c_rec2 = reconcile_total(parts=by_region.values, total=float(q1.amount.sum()), rtol=1e-9)
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="Q1 2026 region with highest gross revenue",
    value=f"{top_region_name} ({top_region_id}), gross={top_region_amount:.2f}; full breakdown={dict(by_region.round(2))}",
    script="demo/run/analysis/003_q2_region_gross.py",
    sources="demo/data/orders.csv, demo/data/regions_v2.csv",
    filters="drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); "
            "gross = raw amount, no refund netting; grouped by region_id, named via regions_v2",
    checks=[c_tri2, c_rec2],
    assumptions="A001, A002, A003, A004",
)
append_if_new(entry)

# %% [markdown]
# ### Figure Q3 — distinct customers with >=1 order in Q1 2026

# %%
distinct_customers = int(q1.customer_id.nunique())
c_tri3 = triangulate(distinct_customers, int(duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         o_q1 AS (SELECT * FROM o WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
                                     AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00')
    SELECT COUNT(DISTINCT customer_id) FROM o_q1
""").fetchone()[0]), rtol=0)
c_bnd3 = bounds([distinct_customers], lo=1, hi=len(q1))
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="Q1 2026 distinct customers with >=1 order",
    value=str(distinct_customers),
    script="demo/run/analysis/004_q3_distinct_customers.py",
    sources="demo/data/orders.csv",
    filters="drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); "
            "COUNT(DISTINCT customer_id)",
    checks=[c_tri3, c_bnd3],
    assumptions="A001, A002",
)
append_if_new(entry)

# %% [markdown]
# ### Figure Q4 — overall refund rate in Q1 2026

# %%
total_refund = float(q1r.refund_amount.sum())
total_gross = float(q1r.amount.sum())
refund_rate = total_refund / total_gross
sql_rr = duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         r AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/refunds.csv')),
         r_agg AS (SELECT order_id, SUM(refund_amount) AS refund_amount FROM r GROUP BY order_id),
         o_q1 AS (SELECT * FROM o WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
                                     AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00')
    SELECT SUM(COALESCE(r_agg.refund_amount,0)), SUM(o_q1.amount) FROM o_q1 LEFT JOIN r_agg USING (order_id)
""").fetchone()
sql_refund_rate = float(sql_rr[0]) / float(sql_rr[1])
c_tri4 = triangulate(refund_rate, sql_refund_rate, rtol=1e-6)
c_bnd4 = bounds([refund_rate], lo=0, hi=1)
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="Q1 2026 overall refund rate",
    value=f"{refund_rate:.6f} ({refund_rate*100:.2f}%); total_refund={total_refund:.2f}, total_gross={total_gross:.2f}",
    script="demo/run/analysis/005_q4_refund_rate.py",
    sources="demo/data/orders.csv, demo/data/refunds.csv",
    filters="drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); "
            "refund_rate = SUM(refund_amount) / SUM(amount) over the Q1 order cohort",
    checks=[c_tri4, c_bnd4],
    assumptions="A001, A002, A006",
)
append_if_new(entry)

# %% [markdown]
# ### Figure Q5 — top product by number of orders in Q1 2026

# %%
# Lookup-join hygiene: rank on the RAW product_id, then LEFT-join for a label.
# The true top product_id (PID9999) is missing from products.csv but is still
# the correct answer — reported with a flag, never dropped from the ranking.
counts = q1.groupby("product_id").size().sort_values(ascending=False)
top_product_id = counts.index[0]
top_product_count = int(counts.iloc[0])
_name = products.loc[products.product_id == top_product_id, "product_name"]
top_product_name = _name.iloc[0] if len(_name) else "[missing from products.csv]"
catalog_counts = q1.loc[~orphan_mask_q1].groupby("product_id").size().sort_values(ascending=False)
ref_id, ref_count = catalog_counts.index[0], int(catalog_counts.iloc[0])
ref_name = products.loc[products.product_id == ref_id, "product_name"].iloc[0]
runner_up_count = int(counts.iloc[1])
# Independent duckdb path ranks on the raw key too (NO inner join) so PID9999 stays in.
sql_top = duckdb.sql("""
    WITH o AS (SELECT DISTINCT * FROM read_csv_auto('demo/data/orders.csv')),
         o_q1 AS (SELECT * FROM o WHERE (order_ts AT TIME ZONE 'UTC') >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
                                     AND (order_ts AT TIME ZONE 'UTC') <  TIMESTAMPTZ '2026-04-01 00:00:00+00')
    SELECT product_id, COUNT(*) n FROM o_q1 GROUP BY product_id ORDER BY n DESC LIMIT 1
""").fetchone()
c_acc5 = accounted(rows_in=len(q1), kept=int(counts.sum()), excluded={})
c_tri5 = triangulate(top_product_count, int(sql_top[1]), rtol=0)
c_rec5 = reconcile_total(parts=counts.values, total=len(q1), rtol=1e-9)
c_prt5 = bounds([top_product_count - runner_up_count], lo=1, hi=None)  # margin over runner-up > 0
entry = ledger.entry_from_check_results(
    timestamp=TS,
    figure="Q1 2026 top product by number of orders",
    value=f"{top_product_id} [{top_product_name}], n_orders={top_product_count} "
          f"(top CATALOGED product for reference: {ref_name} / {ref_id}, n_orders={ref_count})",
    script="demo/run/analysis/006_q5_top_product.py",
    sources="demo/data/orders.csv, demo/data/products.csv",
    filters="drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); "
            "ranked on raw product_id, LEFT-joined to products for labels (orphan codes flagged, "
            "NOT dropped — A007, lookup-join hygiene)",
    checks=[c_acc5, c_tri5, c_rec5, c_prt5],
    assumptions="A001, A002, A007",
)
append_if_new(entry)

print("done")
