#!/usr/bin/env python
"""Execute jupytext percent-format `.py` analysis scripts into `.ipynb` notebooks.

Usage:
    python helpers/run_nb.py <file-or-glob> [<file-or-glob> ...]

Examples:
    python helpers/run_nb.py analysis/014_revenue_by_region.py
    python helpers/run_nb.py "analysis/*.py"

Each input `.py` is read via jupytext, executed via nbclient, and written
with embedded outputs to `<parent>/executed/<name>.ipynb` (so
`analysis/014_x.py` produces `analysis/executed/014_x.ipynb`). Fails
loudly — a non-zero exit code and a raised `CellExecutionError` — on any
cell error; see skill/SKILL.md, section "Session contract", rule 7.
"""

from __future__ import annotations

import glob
import sys
import time
from pathlib import Path

import jupytext
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError


def resolve_paths(args: list[str]) -> list[Path]:
    """Expand an explicit list of files and/or glob patterns into a de-duped path list."""
    paths: list[Path] = []
    for arg in args:
        matches = sorted(Path(p) for p in glob.glob(arg))
        if matches:
            paths.extend(matches)
        elif Path(arg).exists():
            paths.append(Path(arg))
        else:
            raise FileNotFoundError(f"no files matched: {arg}")

    seen: set[Path] = set()
    unique: list[Path] = []
    for p in paths:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def execute_one(path: Path) -> tuple[float, int, Path]:
    """Execute one percent-format `.py` file, writing the executed notebook alongside it.

    Returns `(duration_seconds, cell_count, out_path)`. Raises
    `nbclient.exceptions.CellExecutionError` if any cell errors — the
    partially-executed notebook is still written first so the failure
    point is inspectable.
    """
    notebook = jupytext.read(path)
    cell_count = len(notebook.cells)
    client = NotebookClient(
        notebook,
        kernel_name="python3",
        resources={"metadata": {"path": str(Path.cwd())}},
    )

    out_dir = path.parent / "executed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{path.stem}.ipynb"

    start = time.monotonic()
    try:
        client.execute()
    finally:
        duration = time.monotonic() - start
        jupytext.write(notebook, out_path, fmt="ipynb")

    return duration, cell_count, out_path


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("usage: python helpers/run_nb.py <file-or-glob> [...]", file=sys.stderr)
        return 2

    paths = resolve_paths(argv)

    any_failed = False
    for path in paths:
        try:
            duration, cell_count, out_path = execute_one(path)
            print(f"[run_nb] ok     {path} ({duration:.2f}s, {cell_count} cells) -> {out_path}")
        except CellExecutionError as exc:
            any_failed = True
            first_line = str(exc).splitlines()[0] if str(exc) else "cell execution error"
            print(f"[run_nb] FAILED {path} — {first_line}", file=sys.stderr)

    return 1 if any_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
