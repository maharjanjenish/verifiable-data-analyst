# The live workspace viewer

The viewer turns the audit trail into something you can *watch* while the agent
works, instead of reviewing only after the fact. It is deliberately small:
`viewer/build.py` renders the files that already exist (the ledger, the
assumption register, the executed notebooks) into a static, auto-refreshing
site, and `viewer/serve.py` serves it and rebuilds when those files change. The
files are the product; the viewer just renders them.

## Running it

```
python viewer/serve.py demo/run        # watch the frozen demo workspace
python viewer/serve.py .                # watch a live analysis (from its root)
```

Open the printed `http://127.0.0.1:8000`. Every page carries a 3-second
`meta refresh`, and the server's watch loop rebuilds whenever anything under
`analysis/`, `LEDGER.md`, or `ASSUMPTIONS.md` changes — so as the agent writes a
script, executes it to a notebook (Session contract, rule 7), and appends a
ledger entry, the browser reflects it within a few seconds without a manual
reload.

To render the site once without serving:

```
python viewer/build.py demo/run        # writes viewer/site/index.html + one page per notebook
```

## What the demo workspace actually renders

Building `demo/run` produces `viewer/site/index.html` plus eleven per-notebook
pages (`nb_000_profile_orders.html` … `nb_007_ledger_entries.html`). The index
has three sections; the content below is what the generator actually emits from
the frozen demo, not a mock-up.

### Audit ledger (9 entries)

Rendered figure-by-figure, with each check line coloured green (PASS) or red
(FAIL). Data-quality findings get a distinct amber left-border; reported figures
a blue one. All five stakeholder answers appear:

- **Q1 2026 total NET revenue** — value `84429.00`, backed by triangulate /
  reconcile_total / bounds checks, all PASS.
- **Q1 2026 region with highest gross revenue** — Middle East & Africa (R06).
- **Q1 2026 distinct customers with >=1 order** — 449.
- **Q1 2026 overall refund rate** — 11.59%.
- **Q1 2026 top product by number of orders** — `PID9999 [missing from
  products.csv], n_orders=108`, with the top *cataloged* product shown for
  reference and an `accounted` check proving the label left-join dropped nothing.

### Every planted trap is visible as a caught finding

The four `[DATA QUALITY]` ledger cards on the index correspond directly to the
planted traps, so a reviewer sees each catch without opening a notebook:

| Rendered ledger card | Trap it caught |
|----------------------|----------------|
| `[DATA QUALITY] exact duplicate rows in orders.csv and refunds.csv` | Trap 1 — duplicate rows (two `accounted` PASS checks) |
| `[DATA QUALITY] regions_v1.csv is a stale/incomplete region lookup` | Trap 2 — lookalike stale table |
| `[DATA QUALITY] order_ts non-UTC offsets flip Q1 boundary membership for 22 orders` | Trap 4 — timezone / date boundary |
| `[DATA QUALITY] orphan product_id codes (PID9999, PIDX0xx) absent from products.csv` | Trap 5 — join that silently drops rows |

Trap 3 (gross-vs-net ambiguity) shows up in the **assumption register** section
rather than as a data-quality card: assumption **A005** ("NET revenue = gross
`amount` minus deduplicated refunds …") is the explicit, human-vetoable choice
that resolves it, exactly as the methodology intends.

### Assumption register (7 assumptions)

Rendered as a table with a colour-coded status badge per row. In the frozen demo
all seven (A001–A007) show the amber **proposed** badge — the honest state,
because the blind dry run had no live stakeholder to ratify them. When a human
later confirms one, re-running with its status changed to `confirmed` flips the
badge to green on the next refresh.

### Analysis notebooks (11)

Each executed notebook is listed with a run-status indicator and links to its own
full HTML page (converted with nbconvert), where every cell and its embedded
intermediate output — provenance prints, dataframe `.head()`s, `CheckResult`
displays — is browsable. In the demo all eleven show **✓ ok**; a notebook with
an errored cell would instead show **✗ failed cell** and the failing cell would
be visible on its page.

## Watching a detection happen live

Because notebooks are re-executed the moment their script changes, a live run
shows a trap being caught in real time. Re-running just the profiling and
diagnosis slice of the demo with the viewer open, you would watch, within a few
seconds of each step: `nb_000_profile_orders` appear and its provenance/grain
cell reveal the duplicate `order_id`s; then the
`[DATA QUALITY] exact duplicate rows …` card materialise in the ledger section
with its two green `accounted` checks; then the region, timezone, and missing-SKU
findings follow as scripts 001–006 execute. The page you are reading was written
against the actual `viewer/site/` output described above.
