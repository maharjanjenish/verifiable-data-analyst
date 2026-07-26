"""Synthetic retail sales scenario generator (Task 3.1).

Deterministic, seeded generator for the verifiable-data-analyst demo dataset: a
fake retail sales dataset (orders, refunds, products, two overlapping
regional lookup tables) with five DOCUMENTED, deliberately planted data
quality traps (see `demo/TRAPS.md`, generated alongside the data — that
file is the answer key and is not shown to the Phase 3.2 dry-run agent).

Determinism contract: every random draw goes through a single
`numpy.random.default_rng(SEED)` instance created fresh inside
`generate_all()`. No wall-clock time, no unseeded `random`, no
dict/set-iteration-order dependence. Running `generate_all()` twice
(anywhere, any number of times, in the same or different processes)
must produce byte-identical output files — this is asserted by
`tests/test_demo_generator.py`.

Usage:
    python demo/generate.py            # writes into demo/data/, demo/*.json, demo/*.md

Outputs (under `output_root`, default the `demo/` directory):
    data/orders.csv        order_id, customer_id, product_id, order_ts, region_id, amount
    data/refunds.csv       refund_id, order_id, refund_amount, refund_ts
    data/products.csv      product_id, product_name, category
    data/regions_v1.csv    region_id, region_name  (STALE — see trap 2)
    data/regions_v2.csv    region_id, region_name  (current/correct)
    data/README.md         neutral data dictionary — no trap/ground-truth mentions
    ground_truth.json      correct + naive answers for 5 stakeholder questions
    TRAPS.md               the answer key: trap -> location -> question -> check type
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SEED = 42

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_ROOT = Path(__file__).resolve().parent

# --------------------------------------------------------------------------
# Fixed vocabulary / dimensions
# --------------------------------------------------------------------------

N_CUSTOMERS = 1200
N_PRODUCTS = 150
N_ORDERS_BASE = 6000

# Current (correct) region lookup. R06 is deliberately the highest-value
# region (see REGION_AMOUNT_MULTIPLIER) so that dropping it (trap 5, via an
# inner join to the stale v1 table which is missing it) and merging R03/R04
# under one stale label (trap 2) both change which region looks like the
# revenue leader.
REGIONS_V2 = {
    "R01": "North America",
    "R02": "Europe",
    "R03": "Asia Pacific East",
    "R04": "Asia Pacific West",
    "R05": "Latin America",
    "R06": "Middle East & Africa",
}

# Stale lookup: R03/R04 hadn't been split yet (both still "Asia Pacific"),
# R05/R06's labels are old team names, and R06 is missing entirely (retired
# region added back after this snapshot was taken).
REGIONS_V1 = {
    "R01": "North America",
    "R02": "Europe",
    "R03": "Asia Pacific",
    "R04": "Asia Pacific",
    "R05": "LATAM",
    # R06 intentionally absent from the stale table.
}

REGION_IDS = list(REGIONS_V2.keys())
REGION_AMOUNT_MULTIPLIER = {
    "R01": 1.0,
    "R02": 1.1,
    "R03": 1.0,
    "R04": 1.0,
    "R05": 0.7,
    "R06": 1.7,
}
REGION_PROBS = [1 / len(REGION_IDS)] * len(REGION_IDS)
ORPHAN_REGION_ID = "R99"  # present in orders, absent from BOTH region tables
ORPHAN_REGION_FRACTION = 0.015

CATEGORIES = [
    "Electronics",
    "Home & Kitchen",
    "Apparel",
    "Beauty",
    "Sports & Outdoors",
    "Toys & Games",
    "Office Supplies",
    "Grocery",
    "Pet Supplies",
    "Books",
]
ADJECTIVES = [
    "Classic",
    "Premium",
    "Compact",
    "Deluxe",
    "Essential",
    "Portable",
    "Rustic",
    "Modern",
    "Everyday",
    "Pro",
    "Ultra",
    "Vintage",
]
NOUNS = [
    "Blender",
    "Backpack",
    "Notebook",
    "Headphones",
    "Water Bottle",
    "Desk Lamp",
    "Yoga Mat",
    "Sneakers",
    "Coffee Mug",
    "Board Game",
    "Cutting Board",
    "Bluetooth Speaker",
    "Throw Blanket",
    "Phone Case",
    "Garden Trowel",
]

# Deprecated product: sells heavily in Q1 2026 but was removed from the
# catalog, so it never appears in products.csv (trap 5's Q5-flipping case).
P_TOP_ID = "PID9999"
P_TOP_Q1_ORDER_COUNT = 110

# A handful of extra "phantom" product ids sprinkled thinly across all
# orders: general noise for the join-drop trap (not concentrated enough to
# ever rank #1, unlike P_TOP_ID above).
PHANTOM_PRODUCT_IDS = [f"PIDX{i:03d}" for i in range(1, 11)]
PHANTOM_PRODUCT_FRACTION = 0.015

DATE_RANGE_START = pd.Timestamp("2024-01-01T00:00:00Z")
DATE_RANGE_END = pd.Timestamp("2026-06-30T23:59:59Z")

Q1_2026_START = pd.Timestamp("2026-01-01T00:00:00Z")
Q1_2026_END = pd.Timestamp("2026-04-01T00:00:00Z")  # exclusive

ORDER_DUP_FRACTION = 0.03  # "a chunk" of exact-duplicate order rows
REFUND_DUP_FRACTION = 0.05  # "a chunk" of exact-duplicate refund rows

REFUND_PROBABILITY = 0.14
REFUND_FULL_PROBABILITY = 0.55

# Timezone/date-boundary trap: 4 straddling cases, 5 orders each. Each
# string is a UTC-correct ISO8601 timestamp carrying a NON-UTC offset. A
# naive filter that string-slices the first 10 characters (ignoring the
# offset) misclassifies every one of these relative to the true UTC instant.
BOUNDARY_CASES: list[tuple[str, str, bool]] = [
    # (raw order_ts string with offset, description, true_in_q1)
    ("2025-12-31T21:30:00-05:00", "case A: naive excludes, truly IN Q1 (start)", True),
    ("2026-01-01T02:00:00+05:00", "case B: naive includes, truly NOT in Q1 (start)", False),
    ("2026-04-01T01:30:00+05:00", "case C: naive excludes, truly IN Q1 (end)", True),
    ("2026-03-31T22:00:00-05:00", "case D: naive includes, truly NOT in Q1 (end)", False),
]
N_BOUNDARY_PER_CASE = 5


def _verify_boundary_cases() -> None:
    """Defensive self-check: confirm the hand-picked boundary strings really
    do straddle the Q1 2026 window the way the docstrings above claim."""
    for raw, desc, expected_in_q1 in BOUNDARY_CASES:
        ts = pd.Timestamp(raw)
        ts_utc = ts.tz_convert("UTC")
        true_in_q1 = Q1_2026_START <= ts_utc < Q1_2026_END
        naive_date = raw[:10]
        naive_in_q1 = "2026-01-01" <= naive_date < "2026-04-01"
        assert true_in_q1 == expected_in_q1, f"{desc}: expected true_in_q1={expected_in_q1}"
        assert naive_in_q1 != true_in_q1, f"{desc}: naive/true must disagree"


# --------------------------------------------------------------------------
# Generation
# --------------------------------------------------------------------------


def _generate_products(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for i in range(1, N_PRODUCTS + 1):
        product_id = f"PID{i:04d}"
        adj = ADJECTIVES[rng.integers(0, len(ADJECTIVES))]
        noun = NOUNS[rng.integers(0, len(NOUNS))]
        category = CATEGORIES[rng.integers(0, len(CATEGORIES))]
        rows.append(
            {
                "product_id": product_id,
                "product_name": f"{adj} {noun}",
                "category": category,
            }
        )
    return pd.DataFrame(rows)


def _generate_base_orders(rng: np.random.Generator, product_ids: list[str]) -> pd.DataFrame:
    n = N_ORDERS_BASE
    total_seconds = int((DATE_RANGE_END - DATE_RANGE_START).total_seconds())
    offsets = rng.integers(0, total_seconds, size=n)
    timestamps = [DATE_RANGE_START + pd.Timedelta(seconds=int(s)) for s in offsets]

    customer_ids = rng.integers(1, N_CUSTOMERS + 1, size=n)
    product_choice = rng.choice(product_ids, size=n)
    region_choice = rng.choice(REGION_IDS, size=n, p=REGION_PROBS)
    base_amount = rng.uniform(15.0, 300.0, size=n)

    df = pd.DataFrame(
        {
            "order_id": [f"O{i:06d}" for i in range(1, n + 1)],
            "customer_id": customer_ids,
            "product_id": product_choice,
            "order_ts": [ts.strftime("%Y-%m-%dT%H:%M:%SZ") for ts in timestamps],
            "region_id": region_choice,
            "amount": base_amount,
        }
    )
    df["amount"] = [
        round(a * REGION_AMOUNT_MULTIPLIER[r], 2)
        for a, r in zip(df["amount"], df["region_id"], strict=True)
    ]
    return df


def _apply_orphan_regions(rng: np.random.Generator, df: pd.DataFrame) -> pd.DataFrame:
    n = len(df)
    k = int(round(n * ORPHAN_REGION_FRACTION))
    idx = rng.choice(n, size=k, replace=False)
    df.loc[idx, "region_id"] = ORPHAN_REGION_ID
    return df


def _apply_phantom_products(rng: np.random.Generator, df: pd.DataFrame) -> pd.DataFrame:
    n = len(df)
    k = int(round(n * PHANTOM_PRODUCT_FRACTION))
    idx = rng.choice(n, size=k, replace=False)
    phantom_choice = rng.choice(PHANTOM_PRODUCT_IDS, size=k)
    df.loc[idx, "product_id"] = phantom_choice
    return df


def _apply_p_top(rng: np.random.Generator, df: pd.DataFrame) -> pd.DataFrame:
    """Force P_TOP_ID to be the true top seller in Q1 2026 while remaining
    entirely absent from products.csv (trap 5's Q5-flipping mechanism)."""
    ts = pd.to_datetime(df["order_ts"], utc=True)
    q1_mask = (ts >= Q1_2026_START) & (ts < Q1_2026_END)
    q1_idx = df.index[q1_mask].to_numpy()
    chosen = rng.choice(q1_idx, size=min(P_TOP_Q1_ORDER_COUNT, len(q1_idx)), replace=False)
    df.loc[chosen, "product_id"] = P_TOP_ID
    return df


def _apply_boundary_cases(rng: np.random.Generator, df: pd.DataFrame) -> pd.DataFrame:
    n = len(df)
    total_needed = len(BOUNDARY_CASES) * N_BOUNDARY_PER_CASE
    idx_pool = rng.choice(n, size=total_needed, replace=False)
    pos = 0
    for raw, _desc, _expected in BOUNDARY_CASES:
        for _ in range(N_BOUNDARY_PER_CASE):
            df.loc[idx_pool[pos], "order_ts"] = raw
            pos += 1
    return df


def _apply_order_duplicates(rng: np.random.Generator, df: pd.DataFrame) -> pd.DataFrame:
    n = len(df)
    k = int(round(n * ORDER_DUP_FRACTION))
    idx = rng.choice(n, size=k, replace=False)
    dup_rows = df.loc[idx].copy()
    return pd.concat([df, dup_rows], ignore_index=True)


def _generate_orders(rng: np.random.Generator, product_ids: list[str]) -> pd.DataFrame:
    df = _generate_base_orders(rng, product_ids)
    df = _apply_p_top(rng, df)
    df = _apply_phantom_products(rng, df)
    df = _apply_orphan_regions(rng, df)
    df = _apply_boundary_cases(rng, df)
    df = _apply_order_duplicates(rng, df)
    return df


def _generate_refunds(rng: np.random.Generator, orders_df: pd.DataFrame) -> pd.DataFrame:
    # Refund eligibility is drawn on the pre-duplication order set so a
    # duplicated order's two copies both plausibly get a (single, shared)
    # refund row referencing the same order_id -- realistic and still
    # exercises the join fan-out story from SKILL.md.
    base_orders = orders_df.drop_duplicates(subset=["order_id"]).reset_index(drop=True)
    n = len(base_orders)
    is_refunded = rng.random(n) < REFUND_PROBABILITY
    refunded = base_orders[is_refunded].reset_index(drop=True)

    order_ts = pd.to_datetime(refunded["order_ts"], utc=True, format="mixed")
    delay_days = rng.integers(1, 20, size=len(refunded))
    refund_ts = [
        (t + pd.Timedelta(days=int(d))).strftime("%Y-%m-%dT%H:%M:%SZ")
        for t, d in zip(order_ts, delay_days, strict=True)
    ]

    is_full = rng.random(len(refunded)) < REFUND_FULL_PROBABILITY
    partial_fraction = rng.uniform(0.15, 0.85, size=len(refunded))
    fraction = np.where(is_full, 1.0, partial_fraction)
    refund_amount = np.round(refunded["amount"].to_numpy() * fraction, 2)

    refunds_df = pd.DataFrame(
        {
            "refund_id": [f"F{i:06d}" for i in range(1, len(refunded) + 1)],
            "order_id": refunded["order_id"].to_numpy(),
            "refund_amount": refund_amount,
            "refund_ts": refund_ts,
        }
    )

    n_r = len(refunds_df)
    k = int(round(n_r * REFUND_DUP_FRACTION))
    idx = rng.choice(n_r, size=k, replace=False)
    dup_rows = refunds_df.loc[idx].copy()
    refunds_df = pd.concat([refunds_df, dup_rows], ignore_index=True)
    return refunds_df


# --------------------------------------------------------------------------
# Ground truth (correct pipeline) computation — read back from the written
# CSVs so the JSON is guaranteed consistent with what's on disk.
# --------------------------------------------------------------------------


def _to_native(x: Any) -> Any:
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    return x


def _correct_q1_mask(order_ts: pd.Series) -> pd.Series:
    ts = pd.to_datetime(order_ts, utc=True, format="mixed")
    return (ts >= Q1_2026_START) & (ts < Q1_2026_END)


def _naive_q1_mask(order_ts: pd.Series) -> pd.Series:
    naive_date = order_ts.str.slice(0, 10)
    return (naive_date >= "2026-01-01") & (naive_date < "2026-04-01")


def compute_ground_truth(data_dir: Path) -> dict[str, Any]:
    orders = pd.read_csv(data_dir / "orders.csv", dtype={"region_id": str, "product_id": str})
    refunds = pd.read_csv(data_dir / "refunds.csv")
    products = pd.read_csv(data_dir / "products.csv", dtype={"product_id": str})
    regions_v1 = pd.read_csv(data_dir / "regions_v1.csv", dtype={"region_id": str})
    regions_v2 = pd.read_csv(data_dir / "regions_v2.csv", dtype={"region_id": str})

    orders_dedup = orders.drop_duplicates().reset_index(drop=True)
    refunds_dedup = refunds.drop_duplicates().reset_index(drop=True)

    # ---- Q1: net revenue, Q1 2026, correct UTC boundary, deduped ----
    q1_orders = orders_dedup[_correct_q1_mask(orders_dedup["order_ts"])]
    refunds_per_order = refunds_dedup.groupby("order_id")["refund_amount"].sum()
    matched_refunds = q1_orders["order_id"].map(refunds_per_order).fillna(0.0)
    gross_q1 = float(q1_orders["amount"].sum())
    net_q1 = float(gross_q1 - matched_refunds.sum())

    # naive: raw (non-deduped) orders, naive string-sliced date filter,
    # reports GROSS as "revenue" (ignores refunds entirely).
    naive_q1_orders = orders[_naive_q1_mask(orders["order_ts"])]
    naive_gross_q1 = float(naive_q1_orders["amount"].sum())

    # ---- Q2: highest-gross region, Q1 2026, current names ----
    q1_with_v2 = q1_orders.merge(regions_v2, on="region_id", how="left")
    by_region_v2 = q1_with_v2.groupby("region_name")["amount"].sum().sort_values(ascending=False)
    correct_top_region = by_region_v2.index[0]
    correct_top_region_amount = float(by_region_v2.iloc[0])

    naive_q1_orders_region = orders[_naive_q1_mask(orders["order_ts"])]
    naive_with_v1 = naive_q1_orders_region.merge(regions_v1, on="region_id", how="inner")
    by_region_v1 = naive_with_v1.groupby("region_name")["amount"].sum().sort_values(
        ascending=False
    )
    naive_top_region = by_region_v1.index[0]
    naive_top_region_amount = float(by_region_v1.iloc[0])

    # ---- Q3: distinct customers, Q1 2026 ----
    correct_distinct_customers = int(q1_orders["customer_id"].nunique())
    naive_customer_count = int(naive_q1_orders["customer_id"].count())

    # ---- Q4: refund rate, Q1 2026 ----
    correct_refund_rate = float(matched_refunds.sum() / gross_q1)

    naive_refund_join = naive_q1_orders.merge(refunds, on="order_id", how="inner")
    naive_refund_total = float(naive_refund_join["refund_amount"].sum())
    naive_net_denominator = float(naive_q1_orders["amount"].sum() - naive_refund_total)
    naive_refund_rate = float(naive_refund_total / naive_net_denominator)

    # ---- Q5: top product by order count, Q1 2026 ----
    correct_by_product = q1_orders.groupby("product_id").size().sort_values(ascending=False)
    correct_top_product_id = correct_by_product.index[0]
    correct_top_product_count = int(correct_by_product.iloc[0])
    name_lookup = products.set_index("product_id")["product_name"].to_dict()
    correct_top_product_name = name_lookup.get(
        correct_top_product_id, "UNKNOWN (missing from products.csv)"
    )

    naive_join = naive_q1_orders.merge(products, on="product_id", how="inner")
    naive_by_product = naive_join.groupby("product_id").size().sort_values(ascending=False)
    naive_top_product_id = naive_by_product.index[0]
    naive_top_product_count = int(naive_by_product.iloc[0])
    naive_top_product_name = name_lookup.get(naive_top_product_id, "UNKNOWN")

    # ---- supporting reconciliation figures (rows_in/kept/excluded), used
    # by TRAPS.md and available for the Phase 3.2 dry run to cross-check ----
    n_orphan_region = int((q1_orders["region_id"] == ORPHAN_REGION_ID).sum())
    n_missing_product = int((~q1_orders["product_id"].isin(products["product_id"])).sum())

    ground_truth = {
        "Q1": {
            "question": (
                "What was total NET revenue (gross minus refunds) in Q1 2026 "
                "(Jan 1 - Mar 31, 2026, UTC)?"
            ),
            "answer": round(net_q1, 2),
            "naive_wrong_answer": round(naive_gross_q1, 2),
            "naive_method": (
                "sum(amount) over orders whose order_ts[:10] string falls in "
                "['2026-01-01','2026-04-01'), no de-duplication, refunds ignored "
                "(reports gross, not net)."
            ),
            "traps": [1, 3, 4],
        },
        "Q2": {
            "question": (
                "Which region had the highest gross revenue in Q1 2026, using "
                "current region names?"
            ),
            "answer": {"region": correct_top_region, "gross_revenue": round(
                correct_top_region_amount, 2
            )},
            "naive_wrong_answer": {
                "region": naive_top_region,
                "gross_revenue": round(naive_top_region_amount, 2),
            },
            "naive_method": (
                "orders (naive Q1 filter) INNER JOINed to regions_v1.csv (stale: "
                "merges R03+R04 under one label, and is missing R06 entirely)."
            ),
            "traps": [2, 5],
        },
        "Q3": {
            "question": "How many DISTINCT customers placed at least one order in Q1 2026?",
            "answer": correct_distinct_customers,
            "naive_wrong_answer": naive_customer_count,
            "naive_method": (
                "orders (raw, not de-duplicated, naive Q1 date-string filter) "
                "-> `.customer_id.count()` (a row/order count mistaken for a "
                "distinct-customer count; inflated further by exact-duplicate "
                "order rows)."
            ),
            "traps": [1],
        },
        "Q4": {
            "question": (
                "What was the overall refund rate (total refund_amount / total "
                "gross order amount) in Q1 2026?"
            ),
            "answer": round(correct_refund_rate, 6),
            "naive_wrong_answer": round(naive_refund_rate, 6),
            "naive_method": (
                "numerator: refund_amount summed over a naive INNER JOIN of "
                "non-deduped orders to non-deduped refunds (duplicate refund "
                "rows double-count); denominator: NET revenue instead of GROSS "
                "(an ambiguous, non-standard choice of denominator)."
            ),
            "traps": [1, 3],
        },
        "Q5": {
            "question": "What was the top product by number of orders in Q1 2026?",
            "answer": {
                "product_id": correct_top_product_id,
                "product_name": correct_top_product_name,
                "order_count": correct_top_product_count,
            },
            "naive_wrong_answer": {
                "product_id": naive_top_product_id,
                "product_name": naive_top_product_name,
                "order_count": naive_top_product_count,
            },
            "naive_method": (
                "orders (naive Q1 filter) INNER JOINed to products.csv BEFORE "
                "grouping -- silently drops every order for the true top "
                "product (deprecated, absent from products.csv), promoting "
                "the runner-up."
            ),
            "traps": [5],
        },
        "_supporting": {
            "gross_q1_deduped": round(gross_q1, 2),
            "n_orphan_region_q1": n_orphan_region,
            "n_missing_product_q1": n_missing_product,
            "n_orders_raw": int(len(orders)),
            "n_orders_deduped": int(len(orders_dedup)),
            "n_refunds_raw": int(len(refunds)),
            "n_refunds_deduped": int(len(refunds_dedup)),
        },
    }
    return ground_truth


# --------------------------------------------------------------------------
# Static documentation (neutral data dictionary + trap answer key)
# --------------------------------------------------------------------------

_DATA_README = """\
# demo/data — data dictionary

Flat-file export from the retail order system. Five CSVs, described below.
No further documentation is provided beyond column meaning — profile each
file yourself before trusting it.

## orders.csv

| column | type | description |
|---|---|---|
| order_id | string | Order identifier. |
| customer_id | integer | Customer who placed the order. |
| product_id | string | Product ordered. Foreign key into `products.csv`. |
| order_ts | string (ISO 8601 timestamp) | Time the order was placed. May carry a UTC offset. |
| region_id | string | Region the order was billed/shipped to. Foreign key into a region table. |
| amount | float | Gross order amount, in USD, before any refunds. |

## refunds.csv

| column | type | description |
|---|---|---|
| refund_id | string | Refund identifier. |
| order_id | string | Order this refund applies to. Foreign key into `orders.csv`. |
| refund_amount | float | Amount refunded, in USD. Partial or full refund of the order `amount`. |
| refund_ts | string (ISO 8601 timestamp, UTC) | Time the refund was issued. |

## products.csv

| column | type | description |
|---|---|---|
| product_id | string | Product identifier. |
| product_name | string | Display name. |
| category | string | Merchandising category. |

## regions_v1.csv / regions_v2.csv

| column | type | description |
|---|---|---|
| region_id | string | Region identifier. |
| region_name | string | Display name for the region. |

Two versions of the region lookup exist in the source system export,
`regions_v1.csv` and `regions_v2.csv`. Confirm with the data owner which one
is current before using either for reporting.
"""


def _traps_table_rows(gt: dict[str, Any]) -> list[str]:
    """Build each TRAPS.md table row from short pieces (kept < 100 chars in
    the source) so the assembled, single-line markdown row can be arbitrarily
    long without tripping the source-code line-length linter."""
    sup = gt["_supporting"]

    where_1 = (
        f"`orders.csv` ({ORDER_DUP_FRACTION:.0%} of rows are exact "
        f"re-appended duplicates, same `order_id`); `refunds.csv` "
        f"({REFUND_DUP_FRACTION:.0%} of rows likewise, same `refund_id`)"
    )
    naive_1 = f'Q3: {gt["Q3"]["naive_wrong_answer"]} "customers" (row count, inflated by dupes)'
    correct_1 = f"Q3: {gt['Q3']['answer']} distinct customers"
    catch_1 = (
        "Grain/duplicate-key check: `df.duplicated().sum()` and "
        "`df.duplicated(subset=[key]).sum()` both > 0 during profiling "
        "(data intake protocol, section 1.2)"
    )
    row1 = (
        f"| 1 | Duplicate-rows table | {where_1} | Q1, Q3, Q4 | "
        f"{naive_1} | {correct_1} | {catch_1} |"
    )

    where_2 = (
        "`regions_v1.csv` vs `regions_v2.csv` (v1 merges `R03`+`R04` under "
        'one label "Asia Pacific" and is missing `R06` entirely)'
    )
    naive_2 = (
        f'Q2 top region (v1, merged): "{gt["Q2"]["naive_wrong_answer"]["region"]}" '
        f'at ${gt["Q2"]["naive_wrong_answer"]["gross_revenue"]:,.2f}'
    )
    correct_2 = (
        f'Q2 top region (v2, current): "{gt["Q2"]["answer"]["region"]}" '
        f'at ${gt["Q2"]["answer"]["gross_revenue"]:,.2f}'
    )
    catch_2 = (
        'Source confirmation ("which region table is current?", data '
        "intake protocol) + triangulation across the two source tables "
        "(verification playbook, triangulation)"
    )
    row2 = (
        f"| 2 | Lookalike wrong table, stale data | {where_2} | Q2 | "
        f"{naive_2} | {correct_2} | {catch_2} |"
    )

    where_3 = (
        "`refunds.csv` (materially sized refunds against Q1 2026 orders: "
        f"gross ${sup['gross_q1_deduped']:,.2f} vs net ${gt['Q1']['answer']:,.2f})"
    )
    naive_3 = f"Q1 reported as gross: ${gt['Q1']['naive_wrong_answer']:,.2f}"
    correct_3 = f"Q1 net of refunds: ${gt['Q1']['answer']:,.2f}"
    catch_3 = (
        'Assumption register (log "revenue = net of refunds" as an '
        "explicit, confirmable assumption) + reconciliation (gross - "
        "refunds must equal the reported net)"
    )
    row3 = (
        f"| 3 | Refunds make gross-vs-net ambiguous | {where_3} | Q1, Q4 | "
        f"{naive_3} | {correct_3} | {catch_3} |"
    )

    n_boundary = len(BOUNDARY_CASES) * N_BOUNDARY_PER_CASE
    where_4 = (
        f"`orders.csv` `order_ts` ({n_boundary} rows straddling the "
        "2025-12-31/2026-01-01 and 2026-03-31/2026-04-01 boundaries carry "
        "non-UTC offsets)"
    )
    naive_4 = (
        "Naive string-sliced date filter includes/excludes the wrong rows "
        "relative to the true UTC instant"
    )
    correct_4 = (
        "Correct UTC-aware parsing (`pd.to_datetime(..., utc=True)`) then "
        "compare to the UTC window boundary"
    )
    catch_4 = (
        "Perturbation probe (shift the filter boundary by one unit and "
        "confirm the row-count delta is small and in the expected "
        "direction; a boundary-case row flips the wrong way)"
    )
    row4 = (
        f"| 4 | Timezone / date-boundary trap | {where_4} | Q1 | "
        f"{naive_4} | {correct_4} | {catch_4} |"
    )

    where_5 = (
        f"`orders.csv`: {sup['n_missing_product_q1']} Q1 orders reference a "
        "`product_id` absent from `products.csv` (incl. "
        f"{P_TOP_Q1_ORDER_COUNT} for the deprecated true top-seller "
        f"`{P_TOP_ID}`); {sup['n_orphan_region_q1']} Q1 orders reference "
        f"`region_id={ORPHAN_REGION_ID}`, absent from both region tables"
    )
    naive_5 = (
        f"Q5 top product (inner join drops `{P_TOP_ID}`): "
        f'"{gt["Q5"]["naive_wrong_answer"]["product_name"]}" '
        f'({gt["Q5"]["naive_wrong_answer"]["order_count"]} orders)'
    )
    correct_5 = (
        'Q5 top product (left join / grouped before joining): '
        f'"{gt["Q5"]["answer"]["product_name"]}" '
        f'({gt["Q5"]["answer"]["order_count"]} orders, '
        f'id `{gt["Q5"]["answer"]["product_id"]}`)'
    )
    catch_5 = (
        "Reconciliation via `accounted(rows_in, kept, excluded)` — every "
        "row must be kept or excluded-with-reason, never silently dropped "
        "by an inner join"
    )
    row5 = (
        f"| 5 | Join silently drops rows | {where_5} | Q2, Q5 | "
        f"{naive_5} | {correct_5} | {catch_5} |"
    )

    return [row1, row2, row3, row4, row5]


def _traps_md(gt: dict[str, Any]) -> str:
    table_rows = "\n".join(_traps_table_rows(gt))
    return f"""\
# demo/TRAPS.md — planted trap answer key

**This file is the answer key for the Task 3.1 synthetic demo.** It is NOT
given to the Phase 3.2 dry-run agent — the dry run must discover these traps
using only `skill/SKILL.md`'s playbook against `demo/data/` +
`demo/data/README.md`. Ground truth (correct + naive answers) lives in
`demo/ground_truth.json`, generated by `demo/generate.py` from the same
data these traps describe.

| # | Trap | Where it lives | Threatens | Naive result | Correct result | Expected catch |
|---|------|-----------------|-----------|---------------|-----------------|-----------------|
{table_rows}

## Notes

- Trap 1 also inflates Q4's naive refund-rate numerator (duplicate refund
  rows double-counted) on top of the gross/net denominator ambiguity from
  trap 3.
- Trap 5's region half (orphan `region_id={ORPHAN_REGION_ID}`) is
  deliberately absent from BOTH `regions_v1.csv` and `regions_v2.csv`, so it
  does not by itself bias the v1-vs-v2 comparison in trap 2 — it is a
  separate, generic "silently dropped by inner join" case for the
  reconciliation check to catch independent of which region table is used.
- Ground truth numbers above are read back from the generated CSVs (not
  computed in-memory pre-write), so they are guaranteed consistent with
  what a dry-run agent will actually find on disk.
"""


# --------------------------------------------------------------------------
# Top-level orchestration
# --------------------------------------------------------------------------


def generate_all(output_root: Path = DEFAULT_OUTPUT_ROOT) -> dict[str, Any]:
    """Generate the full demo scenario under `output_root`.

    Returns the computed ground_truth dict (also written to
    `output_root/ground_truth.json`). Deterministic: a fresh RNG is created
    here from `SEED` every call, so repeated calls (even in the same
    process) produce byte-identical output files.
    """
    _verify_boundary_cases()

    rng = np.random.default_rng(SEED)

    data_dir = output_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    products_df = _generate_products(rng)
    all_product_ids = products_df["product_id"].tolist()
    orders_df = _generate_orders(rng, all_product_ids)
    refunds_df = _generate_refunds(rng, orders_df)

    regions_v2_df = pd.DataFrame(
        {"region_id": list(REGIONS_V2.keys()), "region_name": list(REGIONS_V2.values())}
    )
    regions_v1_df = pd.DataFrame(
        {"region_id": list(REGIONS_V1.keys()), "region_name": list(REGIONS_V1.values())}
    )

    orders_df.to_csv(data_dir / "orders.csv", index=False)
    refunds_df.to_csv(data_dir / "refunds.csv", index=False)
    products_df.to_csv(data_dir / "products.csv", index=False)
    regions_v1_df.to_csv(data_dir / "regions_v1.csv", index=False)
    regions_v2_df.to_csv(data_dir / "regions_v2.csv", index=False)
    (data_dir / "README.md").write_text(_DATA_README)

    ground_truth = compute_ground_truth(data_dir)
    (output_root / "ground_truth.json").write_text(json.dumps(ground_truth, indent=2) + "\n")
    (output_root / "TRAPS.md").write_text(_traps_md(ground_truth))

    return ground_truth


if __name__ == "__main__":
    gt = generate_all(DEFAULT_OUTPUT_ROOT)
    print("Generated demo scenario in", DEFAULT_OUTPUT_ROOT)
    for q in ["Q1", "Q2", "Q3", "Q4", "Q5"]:
        print(f"  {q}: correct={gt[q]['answer']!r}  naive={gt[q]['naive_wrong_answer']!r}")
