# verifiable-data-analyst

A Claude Code skill (portable to any instruction-following agent) that forces AI-assisted data analysis to be auditable, verifiable, and reproducible.

## The problem

When an agent writes SQL or pandas for you, two things go wrong by default:

- **The verification burden falls entirely on you.** The agent hands you a number. You often don't know the dataset well enough yourself to sanity-check it, the agent explains its process at a level too abstract to actually verify, and there's no cheap way to tell "computed correctly" from "computed confidently."
- **Numbers get orphaned.** The code that produced a figure is frequently never saved — it lived in a scratch cell or a chat turn. Next session, nobody (agent or human) can reproduce it. The number is now just an assertion.

`verifiable-data-analyst` changes an agent's default behavior for the whole analysis session so neither of these happens.

## What the skill enforces

- **Saved script per number** — no figure is reported unless it already exists in a re-runnable file under `analysis/`
- **Provenance on every run** — each script prints its sources, filters, and row counts in/out when executed
- **Triangulation** — any number reaching a stakeholder is computed at least two independent ways (pandas vs. SQL, aggregate vs. sum-of-parts, alternate join path or source) and the two must agree
- **Profile-before-analyze** — every candidate source is profiled first (row count, grain, duplicate-key check, date coverage, null rates, top categories) before it's used to answer anything
- **Explicit assumptions** — semantic choices ("net of refunds", "active = 30-day window") are logged to an assumption register the human can confirm or veto, not buried in a `WHERE` clause
- **Audit ledger** — one entry per reported figure mapping it to its script, sources, filters, assumptions, and check outcomes
- **Watchable notebooks** — every analysis script is executed to an `.ipynb` with outputs embedded immediately after it's written, so the process is inspectable step by step, not just the final answer

See `skill/SKILL.md` for the full, operational instructions — this README is the overview.

## Install

**Claude Code:** copy the `skill/` folder into your user skill directory or a project's local skills:

```bash
cp -r skill ~/.claude/skills/verifiable-data-analyst
# or, project-scoped:
cp -r skill .claude/skills/verifiable-data-analyst
```

Claude Code will pick it up automatically and trigger it on data-analysis tasks (see the `description` in `skill/SKILL.md`'s frontmatter).

**Any other agent:** point it at the instructions directly:

> "Read skill/SKILL.md and follow it for this analysis."

The skill assumes only a filesystem, the ability to run Python/SQL, and an agent that follows written instructions — nothing Claude Code-specific is required.

## See it work

The skill was dry-run against itself: a fresh agent, given **only** `skill/SKILL.md` and a synthetic retail dataset seeded with 5 planted data-quality traps, was asked to answer 5 stakeholder questions. It caught all 5 traps and matched generator ground truth on all 5 answers. The full trace — every script, profile, assumption, and check — is frozen at [`demo/run/`](demo/run/), with [`demo/run/LEDGER.md`](demo/run/LEDGER.md) as the primary proof artifact.

Two real entries from that ledger, quoted verbatim:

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

A naive inner-join analysis would have silently dropped the deprecated SKU `PID9999` and reported "Everyday Yoga Mat" (9 orders) as the top product, missing the real answer (108 orders) entirely. See [`docs/methodology.md`](docs/methodology.md) for the full walkthrough of this and the other 4 planted traps.

## Quickstart — run the demo yourself

Regenerate the synthetic dataset and ground truth:

```bash
python demo/generate.py
```

Then point a fresh agent at `skill/SKILL.md` and give it `demo/data/` plus the 5 stakeholder questions in `demo/data/README.md` — or just read the frozen trace in `demo/run/` to see the finished artifact without re-running anything.

**Dev setup:**

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

## Documentation

- [`skill/SKILL.md`](skill/SKILL.md) — the operational instructions an agent follows
- [`docs/methodology.md`](docs/methodology.md) — why each check type works, plus the trap-by-trap demo walkthrough
- [`docs/conventions.md`](docs/conventions.md) — the personalization points a team should set when adopting the skill

## License

Apache-2.0. See [`LICENSE`](LICENSE).
