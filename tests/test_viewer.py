"""Tests for viewer/build.py — rendering a workspace to static HTML."""

from __future__ import annotations

from pathlib import Path

from viewer.build import build


def test_build_demo_run(tmp_path: Path) -> None:
    out = tmp_path / "site"
    index_path = Path(build("demo/run", str(out)))

    # index.html exists and is under the requested output dir
    assert index_path.exists()
    assert index_path.name == "index.html"
    html = index_path.read_text()

    # real ledger figures are rendered (not invented)
    assert "Q1 2026 total NET revenue" in html
    assert "top product by number of orders" in html

    # a data-quality finding is surfaced
    assert "[DATA QUALITY]" in html

    # assumption register with a status badge is rendered
    assert "badge" in html and "proposed" in html

    # auto-refresh is wired so the browser updates live
    assert 'http-equiv="refresh"' in html


def test_per_notebook_pages(tmp_path: Path) -> None:
    out = tmp_path / "site"
    build("demo/run", str(out))
    nb_pages = list(out.glob("nb_*.html"))
    # every executed demo notebook gets its own browsable HTML page
    assert len(nb_pages) >= 1
    # each page carries the auto-refresh tag too
    assert 'http-equiv="refresh"' in nb_pages[0].read_text()


def test_missing_workspace_is_graceful(tmp_path: Path) -> None:
    # An empty workspace should still build an index (no ledger/notebooks yet).
    out = tmp_path / "site"
    index_path = Path(build(str(tmp_path / "empty_ws"), str(out)))
    assert index_path.exists()
    assert "verifiable-data-analyst workspace" in index_path.read_text()
