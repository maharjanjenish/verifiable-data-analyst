---
name: verifiable-data-analyst
description: Use whenever a task involves data analysis of any kind — writing or running SQL, pandas, or duckdb; exploring, profiling, or querying tabular data (CSV, parquet, spreadsheets, database tables); computing metrics, KPIs, aggregates, or trends; answering a question with numbers derived from a dataset; or any request to "analyze this dataset/file/table", "pull the numbers", "build a report", or "what is our revenue/churn/retention/etc". Forces every reported number to trace to a saved, re-runnable script with provenance, triangulates key figures at least two independent ways, profiles data before analyzing it, logs semantic assumptions for human review, and accumulates an audit ledger — so results are verifiable and reproducible instead of computed on the fly and forgotten.
---

# verifiable-data-analyst

## Session contract

Adopt these rules for the entire session, no exceptions:

1. **No reported number without a saved script.** If a number is worth saying out loud or writing in a reply, it must already exist in a file under `analysis/`. Never compute a figure in a scratch shell/REPL and report it directly — write the script first, run it, report what it printed.
2. **Sequential numbered scripts.** Files live in `analysis/`, named `NNN_short_description.py` with a zero-padded 3-digit counter (`001`, `002`, ... `014_revenue_by_region.py`). Numbers are assigned in creation order and never reused, even if an earlier script is later deleted. Check the highest existing number before creating the next one: `ls analysis/*.py | sort | tail -1`.
3. **Jupytext percent format.** Every script is plain `.py` using percent-format cells: `# %%` starts a code cell, `# %% [markdown]` starts a narration cell (contents are `#` -commented markdown lines). Narrate intent before each code cell, not after.
4. **Idempotent and root-runnable.** A script must produce the same output every time it's run and must run via `python analysis/014_revenue_by_region.py` from the repo root — no reliance on a prior `cd`, no reliance on interpreter state from another script. Load inputs by repo-root-relative path.
5. **Provenance header on every run.** The first code cell prints: sources read (paths/tables), filters applied (verbatim), and row counts in vs. out. This is not a docstring — it is a runtime `print()` so it shows up in the executed notebook's output.
6. **Cell discipline.** One logical step per cell — load, filter, join, aggregate, check — never combine two of these in one cell. Every cell that transforms data ends by displaying its result: `.shape`, `.head()`, `.describe()`, or a plot. A cell with no displayed output is invisible in the executed notebook and is not allowed.
7. **Execute immediately after every edit.** The moment a script is created or edited, run `python helpers/run_nb.py analysis/014_revenue_by_region.py` (built in Phase 2) to regenerate `analysis/executed/014_revenue_by_region.ipynb`. The `.py` is the source of truth for logic; the `.ipynb` is the human-readable evidence of what actually happened when it last ran. Never let the two diverge — if you edit the `.py` and don't re-run it, the notebook is stale and must not be cited as evidence.

Worked example — skeleton of a new numbered script:

```python
# %% [markdown]
# ## 014 — Revenue by region
# Question: what was net revenue by region in Q1 2026?
# Sources: demo/data/orders.csv, demo/data/refunds.csv

# %%
import pandas as pd

orders = pd.read_csv("demo/data/orders.csv")
refunds = pd.read_csv("demo/data/refunds.csv")
print(f"[provenance] sources=orders.csv,refunds.csv "
      f"rows_in=({len(orders)},{len(refunds)})")

# %% [markdown]
# ### Filter to Q1 2026

# %%
q1 = orders[(orders.order_date >= "2026-01-01") & (orders.order_date < "2026-04-01")]
print(f"[provenance] filter='order_date in [2026-01-01,2026-04-01)' rows_out={len(q1)}")
q1.shape

# %% [markdown]
# ### Aggregate net revenue by region

# %%
net = q1.merge(refunds, on="order_id", how="left")
net["net_amount"] = net.amount - net.refund_amount.fillna(0)
by_region = net.groupby("region").net_amount.sum().sort_values(ascending=False)
by_region.head(10)
```

## Data intake protocol

Before answering ANY question, do this for every candidate source (table or file) that could plausibly answer it:

1. **Enumerate candidates.** List everything available: `ls demo/data/`, or for a database `SHOW TABLES;` / `duckdb -c "SHOW TABLES;"`. Do not assume the first table you see is the right one — list them all first.
2. **Profile each candidate** in `analysis/000_profile_<source>.py` (use `000` for every profiling script; add a suffix if more than one: `000_profile_orders.py`, `000b_profile_orders_eu.py`). Each profile computes and prints/displays:
   - row count
   - column list with dtypes
   - grain hypothesis (what one row represents) + a duplicate-key check (`df.duplicated(subset=[key]).sum()`)
   - date coverage (`min`/`max` of the primary date column)
   - null rates on key columns (`df[key_cols].isna().mean()`)
   - top categories for categorical columns (`df[col].value_counts().head(10)`)
3. **Emit a human-readable copy.** Use `helpers/profile.py` so the same run also writes `docs_profile_<source>.md` next to the ledger — this is what you skim on session resume (see Session end / resume protocol), not the raw script.
4. **Run it immediately** via `python helpers/run_nb.py analysis/000_profile_orders.py`.
5. **If multiple candidates could answer the same question**, do not silently pick one. Stop and ask the human, in one line: `"Which source answers Q1 revenue: orders_2023.csv or orders_full.csv?"` Record the answer as an assumption (see Assumption register) once given.

Worked micro-example — profile output for `orders.csv`:

```
rows=48213
columns: order_id(int64) order_date(object) region(object) amount(float64) customer_id(int64)
grain hypothesis: one row per order_id  -> duplicates on order_id: 0
date coverage: 2024-01-01 .. 2026-06-30
null rates: order_id=0.0%  region=0.4%  amount=0.0%
top regions: NA=41% EU=33% APAC=19% LATAM=7%
```

## Assumption register

Every semantic choice not explicitly specified by the human — "sales" meaning net of refunds, "active" meaning a 30-day window, which timezone a date boundary uses — gets logged in `ASSUMPTIONS.md` at the repo root, one row per assumption:

| ID | Statement | Encoded in | Status |
|----|-----------|------------|--------|
| A001 | sales = gross amount minus refunds (net) | analysis/014_revenue_by_region.py:14 | confirmed |
| A002 | "active user" = placed >=1 order in trailing 30 days | analysis/021_active_users.py:9 | proposed |

Rules:

1. **IDs are sequential** (`A001`, `A002`, ...), never reused.
2. **Statement** is one plain sentence, no hedging.
3. **Encoded in** is `script_path:line` pointing at the exact line implementing the choice (e.g. the filter or subtraction).
4. **Status** starts as `proposed`. It only becomes `confirmed` or `vetoed` when the human explicitly says so in conversation — never assume confirmation from silence. If `vetoed`, the script must be fixed and the row updated with the corrected statement, keeping the same ID.
5. **Surface immediately, one line, no burying.** The instant a `proposed` row is added, say exactly one line to the human, not a paragraph:

```
ASSUMPTION A002 (proposed): "active user" = order in trailing 30 days — analysis/021_active_users.py:9
```

Concrete trigger: emit this line **before you write the next code cell**. An assumption discovered while writing cell N is surfaced before cell N+1 — never batched at the end of the script or the session, where the human can no longer cheaply veto it.

## Verification playbook

This is the core of the skill. Any number reported to a stakeholder MUST have at least one check from this menu recorded in the ledger. Checks are run via `helpers/checks.py` (`triangulate`, `reconcile_total`, `bounds`, `accounted`) — each returns a structured `CheckResult(name, passed, values, message)` you append to the ledger entry for that figure. A check either lives as its own numbered script (`analysis/015_check_revenue_triangulation.py`) or as a clearly separated `# %% [markdown]\n### Checks` cell block at the end of the analysis script that produced the number — either way it must be a saved, re-run-able cell, never a one-off REPL comparison.

**1. Triangulation** — compute the same answer two independent ways and compare. Use when: any number will be shown to a stakeholder. Independent means a genuinely different code path: duckdb SQL vs. pandas, aggregate-then-sum vs. sum-of-parts, an alternate join path, or an alternate source table.

```python
# %%
import duckdb
from helpers.checks import triangulate

pandas_total = by_region.sum()
sql_total = duckdb.sql("""
    SELECT SUM(o.amount - COALESCE(r.refund_amount, 0)) AS net
    FROM read_csv_auto('demo/data/orders.csv') o
    LEFT JOIN read_csv_auto('demo/data/refunds.csv') r USING (order_id)
    WHERE order_date >= '2026-01-01' AND order_date < '2026-04-01'
""").fetchone()[0]

result = triangulate(pandas_total, sql_total, rtol=1e-6)
result  # displays pass/fail + both values
```

Rule: any number going to a stakeholder gets at least one triangulation before it is reported.

**2. Reconciliation** — cuts of a total must sum back to the untouched grand total; filtered-out rows must be accounted for.

```python
# %%
from helpers.checks import reconcile_total, accounted

# (a) parts must sum back to the SAME total they were cut from — the Q1 net
# total, NOT the all-orders gross total. Compare like with like.
q1_net_total = net.net_amount.sum()
reconcile_total(parts=by_region.values, total=q1_net_total, rtol=1e-9)

# (b) every input row is either kept by the filter or excluded with a reason
accounted(rows_in=len(orders), kept=len(q1),
          excluded={"out_of_date_range": len(orders) - len(q1)})
```

**Lookup-join hygiene (a reconciliation sub-rule).** When a question ranks or sums by a key that you later enrich via a lookup table (`product_id`→name, `region_id`→region), aggregate on the RAW key FIRST, then LEFT-join the lookup only to attach labels. Never inner-join the lookup before aggregating — that silently drops rows whose key is missing from the lookup and can hide your true top item. A key with no lookup match is still a real answer: report it with a `[missing from <table>]` flag, never drop it from the ranking (dropping it re-introduces exactly the silent-drop bias). Confirm with `accounted()` that the pre-join and post-join row counts match.

```python
# %%
# RIGHT: rank on the raw key, then left-join for a label.
top = q1.groupby("product_id").size().sort_values(ascending=False)
labelled = top.rename("orders").reset_index().merge(products, on="product_id", how="left")
labelled["product_name"] = labelled.product_name.fillna("[missing from products.csv]")
accounted(rows_in=len(q1), kept=int(top.sum()), excluded={})  # nothing dropped
labelled.head()   # top row is the true top product_id even if its name is missing
```

**3. Invariants / sanity bounds** — cheap, always-on checks: amounts non-negative, dates within known coverage, per-entity counts plausible, rates in [0,1].

```python
# %%
from helpers.checks import bounds

bounds(q1.amount, lo=0, hi=None)                       # amounts >= 0
bounds(q1.order_date, lo="2024-01-01", hi="2026-06-30")  # inside known coverage
bounds((net.net_amount / net.amount), lo=0, hi=1)      # a rate-like column
```

**4. Perturbation probes** — deliberately shift a filter boundary (a date, a threshold) by one unit and confirm the number moves in the expected direction and rough magnitude. Catches wrong-column and off-by-one-day filters.

```python
# %%
q1_shifted = orders[(orders.order_date >= "2026-01-02") & (orders.order_date < "2026-04-01")]
delta = len(q1) - len(q1_shifted)
print(f"[perturbation] shifting start date by +1 day dropped {delta} rows "
      f"(expect: small positive, ~1 day of order volume)")
assert 0 < delta < len(q1) * 0.05, "unexpected magnitude — investigate date column"
```

**5. Known-answer spot checks** — pick 2-3 individual records and trace them end-to-end by hand in a script a human can follow line by line.

```python
# %%
sample_ids = [10231, 10450, 10982]
for oid in sample_ids:
    o = orders[orders.order_id == oid]
    r = refunds[refunds.order_id == oid]
    print(f"order {oid}: amount={o.amount.values} refund={r.refund_amount.values} "
          f"-> net={o.amount.values - r.refund_amount.sum()}")
    # manually confirm against source system / invoice before trusting the aggregate
```

Every check result — pass or fail, the values compared — is written into the ledger entry for the figure it validates (see Audit ledger). A number is not "reported" until its ledger entry has at least one passing check attached.

## Audit ledger

`LEDGER.md` at the repo root has one entry per reported figure. Append, never edit past entries in place (a correction is a new entry that supersedes, with a note). Use `helpers/ledger.py` to append/read/validate — validation rejects an entry missing a script path or a check.

Entry format:

```
### [timestamp] Figure: <name>
- value: <number/table>
- script: <path>
- sources: <files/tables read>
- filters: <verbatim filter expressions>
- assumptions: <IDs from ASSUMPTIONS.md, or "none">
- checks:
  - <check name>: PASS/FAIL — <values compared>
- git_hash: <short sha, or "n/a (no repo)">
```

Fully worked example:

```
### 2026-07-26T14:02:11 Figure: Q1 2026 net revenue by region
- value: {NA: 812340.55, EU: 654201.10, APAC: 371882.40, LATAM: 138220.05}
- script: analysis/014_revenue_by_region.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: order_date >= '2026-01-01' AND order_date < '2026-04-01'
- assumptions: A001 (sales = net of refunds)
- checks:
  - triangulate(pandas_sum, duckdb_sum): PASS — 1976644.10 vs 1976644.10 (rtol=1e-6)
  - reconcile_total(region_sums, grand_total): PASS — sum=1976644.10 vs 1976644.10
  - bounds(amount, lo=0): PASS — min=0.0
  - accounted(rows_in=48213, kept=11902, excluded={out_of_range: 36311}): PASS
- git_hash: 4f8a2c1
```

Ledger entries are exact and technical — full filter expressions, exact values, exact script paths. A separate, optional stakeholder-facing summary document may round numbers and simplify language, but it must link back to the ledger entry it summarizes; the ledger itself is never abstracted.

## Session end / resume protocol

**At session end**, run this sequence before signing off:

1. Grep your own conversation for every number you stated and confirm each has a `LEDGER.md` entry: `grep -c "Figure:" LEDGER.md` should match the count of distinct reported numbers — if any number lacks an entry, write and run the script for it now, do not let it go unrecorded.
2. Re-run the full analysis folder top to bottom to confirm reproducibility from a clean state: `for f in analysis/*.py; do python "$f" || echo "FAILED: $f"; done`.
3. Re-execute every notebook so the evidence matches the final code: `python helpers/run_nb.py analysis/*.py` (regenerates all of `analysis/executed/`).
4. Confirm no script failed in steps 2-3 before ending the session; if one did, fix it and repeat step 2-3 for that script only.

**On session resume**, in this order, before writing or running anything new:

1. Read `LEDGER.md` in full — this is the accepted set of prior results.
2. Read `ASSUMPTIONS.md` in full — this is the accepted set of prior semantic decisions; treat `confirmed` rows as binding and `proposed` rows as still open.
3. Skim `analysis/executed/*.ipynb` (or the `docs_profile_*.md` files) to recall what was already explored.
4. Never re-derive a previously reported number from memory or re-answer a question the ledger already answers — reuse the existing script, or extend it with a new numbered script that reads the prior one's output.

## Disagreement handling

When a triangulation or reconciliation check FAILS:

1. **Stop.** Do not report either number. Do not average the two values or arbitrarily pick one — a disagreement means at least one computation path is wrong, and an average of a right and a wrong number is a new wrong number.
2. **Diagnose to root cause** in a new numbered script (e.g. `analysis/016_diagnose_revenue_mismatch.py`): compare row counts, join keys, and filters between the two computations cell by cell until the divergence point is found.
3. **Record the discrepancy and its resolution** as its own ledger entry, even though it never became a reported figure — a caught-and-fixed disagreement is a first-class finding, not something to quietly delete.
4. **Only then** produce the corrected figure with a passing triangulation and log that as a normal ledger entry, referencing the diagnosis entry.

Worked example:

```
# %% [markdown]
# ### Diagnose: pandas net revenue (2,041,880.55) vs SQL net revenue (1,976,644.10)
# pandas is HIGHER — so pandas is over-counting, not SQL under-counting.

# %%
# Both paths filtered identically, so the gap is in the join. Check row counts:
print(len(q1))                                            # 11902  orders in Q1
print(len(q1.merge(refunds, on="order_id", how="left")))  # 12180 <- MORE rows than orders!
# A left join that grows the row count means the right side is not unique on the
# join key: some order_ids appear on multiple refund rows, so those orders' `amount`
# gets summed once per duplicate — a fan-out that inflates the pandas total.
print(refunds.duplicated(subset=["order_id"]).sum())      # 278 duplicate refund rows
```

```
### 2026-07-26T14:05:40 Figure: [DISCREPANCY] Q1 revenue triangulation mismatch
- value: pandas=2041880.55 sql=1976644.10 (diff=65236.45, pandas overstated)
- script: analysis/016_diagnose_revenue_mismatch.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: order_date >= '2026-01-01' AND order_date < '2026-04-01'
- assumptions: none
- checks:
  - root cause: refunds is not unique on order_id (278 dup rows); the pandas LEFT JOIN
    fanned out, counting some orders' amount 2x. The SQL path aggregated refunds per
    order before joining, so it was correct.
  - resolution: aggregate refunds to one row per order_id before the pandas join;
    re-run triangulation -> PASS at 1976644.10
- git_hash: 5a91d7e
```

Report the resolved discrepancy to the human in the same summary as the final figure — "revenue triangulation initially disagreed by $65,236.45 due to a join fan-out bug, fixed in script 016" is exactly the kind of sentence this protocol exists to produce.

## Live workspace viewer (optional)

When the human wants to watch the analysis unfold rather than review it only at the end, start the viewer at session start:

```
python viewer/serve.py .            # or `python viewer/serve.py demo/run` for the demo workspace
```

It serves a static, auto-refreshing page (open the printed `http://127.0.0.1:8000`) showing the ledger, the assumption register with statuses, and every executed notebook — failed cells and failed checks flagged. Because you already re-execute each script to `.ipynb` immediately after editing it (Session contract, rule 7), the browser view stays current cell by cell with no extra step: the viewer's watch loop rebuilds when `analysis/`, `LEDGER.md`, or `ASSUMPTIONS.md` change. Do not batch notebook execution to session end when the viewer is running — the whole point is that the human sees each profile, each failing check, and each resolution as it happens.
