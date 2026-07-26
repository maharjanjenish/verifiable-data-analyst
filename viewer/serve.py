#!/usr/bin/env python
"""Serve a verifiable-data-analyst workspace viewer locally, rebuilding on change.

Opens one static site (built by viewer/build.py) over the stdlib http.server
and watches the workspace's ledger, assumption register, and analysis scripts;
when any change, it rebuilds the site. Combined with the meta-refresh tag that
build.py injects, an open browser tab updates within a few seconds — so you can
watch the agent's notebook grow cell by cell as it works.

Usage:
    python viewer/serve.py [workspace] [--port N]

`workspace` defaults to ".". For the frozen demo:  python viewer/serve.py demo/run
"""

from __future__ import annotations

import os
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Allow `python viewer/serve.py` (script mode puts viewer/ on sys.path[0]).
if sys.path and os.path.basename(os.path.abspath(sys.path[0])) == "viewer":
    sys.path[0] = os.getcwd()

from viewer.build import build  # noqa: E402

OUT_DIR = "viewer/site"
POLL_SECONDS = 1.0


def _watch_targets(workspace: Path) -> list[Path]:
    targets = [workspace / "LEDGER.md", workspace / "ASSUMPTIONS.md"]
    analysis = workspace / "analysis"
    if analysis.exists():
        targets.extend(analysis.rglob("*.py"))
        executed = analysis / "executed"
        if executed.exists():
            targets.extend(executed.glob("*.ipynb"))
    return targets


def _snapshot(workspace: Path) -> dict[str, float]:
    snap: dict[str, float] = {}
    for p in _watch_targets(workspace):
        try:
            snap[str(p)] = p.stat().st_mtime
        except OSError:
            continue
    return snap


def _watch_loop(workspace: str, out: str, stop: threading.Event) -> None:
    ws = Path(workspace)
    last = _snapshot(ws)
    while not stop.is_set():
        time.sleep(POLL_SECONDS)
        now = _snapshot(ws)
        if now != last:
            last = now
            try:
                build(workspace, out)
                print("[viewer] workspace changed — rebuilt")
            except Exception as exc:  # keep serving even if a build hiccups
                print(f"[viewer] rebuild failed: {exc}")


def serve(workspace: str = ".", port: int = 8000, out: str = OUT_DIR) -> None:
    build(workspace, out)
    stop = threading.Event()
    watcher = threading.Thread(target=_watch_loop, args=(workspace, out, stop), daemon=True)
    watcher.start()

    handler = partial(SimpleHTTPRequestHandler, directory=out)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"[viewer] serving {out} at http://127.0.0.1:{port}  (workspace: {workspace})")
    print("[viewer] Ctrl-C to stop")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[viewer] stopping")
    finally:
        stop.set()
        httpd.server_close()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    port = 8000
    if "--port" in argv:
        i = argv.index("--port")
        port = int(argv[i + 1])
        del argv[i : i + 2]
    workspace = argv[0] if argv else "."
    serve(workspace, port=port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
