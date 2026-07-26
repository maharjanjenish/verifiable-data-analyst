# Progress

Skill name (0.1): **verifiable-data-analyst** (originally `analysis-auditor`; renamed by human post-build — "auditable data analyst" framing, matching the repo's "verifiable" language).
Loop mode: Opus drives + Sonnet implements; stop at every phase gate.

## Scratch (current task plan)

Mode: FULL AUTONOMOUS (human requested build-everything, no gate stops). [HUMAN] tasks 4.3/4.4 handled with sensible defaults + release checklist instead of stopping.

Verify toolchain: `./.venv/bin/python -m pytest -q` and `./.venv/bin/ruff check .` (persistent gitignored venv).

### Helper API contract (SKILL.md depends on these — Phase 2 MUST match exact signatures):
- `helpers/checks.py`: `triangulate(a, b, rtol=1e-6)`, `reconcile_total(parts, total, rtol=1e-9)`, `bounds(series, lo, hi)`, `accounted(rows_in, kept, excluded: dict)` — each returns `CheckResult(name, passed, values, message)`; can append to ledger.
- `helpers/profile.py`: profiles CSV/parquet (via duckdb) and DataFrames; emits `docs_profile_<source>.md`.
- `helpers/ledger.py`: append/read/validate LEDGER.md; validation rejects entries missing script path or checks.
- `helpers/run_nb.py <file|glob>`: jupytext+nbclient execute .py -> analysis/executed/*.ipynb; fail loudly on cell error; one-line status per nb.
- Ledger entry format + ASSUMPTIONS.md table format: see skill/SKILL.md (templates in 2.4 must match).

## Log
- [x] 0.1 Skill name confirmed: analysis-auditor. Deviation: none.
- [x] 0.2 Repo scaffold: pyproject (helpers installable pkg), Apache-2.0 LICENSE, .gitignore, one-paragraph README. Deviation: none.
- [x] 0.3 skill/SKILL.md frontmatter + 7 empty Phase-1 section headers with placeholders. Deviation: none.
- [x] 0.4 pytest+ruff config, smoke test, CI (py 3.10/3.12). Deviation: created persistent .venv (gitignored) for stable loop verification since system python lacked pytest/ruff.

- [x] 1.1 Session contract. Deviation: none.
- [x] 1.2 Data intake protocol. Deviation: none.
- [x] 1.3 Assumption register. Deviation: tightened surfacing trigger to "before next code cell" (Opus review).
- [x] 1.4 Verification playbook (core). Deviation: none.
- [x] 1.5 Audit ledger. Deviation: none.
- [x] 1.6 Session end / resume protocol. Deviation: none.
- [x] 1.7 Disagreement handling. Deviation: Opus rewrote reconciliation + disagreement worked examples that were internally inconsistent (grand-total mismatch; join-direction contradiction) into consistent refund-fan-out story.

## Gate: Phase 0 — PASSED
- `pip install -e ".[dev]"` succeeds; `pytest -q` → 1 passed; `ruff check .` → clean. Skill folder loads.

## Gate: Phase 1 — PASSED
- skill/SKILL.md complete, self-contained, 277 lines (< 400). All 7 sections operational with worked micro-examples. Helper API contract extracted for Phase 2.

- [x] 2.1 helpers/profile.py (CSV/parquet via duckdb + DataFrame; emits docs_profile_*.md). Tested.
- [x] 2.2 helpers/checks.py (triangulate/reconcile_total/bounds/accounted -> CheckResult). Deviation: bounds is NaN-blind (acceptable; nulls are profiling's job). Tested w/ hand-computed fixtures.
- [x] 2.3 helpers/ledger.py (append/read/validate/parse; append() enforces validation at write time). Tested.
- [x] 2.4 templates/ (LEDGER.md, ASSUMPTIONS.md, script_header.py — valid percent-format).
- [x] 2.5 helpers/run_nb.py (jupytext+nbclient -> analysis/executed/*.ipynb; fails loudly; per-nb status). Tested.

## Gate: Phase 2 — PASSED
- 54 tests pass, ruff clean. Opus hand-verified checks.py logic + ledger validate/append against SKILL.md call patterns via integration smoke (numpy scalars, ISO-date bounds, write-time validation). Helper signatures match the Phase-1 contract exactly.

- [x] 3.1 Demo generator (seeded, deterministic). 5 traps planted + documented in demo/TRAPS.md; ground_truth.json for 5 Qs. Opus INDEPENDENTLY recomputed Q1/Q3/Q4/Q5 from raw CSVs — all match ground truth exactly. 82 tests pass.
- [x] 3.2 Dry run: fresh Sonnet agent, SKILL.md-only, produced demo/run/ (11 numbered scripts + executed notebooks, ASSUMPTIONS.md, LEDGER.md). Caught 4/5 traps cleanly; Q1/Q2/Q3/Q4 matched ground truth on first pass.
- [x] 3.3 Gap-fix cycle. THREE fixes recorded:
      (1) run_nb.py: `python helpers/run_nb.py` crashed — helpers/profile.py shadows stdlib `profile`. Fixed by sanitizing sys.path[0] in run_nb.py; SKILL.md's documented command now works.
      (2) SKILL.md: added "lookup-join hygiene" rule to Verification playbook §2 (rank on raw key, LEFT-join for labels, flag missing keys, never drop from ranking) — the dry run had excluded orphan PID9999 (reintroducing silent-drop bias). Re-ran Q5 → now correctly reports PID9999/108 matching ground truth.
      (3) Made demo ledger regenerable: moved Q5 corrections into source script 007 (not hand-edited into generated LEDGER.md); regenerated ledger from scratch (9 entries, no dups, validates clean).
      Also: ruff per-file-ignores for notebook-style analysis .py; exclude generated .ipynb from lint.
- [x] 3.4 Demo run frozen as the worked example (demo/run/). All 5 answers match ground truth; all 5 traps → caught checks in ledger.

## Gate: Phase 3 — PASSED
- Demo is the proof: fresh-agent dry run following ONLY SKILL.md caught all 5 planted traps (after 1 instruction gap-fix) and all 5 final answers match generator ground truth. Full analysis/ re-runs top-to-bottom reproducibly. 82 tests, ruff clean.

- [x] 4.1 README (problem, 7 pillars, install for Claude Code + generic agents, demo proof w/ verbatim ledger quote, quickstart). Real numbers only.
- [x] 4.2 docs/methodology.md (5 check types explained + trap-by-trap walkthrough w/ verbatim ledger/assumption quotes).
- [x] 4.3 docs/conventions.md (4 personalization plug-in points + shipped defaults). Handled autonomously (defaults = what ships).
- [x] 4.4 docs/RELEASE.md checklist prepared. Deviation: [HUMAN] publish/tag/announce steps documented for the human; v0.1.0 tag applied locally at final commit.
- FIX: CI ran bare `pytest` which failed to import `demo` — added `pythonpath=["."]` to pytest config so bare pytest (CI) + `python -m pytest` both pass.

## Gate: Phase 4 — PASSED
- Docs written from real demo output (no fabrication, grep-verified). Install paths for both Claude Code and generic agents. CI now green under bare pytest. ruff clean.

- [x] 5.1 viewer/build.py (index: ledger + assumptions + notebooks; per-notebook nbconvert HTML; FAIL/PASS + DQ flagged; meta-refresh). Deviation: built by Opus directly (Phase-5 subagent hit session limit before writing anything).
- [x] 5.2 viewer/serve.py (stdlib http.server + mtime watch loop + rebuild). Smoke-tested: serves demo/run index live.
- [x] 5.3 SKILL.md "Live workspace viewer" section (start viewer; incremental re-exec already covered by session-contract rule 7). SKILL.md now 299 lines (<400).
- [x] 5.4 docs/viewer.md walkthrough referencing REAL generated pages (9 ledger figures, 4 DQ cards mapping to traps 1/2/4/5, trap 3 via assumption A005, 7 proposed assumptions, 11 ok notebooks).
- 3 new viewer tests (tests/test_viewer.py). Total 85 tests pass; ruff clean.

## Gate: Phase 5 — PASSED
- Watching a demo build renders every step + intermediate result in the browser; all planted-trap detections visible as ledger cards / assumption. Static HTML + auto-refresh, stdlib only, no framework.

## PROJECT COMPLETE — all phases 0–5 passed.
- v0.1.0 (core skill, Phases 0–4) + v0.2.0 (viewer, Phase 5) tagged locally. Human-only release steps in docs/RELEASE.md.

Post-build request from human: build a VISUAL EXPLAINER of the project (Artifact) after the loop finishes.
