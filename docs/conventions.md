# Conventions: the personalization points

`skill/SKILL.md` ships with sensible defaults for every convention below, and the demo run in [`demo/run/`](../demo/run/) follows them exactly — it's a working example of the defaults, not a special case. Most teams can adopt the skill unmodified. This document exists for the handful of decisions a team should make deliberately when adopting the skill, rather than silently inheriting whatever the skill happened to ship with.

For each decision point: the default, where it's configured in the skill, and how to change it.

## (a) Analysis script naming

**Default:** `NNN_short_description.py` under `analysis/`, a zero-padded 3-digit sequential counter assigned in creation order and never reused (e.g. `001_data_quality_diagnosis.py`, `014_revenue_by_region.py`). Profiling scripts always use `000` (with a letter suffix if more than one source needs profiling: `000_profile_orders.py`, `000b_profile_refunds.py`, `000c_profile_products.py`).

**Where it's configured:** Session contract, rule 2, in `skill/SKILL.md` (`## Session contract`). The demo run's `demo/run/analysis/` directory follows this exactly: `000_profile_orders.py`, `000b_profile_refunds.py`, `000c_profile_products.py`, `000d_profile_regions.py`, then `001_data_quality_diagnosis.py` through `007_ledger_entries.py`.

**How to change it:** edit the numbering/naming rule in the Session contract section. Whatever scheme you pick, keep the two properties that make the rest of the skill work: (1) numbers are assigned in strict creation order and never reused, so the ledger's script references stay meaningful as history, and (2) the name alone should be interpretable — an agent (or human) doing `ls analysis/*.py | sort | tail -1` to find the next number, as instructed in the Session contract, should be able to tell what's already been done without opening every file.

## (b) Ledger location and filename

**Default:** `LEDGER.md` at the analysis root (repo root, or the root of the analysis workspace if the skill is used inside a larger repo). One entry per reported figure, appended, never edited in place.

**Where it's configured:** `## Audit ledger` in `skill/SKILL.md`, and the entry format/schema is defined there. The actual read/append/validate logic — which enforces that no entry is missing a script path or a check — lives in `helpers/ledger.py`; the file location is a plain path constant an agent is instructed to write to, not a hardcoded value inside the helper. The template for a fresh ledger is `templates/LEDGER.md`.

**How to change it:** update the path referenced in the `## Audit ledger` and `## Session end / resume protocol` sections of `skill/SKILL.md`, and start from `templates/LEDGER.md` at the new location. If a team runs multiple concurrent analysis workspaces, the sensible variant is one `LEDGER.md` per workspace root (not a single global ledger) — the session-end protocol's reproducibility re-run (`for f in analysis/*.py; do ...`) is scoped to one `analysis/` tree, so the ledger should be scoped the same way.

## (c) Assumption register location

**Default:** `ASSUMPTIONS.md` at the same root as the ledger. One row per assumption, sequential IDs (`A001`, `A002`, ...), status starting `proposed` and moving to `confirmed`/`vetoed` only on explicit human say-so.

**Where it's configured:** `## Assumption register` in `skill/SKILL.md`; the demo run's `demo/run/ASSUMPTIONS.md` is a real example (7 rows, all `proposed` because no live human was available during that dry run — see its opening note). Starting template: `templates/ASSUMPTIONS.md`.

**How to change it:** update the path in the `## Assumption register` and `## Session end / resume protocol` sections. Keep it next to the ledger — the resume protocol reads both together ("Read `LEDGER.md` in full... Read `ASSUMPTIONS.md` in full") and splitting them across directories only adds friction for no benefit. If your team wants a stricter workflow (e.g. assumptions must be confirmed in a tracked review tool rather than "the human says so in conversation"), that's a change to the *status transition rule*, not the file location — edit rule 4 in `## Assumption register`.

## (d) Stakeholder summary format

**Default:** there is no separate stakeholder-summary file baked into the skill's mechanics — the skill is explicit that `LEDGER.md` itself is never abstracted, but it permits "a separate, optional stakeholder-facing summary document [that] may round numbers and simplify language, but it must link back to the ledger entry it summarizes" (`## Audit ledger`, closing paragraph). No default filename or template ships for this because the right level of abstraction is genuinely audience-specific (a Slack recap vs. a slide vs. a written memo).

**Where it's configured:** the permission and constraint live in `## Audit ledger` in `skill/SKILL.md`. There's no helper enforcing the link-back today; it's an instruction, not code.

**How to change it:** if your team wants this standardized, add a short subsection to `skill/SKILL.md` specifying: a fixed filename/location (e.g. `SUMMARY.md` or a per-question doc), the rounding/rendering convention (e.g. "round to 2 significant figures, no raw filter expressions"), and the required link-back format (e.g. a markdown link to the exact `### [timestamp] Figure: ...` heading in `LEDGER.md`, since ledger entries are addressable by that heading). Until you do, treat any stakeholder-facing prose an agent produces as informal — the ledger entry is always the source of truth.

## Why these are decisions, not defaults to just accept

None of the four choices above affect whether the verification playbook works — triangulation, reconciliation, bounds, perturbation, and spot checks all function identically regardless of where the ledger file sits or how scripts are numbered. They're conventions for *findability and consistency across a team*, not correctness. The reason to make them deliberately rather than inherit the shipped defaults is the same reason a team picks a commit message convention: the defaults are fine, but a team that decides together will actually follow whatever it decides.

See [`skill/SKILL.md`](../skill/SKILL.md) for the full mechanics these plug into, and [`docs/methodology.md`](methodology.md) for why the checks built on top of these conventions catch what they catch.
