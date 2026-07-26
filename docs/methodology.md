# Methodology: the verification playbook, for humans

`skill/SKILL.md` tells an agent *what to do*, in imperative, mechanical form. This document is the companion for the human reviewing that agent's work (or deciding whether to trust the skill at all): *why* each check type catches what it catches, and a trap-by-trap walkthrough of the one real dry run this skill has been tested against — [`demo/run/`](../demo/run/).

Everything quoted below is copied verbatim from [`demo/run/LEDGER.md`](../demo/run/LEDGER.md), [`demo/run/ASSUMPTIONS.md`](../demo/run/ASSUMPTIONS.md), and [`demo/TRAPS.md`](../demo/TRAPS.md) / [`demo/ground_truth.json`](../demo/ground_truth.json) — no invented numbers.

## The check types

The playbook is a menu, not a single technique, because each check type is blind to a different failure mode. A number that survives all five is trustworthy in a way that "I ran it once and it looked reasonable" is not.

### 1. Triangulation

**What it is:** compute the same answer two genuinely independent ways — pandas vs. duckdb SQL, aggregate-then-sum vs. sum-of-parts, an alternate join path, an alternate source table — and require agreement.

**What it catches:** logic bugs that live inside a *single* code path: a wrong groupby key, an accidental fan-out join, a sign error. If you only ever compute a number one way, a bug in that way is invisible to you no matter how many times you re-run it — re-running the same wrong code produces the same wrong answer, consistently. Two independently-written computations are unlikely to share the same bug, so disagreement is a strong signal something is wrong, and agreement is real (if not absolute) evidence something is right.

**Why it works:** it converts "I believe this number" into "two different pieces of code, using different mechanics, produced the same number," which is a categorically stronger claim.

### 2. Reconciliation

**What it is:** cuts of a total must sum back to the untouched grand total; every input row must be accounted for as either kept or excluded-with-a-named-reason (`rows_in = rows_kept + Σ rows_excluded`).

**What it catches:** silent row loss — the single most common way an analysis goes wrong without anyone noticing. Filters that are stricter than intended, joins that drop unmatched rows, deduplication that removes too much or too little. None of these throw an error; they just quietly change the denominator.

**Why it works:** it forces every dropped row to be *named*, not merely absent. "118 rows excluded: orphan_product_id_absent_from_catalog" is a fact you can argue with; a total that's just smaller than you expected is not.

**Lookup-join hygiene** is a reconciliation sub-rule worth calling out on its own: when a ranking or sum is enriched with a lookup table (product id → name, region id → region), aggregate on the *raw key first*, then left-join the lookup only to attach a label. An inner join before aggregating silently drops any row whose key has no lookup match — which is exactly backwards when the missing-lookup rows are often the most interesting ones (deprecated SKUs, decommissioned regions). See the Q5 walkthrough below for what this looks like when it goes wrong.

### 3. Invariants and sanity bounds

**What it is:** cheap, always-on checks that don't require a second computation: amounts non-negative, dates within known coverage, rates in `[0, 1]`, per-entity counts within plausible cardinality.

**What it catches:** category errors — a rate computed as 1.34 instead of 0.134, a date column that leaked in rows from outside the claimed coverage window, a negative amount that means a refund got added instead of subtracted.

**Why it works:** these are trivially cheap and structural, so there's no excuse not to run them on every number; they catch the class of bug where the *type* of the answer is wrong, independent of whether the arithmetic inside it is right.

### 4. Perturbation probes

**What it is:** deliberately shift a filter boundary — a date, a threshold — by one unit and confirm the reported number moves in the expected direction and a plausible magnitude.

**What it catches:** boundary and off-by-one bugs, and — critically — wrong-column or wrong-timezone date filters, which silently include or exclude a small number of rows without ever producing an error. A boundary-adjacent row that behaves unexpectedly under a one-unit shift is exactly the signature of a timezone or date-parsing bug.

**Why it works:** most filter bugs don't change the row count dramatically, so a raw "does this look right" glance at the result never catches them. Perturbing the boundary and checking the *delta* turns an invisible bug into a visible, quantified one.

### 5. Known-answer spot checks

**What it is:** pick 2-3 individual records and trace them end-to-end, by hand, through a script a human can follow line by line.

**What it catches:** everything the aggregate-level checks above can't, because they only ever look at aggregates. A spot check is the only check that touches raw, individually-verifiable ground truth — it's what lets a human who doesn't trust any code at all still verify something concrete.

**Why it works:** aggregates can be internally consistent and still wrong in a way that only shows up at the row level (e.g. a join that duplicates every row by the same factor still reconciles with itself). A hand-traceable individual record is the check of last resort.

---

## Trap-by-trap: how the demo run caught all five

The demo scenario (`demo/generate.py`) plants 5 data-quality traps into a synthetic retail dataset and poses 5 stakeholder questions. `demo/TRAPS.md` is the answer key — it was **not** given to the dry-run agent. The agent was handed only `skill/SKILL.md` and the raw data, and had to discover every trap using the playbook above. It caught all 5, and its final answers to all 5 questions matched `demo/ground_truth.json` exactly. What follows is what actually happened, per trap.

### Trap 1 — duplicate rows in `orders.csv` and `refunds.csv`

**The trap:** both `orders.csv` (3% of rows) and `refunds.csv` (5% of rows) contain exact, byte-for-byte re-appended duplicate rows sharing the same `order_id` / `refund_id`.

**How a naive analyst falls for it:** counting rows (or summing amounts) without a duplicate-key check silently inflates every downstream number. Q3 (distinct customers) is the cleanest example — `demo/ground_truth.json` records the naive method as `.customer_id.count()` over the raw, non-deduplicated table, giving **577** "customers" — really a row count, further inflated by the duplicate order rows — against the correct **449** distinct customers.

**What caught it:** the grain/duplicate-key check that's part of profiling every source in the data intake protocol (`df.duplicated().sum()` and `df.duplicated(subset=[key]).sum()`), backed by a reconciliation `accounted()` call. The real ledger entry:

```
### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] exact duplicate rows in orders.csv and refunds.csv
- value: orders: 180 dup order_ids / 360 rows; refunds: 42 dup refund_ids / 84 rows — all exact full-row copies
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: none (whole-table duplicate scan)
- assumptions: A001
- checks:
  - accounted: PASS — rows_in=6180 kept=6000 excluded={'exact_duplicate_rows': 180} (kept+excluded=6180)
  - accounted: PASS — rows_in=872 kept=830 excluded={'exact_duplicate_rows': 42} (kept+excluded=872)
- git_hash: 754d978
```

The corresponding assumption, logged for human veto rather than silently applied:

```
A001 | orders.csv and refunds.csv each contain exact double-ingested duplicate rows (180 order_ids / 360 rows in orders; 42 refund_ids / 84 rows in refunds, all byte-for-byte full-row copies) — these are dropped via `drop_duplicates()` before any aggregation. | demo/run/analysis/001_data_quality_diagnosis.py:34,45 | proposed
```

### Trap 2 — stale lookalike region table (`regions_v1.csv` vs. `regions_v2.csv`)

**The trap:** `regions_v1.csv` merges regions `R03` and `R04` under a single label "Asia Pacific" and is missing region `R06` entirely. `regions_v2.csv` is the current, complete lookup.

**How a naive analyst falls for it:** two lookup tables sitting side by side with plausible-looking names invite picking one without checking which is current. `demo/ground_truth.json`'s naive method for Q2 is an inner join of Q1 orders to `regions_v1.csv`, giving top region **"Asia Pacific" at $31,274.55** — an artifact of merged regions and a missing one — against the correct **"Middle East & Africa" (R06) at $23,258.05** resolved via `regions_v2.csv`.

**What caught it:** the data intake protocol's requirement to enumerate *every* candidate source before picking one, plus a join-coverage reconciliation comparing both lookups. The real ledger entry:

```
### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] regions_v1.csv is a stale/incomplete region lookup
- value: inner-join to regions_v1 drops 1082 order rows (all-time, missing region R06 entirely); inner-join to regions_v2 drops 91. Using v1 for Q2 would have misidentified 'Asia Pacific' (v1 label) as the top Q1 region instead of the correct answer, 'Middle East & Africa' (R06, only resolvable via regions_v2) — see 003_q2_region_gross.py.
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv, demo/data/regions_v1.csv, demo/data/regions_v2.csv
- filters: none (whole-table join-coverage scan)
- assumptions: A003, A004
- checks:
  - bounds: PASS — range=[91, 91] expected=[0, 1082]
- git_hash: 754d978
```

Assumption A003 records the resolution and its justification:

```
A003 | Region names are resolved via regions_v2.csv, not regions_v1.csv: v1 is missing region R06 ("Middle East & Africa") entirely, so an inner join to v1 would silently drop 991 orders / all R06 revenue from any name-keyed region rollup. v2 is treated as the current, more complete lookup. | demo/run/analysis/001_data_quality_diagnosis.py:76 | proposed
```

### Trap 3 — refunds make "revenue" gross-vs-net ambiguous

**The trap:** `refunds.csv` contains materially sized refunds against Q1 2026 orders — large enough that "revenue" means very different things depending on whether refunds are netted out.

**How a naive analyst falls for it:** "revenue" is never unambiguous until someone writes down what it means. `demo/ground_truth.json` records Q1's naive method as summing gross `amount` with no de-duplication and refunds ignored entirely: **$96,780.24** (this number is also inflated by Trap 1's duplicate rows, since a fully naive pass hits both traps at once). The deduplicated gross figure alone is $95,495.56 (see the Q2 ledger entry's `reconcile_total` check, which sums the same regional breakdown to `95495.55999999998`). The correct, agreed-upon figure — net of refunds — is **$84,429.00**.

**What caught it:** the assumption register (forcing "revenue = net of refunds" to be written down as assumption A005, not buried in a subtraction), backed by reconciliation (gross minus refunds must equal the reported net) and triangulation. The real ledger entry for the reported figure:

```
### 2026-07-26T17:58:29+00:00 Figure: Q1 2026 total NET revenue
- value: 84429.00
- script: demo/run/analysis/002_q1_net_revenue.py
- sources: demo/data/orders.csv, demo/data/refunds.csv
- filters: drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); net = amount - SUM(refund_amount) per order_id, refunds attributed regardless of refund_ts
- assumptions: A001, A002, A005
- checks:
  - triangulate: PASS — 84429.0 vs 84429.00000000001 (rtol=1e-06)
  - reconcile_total: PASS — sum(parts)=84429.0 vs total=84429.0
  - bounds: PASS — range=[0.0, 483.01] expected=[0, None]
- git_hash: 754d978
```

The assumption that makes the gross/net choice explicit and vetoable:

```
A005 | NET revenue for an order = gross `amount` minus the SUM of all (deduplicated) refunds attributed to that `order_id`, regardless of the refund's own timestamp (i.e. a Q1 order refunded in Q2 still has its refund netted out of Q1 net revenue; a refund is scoped to the order's cohort, not the refund's own date). | demo/run/analysis/002_q1_net_revenue.py | proposed
```

The same ambiguity also corrupts a *rate*, not just a total: Q4's refund rate has a naive answer of 0.134381 (`demo/ground_truth.json`), produced by a numerator drawn from a non-deduplicated inner join (double-counting duplicate refund rows — Trap 1 again) over a denominator that inconsistently mixes net and gross, against the correct **0.115886 (11.59%)**.

### Trap 4 — timezone / date-boundary trap

**The trap:** 20 rows in `orders.csv`'s `order_ts` column, straddling the `2025-12-31`/`2026-01-01` and `2026-03-31`/`2026-04-01` boundaries, carry non-UTC offsets.

**How a naive analyst falls for it:** a raw string-prefix or wall-clock date comparison (`order_ts[:10] in [...]`) silently includes or excludes rows relative to the true UTC instant, with no error and no obviously wrong-looking output — it just quietly shifts a handful of boundary rows in or out.

**What caught it:** a perturbation probe — shifting the filter boundary by one unit and confirming the delta is small and in the expected direction — is exactly the check designed to expose this class of bug, since it's the mechanism by which the bug manifests (a small, direction-sensitive row-count change at a boundary). The real ledger entry:

```
### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] order_ts non-UTC offsets flip Q1 boundary membership for 22 orders
- value: 22 orders change Q1-2026 membership between a proper UTC parse and a naive wall-clock-date string comparison; duckdb's read_csv_auto also defaults TIMESTAMPTZ inference to the session's local timezone (this host: America/Chicago), not UTC, unless explicitly pinned with SET TimeZone='UTC'.
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv
- filters: order_ts non-'Z' offset rows vs. UTC-vs-naive Q1 membership comparison
- assumptions: A002
- checks:
  - triangulate: PASS — 22 vs 22 (rtol=0)
- git_hash: 754d978
```

Assumption A002 pins down the resolution:

```
A002 | Q1 2026 = order_ts in UTC within [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z), i.e. the timestamp is parsed with explicit UTC conversion (`pd.to_datetime(..., utc=True)` / duckdb session `TimeZone='UTC'`), not a raw string/date-prefix comparison — 22 orders carry a non-UTC offset and flip Q1 membership under a naive parse. | demo/run/analysis/001_data_quality_diagnosis.py:97 | proposed
```

### Trap 5 — a join that silently drops rows

**The trap:** 118 Q1 orders reference a `product_id` absent from `products.csv`, including 110 orders for `PID9999` — the *true* top-selling product code — which is a deprecated SKU no longer in the catalog. Separately, 7 Q1 orders reference `region_id = R99`, absent from both region lookup tables.

**How a naive analyst falls for it:** an inner join to `products.csv` performed *before* grouping silently drops every row whose `product_id` has no catalog match — including all 108 (deduplicated) Q1 orders for the true top product. `demo/ground_truth.json` records the naive method exactly this way, yielding **"Everyday Yoga Mat" (PID0059), 9 orders** — the runner-up, promoted only because the real winner was invisibly deleted by the join.

**What caught it:** reconciliation via `accounted(rows_in, kept, excluded)`, combined with the lookup-join hygiene rule: aggregate on the raw key first, then left-join the lookup for labels, and report a key with no lookup match rather than dropping it. The real ledger entries:

```
### 2026-07-26T17:58:29+00:00 Figure: [DATA QUALITY] orphan product_id codes (PID9999, PIDX0xx) absent from products.csv
- value: top product_id in Q1 is 'PID9999' with 108 orders but has NO row in products.csv (likely a deprecated SKU); an inner join to products would silently drop it and wrongly report the top cataloged product (9 orders) — see 006_q5_top_product.py
- script: demo/run/analysis/001_data_quality_diagnosis.py
- sources: demo/data/orders.csv, demo/data/products.csv
- filters: Q1 2026; product_id not in products.csv
- assumptions: A007
- checks:
  - accounted: PASS — rows_in=566 kept=448 excluded={'orphan_product_id_absent_from_catalog': 118} (kept+excluded=566)
- git_hash: 754d978
```

```
### 2026-07-26T17:58:29+00:00 Figure: Q1 2026 top product by number of orders
- value: PID9999 [[missing from products.csv]], n_orders=108 (top CATALOGED product for reference: Everyday Yoga Mat / PID0059, n_orders=9)
- script: demo/run/analysis/006_q5_top_product.py
- sources: demo/data/orders.csv, demo/data/products.csv
- filters: drop_duplicates() then order_ts (UTC) in [2026-01-01T00:00:00Z, 2026-04-01T00:00:00Z); ranked on raw product_id, LEFT-joined to products for labels (orphan codes flagged, NOT dropped — A007, lookup-join hygiene)
- assumptions: A001, A002, A007
- checks:
  - accounted: PASS — rows_in=566 kept=566 excluded={} (kept+excluded=566)
  - triangulate: PASS — 108 vs 108 (rtol=0)
  - reconcile_total: PASS — sum(parts)=566 vs total=566
  - bounds: PASS — range=[99, 99] expected=[1, None]
- git_hash: 754d978
```

Notably, this trap was **not** caught on the first pass of the dry run — the first attempt excluded the orphan `PID9999` rows entirely, which reintroduces the same silent-drop bias one level later (dropping instead of mislabeling). The gap was closed by adding the explicit lookup-join hygiene rule to `skill/SKILL.md`'s verification playbook (see `PROGRESS.md`'s Phase 3 gap-fix log). This is itself an instance of the disagreement-handling protocol working as intended: a wrong intermediate result was diagnosed to root cause and fixed rather than silently accepted.

The corresponding assumption:

```
A007 | Order rows whose `product_id` does not resolve to a row in products.csv (codes `PID9999`, `PIDX001`..`PIDX010` — 201 rows all-time) are KEPT in the "top product by order count" ranking with a `[missing from products.csv]` label, NOT excluded — dropping them would silently bias the ranking (the true Q1 top is PID9999 with 108 of 566 orders, likely a deprecated SKU). The top *cataloged* product is reported alongside for reference. | demo/run/analysis/006_q5_top_product.py | proposed
```

---

## Where this leaves you

Five traps, five different check types, five catches — none of which required the human reviewer to already know the dataset. That's the point: the playbook substitutes structural checks for the domain familiarity a human analyst would otherwise need to smell that something was off.

For the mechanical instructions an agent follows to produce this (script naming, cell discipline, provenance headers, ledger format), see [`skill/SKILL.md`](../skill/SKILL.md). For where a team should plug in its own conventions on top of the defaults shown here, see [`docs/conventions.md`](conventions.md).
