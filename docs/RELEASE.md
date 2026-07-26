# Release checklist — verifiable-data-analyst

Task 4.4 is a `[HUMAN]` task: publishing a repo, pushing tags, and announcing
require your accounts and judgment. The loop has prepared everything below to
the point where only your action remains. Steps marked **[you]** are yours to
run; everything else is already done and verified in the repo.

## v0.1.0 — core skill (Phases 0–4)

Pre-flight (already green in this repo):

- [x] `pip install -e ".[dev]"` succeeds
- [x] `pytest -q` → all tests pass (bare invocation, as CI runs)
- [x] `ruff check .` → clean
- [x] CI workflow present (`.github/workflows/ci.yml`, py 3.10 + 3.12)
- [x] `SKILL.md` complete and self-contained (< 400 lines)
- [x] Demo generates deterministically and the blind dry run catches all 5 planted traps, matching ground truth on all 5 questions
- [x] README, `docs/methodology.md`, `docs/conventions.md` written from real demo output (no fabricated examples)
- [x] LICENSE = Apache-2.0

Your steps:

1. **[you]** Create the GitHub repo and add the remote:
   ```
   git remote add origin git@github.com:maharjanjenish/verifiable-data-analyst.git
   git push -u origin main
   ```
2. **[you]** Confirm CI goes green on GitHub (the Actions tab).
3. **[you]** Make the repo public (Settings → General → Danger Zone → Change visibility), after a last skim for anything you don't want public.
4. **[you]** Tag and push the release (the loop will create the local tag `v0.1.0` at the final commit; you push it):
   ```
   git push origin v0.1.0
   ```
   Then draft a GitHub Release from the tag; suggested notes below.
5. **[you]** Announce. Suggested one-liner:
   > verifiable-data-analyst — a Claude Code skill that forces AI-assisted data analysis to be auditable: every reported number traces to a saved, re-runnable script with provenance, key figures are triangulated two independent ways, and an audit ledger accumulates. Ships with a synthetic demo whose 5 planted data-quality traps the skill catches end to end.

### Suggested v0.1.0 release notes

> **verifiable-data-analyst v0.1.0** — the verifiable data-analysis skill.
>
> Changes an analysis agent's default behavior so results are auditable and
> reproducible: saved script per number, provenance headers, triangulation of
> key figures, profile-before-analyze, an explicit assumption register, and an
> audit ledger. Includes generic helper scripts (profiling, checks, ledger,
> notebook execution) and a deterministic demo with planted traps as proof
> (see `demo/run/LEDGER.md`).

## v0.2.0 — live workspace viewer (Phase 5)

- [x] `viewer/build.py` renders the workspace (ledger, assumptions, executed notebooks) to static HTML
- [x] `viewer/serve.py` serves it locally with auto-refresh
- [x] SKILL.md documents starting the viewer for live visibility
- [x] Live dry-run walkthrough in `docs/viewer.md`

Your steps: repeat steps 4–5 above with tag `v0.2.0` once you're ready to
publish the viewer layer.

## Personalization before team rollout (Task 4.3)

`docs/conventions.md` lists the four decision points a team should settle when
adopting the skill (script naming, ledger location, assumption-register
location, stakeholder-summary format) with the shipped defaults. Review and
adjust those to your team's conventions before wider rollout.
