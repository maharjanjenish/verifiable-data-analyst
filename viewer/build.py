#!/usr/bin/env python
"""Render a verifiable-data-analyst workspace to static HTML in `viewer/site/`.

The files are the product; this viewer just renders them. It reads the audit
ledger, the assumption register, and the executed notebooks that already exist
in a workspace and produces a small, self-contained, auto-refreshing static
site — no web framework, no build step, no external assets.

Usage:
    python viewer/build.py [workspace] [--out DIR]

`workspace` defaults to ".". For the frozen demo:  python viewer/build.py demo/run
"""

from __future__ import annotations

import os
import sys
from html import escape
from pathlib import Path

# Allow `python viewer/build.py` (script mode puts viewer/ on sys.path[0]).
if sys.path and os.path.basename(os.path.abspath(sys.path[0])) == "viewer":
    sys.path[0] = os.getcwd()

from helpers import ledger  # noqa: E402

REFRESH_SECONDS = 3

STYLE = """
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
body { font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
       margin: 0; background: #0f1115; color: #e6e6e6; }
main { max-width: 1000px; margin: 0 auto; padding: 24px; }
h1 { font-size: 22px; margin: 0 0 4px; }
h2 { font-size: 17px; margin: 32px 0 12px; border-bottom: 1px solid #2a2f3a; padding-bottom: 6px; }
.sub { color: #9aa4b2; font-size: 13px; margin: 0 0 8px; }
.entry { background: #171a21; border: 1px solid #262b36; border-radius: 8px;
         padding: 14px 16px; margin: 12px 0; }
.entry.dq { border-left: 4px solid #d9a441; }
.entry.discrepancy { border-left: 4px solid #d95c5c; }
.entry.figure { border-left: 4px solid #4a90d9; }
.figname { font-weight: 600; font-size: 15px; }
.value { font-size: 15px; margin: 6px 0; }
.meta { color: #9aa4b2; font-size: 12.5px; margin: 2px 0; word-break: break-word; }
.meta code { color: #c9d3e0; }
.checks { margin: 8px 0 0; padding: 0; list-style: none; }
.checks li { font-size: 12.5px; padding: 2px 0; font-family: ui-monospace, monospace; }
.pass { color: #5cb87a; }
.fail { color: #e06666; font-weight: 600; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #262b36;
         vertical-align: top; }
th { color: #9aa4b2; font-weight: 600; }
.badge { display: inline-block; padding: 1px 8px; border-radius: 10px;
         font-size: 11.5px; font-weight: 600; }
.proposed { background: #3a2f14; color: #e6c069; }
.confirmed { background: #14361f; color: #74d18e; }
.vetoed { background: #3a1616; color: #e07a7a; }
.nb { display: flex; justify-content: space-between; align-items: center;
      background: #171a21; border: 1px solid #262b36; border-radius: 8px;
      padding: 10px 14px; margin: 8px 0; text-decoration: none; color: #e6e6e6; }
.nb:hover { border-color: #4a90d9; }
.nb .ok { color: #5cb87a; } .nb .bad { color: #e06666; font-weight: 600; }
a { color: #6aa9e0; }
.back { display: inline-block; margin-bottom: 16px; }
"""


def _refresh_meta() -> str:
    return f'<meta http-equiv="refresh" content="{REFRESH_SECONDS}">'


def _page(title: str, body: str) -> str:
    return (
        f"<!doctype html><html><head><meta charset='utf-8'>{_refresh_meta()}"
        f"<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{escape(title)}</title><style>{STYLE}</style></head>"
        f"<body><main>{body}</main></body></html>"
    )


def _render_ledger(workspace: Path) -> str:
    path = workspace / "LEDGER.md"
    if not path.exists():
        return "<p class='sub'>No LEDGER.md yet.</p>"
    entries = ledger.read(path)
    if not entries:
        return "<p class='sub'>Ledger is empty.</p>"
    out = [f"<p class='sub'>{len(entries)} entries</p>"]
    for e in entries:
        fig = e.figure
        cls = "figure"
        if fig.startswith("[DATA QUALITY]"):
            cls = "dq"
        elif fig.startswith("[DISCREPANCY]") or "DISCREPANCY" in fig:
            cls = "discrepancy"
        checks_html = ""
        for c in e.checks:
            level = "fail" if "FAIL" in c else "pass"
            checks_html += f"<li class='{level}'>{escape(c)}</li>"
        out.append(
            f"<div class='entry {cls}'>"
            f"<div class='figname'>{escape(fig)}</div>"
            f"<div class='value'>{escape(str(e.value))}</div>"
            f"<div class='meta'>script: <code>{escape(e.script)}</code></div>"
            f"<div class='meta'>sources: {escape(e.sources)}</div>"
            f"<div class='meta'>filters: {escape(e.filters)}</div>"
            f"<div class='meta'>assumptions: {escape(e.assumptions)}</div>"
            f"<ul class='checks'>{checks_html}</ul>"
            f"<div class='meta'>{escape(e.timestamp)} · {escape(e.git_hash or '')}</div>"
            f"</div>"
        )
    return "\n".join(out)


def _render_assumptions(workspace: Path) -> str:
    path = workspace / "ASSUMPTIONS.md"
    if not path.exists():
        return "<p class='sub'>No ASSUMPTIONS.md yet.</p>"
    rows = []
    for line in path.read_text().splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 4:
            continue
        if cells[0] in ("ID", "----") or set(cells[0]) <= {"-", ":"}:
            continue
        aid, statement, encoded, status = cells[0], cells[1], cells[2], cells[3]
        badge = status.lower()
        if badge not in ("proposed", "confirmed", "vetoed"):
            badge = "proposed"
        rows.append(
            f"<tr><td>{escape(aid)}</td><td>{escape(statement)}</td>"
            f"<td><code>{escape(encoded)}</code></td>"
            f"<td><span class='badge {badge}'>{escape(status)}</span></td></tr>"
        )
    if not rows:
        return "<p class='sub'>No assumptions recorded.</p>"
    return (
        "<table><thead><tr><th>ID</th><th>Statement</th><th>Encoded in</th>"
        "<th>Status</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
    )


def _notebook_failed(nb_path: Path) -> bool:
    """True if any code cell in the executed notebook has an error output."""
    import json

    try:
        nb = json.loads(nb_path.read_text())
    except (ValueError, OSError):
        return False
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        for out in cell.get("outputs", []):
            if out.get("output_type") == "error":
                return True
    return False


def _convert_notebooks(workspace: Path, out_dir: Path) -> list[tuple[str, str, bool]]:
    """Convert each executed .ipynb to a standalone HTML page. Returns (name, href, failed)."""
    executed = workspace / "analysis" / "executed"
    results: list[tuple[str, str, bool]] = []
    if not executed.exists():
        return results
    from nbconvert import HTMLExporter

    exporter = HTMLExporter()
    for nb_path in sorted(executed.glob("*.ipynb")):
        name = nb_path.stem
        failed = _notebook_failed(nb_path)
        body, _ = exporter.from_filename(str(nb_path))
        # Inject auto-refresh + a back link so the notebook page also stays live.
        body = body.replace(
            "<head>",
            f"<head>{_refresh_meta()}", 1,
        )
        href = f"nb_{name}.html"
        (out_dir / href).write_text(body)
        results.append((name, href, failed))
    return results


def _render_notebooks(nbs: list[tuple[str, str, bool]]) -> str:
    if not nbs:
        return "<p class='sub'>No executed notebooks yet.</p>"
    out = [f"<p class='sub'>{len(nbs)} notebooks</p>"]
    for name, href, failed in nbs:
        status = (
            "<span class='bad'>✗ failed cell</span>" if failed
            else "<span class='ok'>✓ ok</span>"
        )
        out.append(f"<a class='nb' href='{escape(href)}'><span>{escape(name)}</span>{status}</a>")
    return "\n".join(out)


def build(workspace: str = ".", out: str = "viewer/site") -> str:
    """Render the workspace to static HTML. Returns the path to index.html."""
    ws = Path(workspace)
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)

    nbs = _convert_notebooks(ws, out_dir)
    body = (
        f"<h1>verifiable-data-analyst workspace</h1>"
        f"<p class='sub'>{escape(str(ws.resolve()))} · auto-refreshes every {REFRESH_SECONDS}s</p>"
        f"<h2>Audit ledger</h2>{_render_ledger(ws)}"
        f"<h2>Assumption register</h2>{_render_assumptions(ws)}"
        f"<h2>Analysis notebooks</h2>{_render_notebooks(nbs)}"
    )
    index = out_dir / "index.html"
    index.write_text(_page("verifiable-data-analyst workspace", body))
    return str(index)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    out = "viewer/site"
    if "--out" in argv:
        i = argv.index("--out")
        out = argv[i + 1]
        del argv[i : i + 2]
    workspace = argv[0] if argv else "."
    index = build(workspace, out)
    print(f"[viewer] built {index}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
