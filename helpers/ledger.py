"""Append/read/validate `LEDGER.md` entries (see skill/SKILL.md, "Audit ledger").

Entries are appended, never edited in place — a correction is a new entry
that supersedes an old one, with a note in its message. Timestamps and git
hashes are never resolved implicitly at import time: the caller supplies
the timestamp, and `git_short_hash()` is only invoked when explicitly
called (e.g. from `append()`), keeping this module deterministic to test.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_LEDGER_PATH = "LEDGER.md"

_ENTRY_HEADER_RE = re.compile(r"^###\s+(?P<timestamp>\S+)\s+Figure:\s*(?P<figure>.+)$")
_FIELD_RE = re.compile(r"^-\s+(?P<key>[a-zA-Z_]+):\s*(?P<value>.*)$")
_CHECK_LINE_RE = re.compile(r"^\s{2}-\s+(?P<line>.+)$")


@dataclass
class LedgerEntry:
    """One reported-figure entry in LEDGER.md.

    `checks` holds pre-formatted "<check name>: PASS/FAIL — <values>" lines
    (e.g. `CheckResult.to_ledger_line()` with the leading "  - " stripped,
    or any hand-written equivalent) — the ledger format allows arbitrary
    check descriptions, not only `helpers.checks.CheckResult` output.
    """

    timestamp: str
    figure: str
    value: str
    script: str
    sources: str
    filters: str
    assumptions: str = "none"
    checks: list[str] = field(default_factory=list)
    git_hash: str | None = None

    def render(self) -> str:
        """Render this entry as its exact LEDGER.md markdown block."""
        git_hash = self.git_hash if self.git_hash is not None else git_short_hash()
        lines = [
            f"### {self.timestamp} Figure: {self.figure}",
            f"- value: {self.value}",
            f"- script: {self.script}",
            f"- sources: {self.sources}",
            f"- filters: {self.filters}",
            f"- assumptions: {self.assumptions}",
            "- checks:",
        ]
        for check in self.checks:
            lines.append(f"  - {check}")
        lines.append(f"- git_hash: {git_hash}")
        return "\n".join(lines) + "\n"


def git_short_hash(cwd: str | Path | None = None) -> str:
    """Return the short git SHA of HEAD, or "n/a (no repo)" if unavailable."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        )
        sha = result.stdout.strip()
        return sha if sha else "n/a (no repo)"
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return "n/a (no repo)"


def validate(entry_or_file: LedgerEntry | str | Path) -> list[str]:
    """Return a list of validation errors; empty means valid.

    Rejects any entry missing a script path or missing at least one check.
    If given a path, validates every entry parsed from that file and
    prefixes each error with the offending entry's figure name.
    """
    if isinstance(entry_or_file, LedgerEntry):
        errors: list[str] = []
        if not entry_or_file.script or not entry_or_file.script.strip():
            errors.append("missing script path")
        if not entry_or_file.checks:
            errors.append("missing checks (at least one check is required)")
        return errors

    errors = []
    for entry in read(entry_or_file):
        for err in validate(entry):
            errors.append(f"[{entry.figure}] {err}")
    return errors


def append(entry: LedgerEntry, path: str | Path = DEFAULT_LEDGER_PATH) -> None:
    """Validate and append `entry` to the ledger file at `path`.

    Raises `ValueError` if the entry fails validation. Never rewrites or
    edits any existing content — only appends the new block.
    """
    errors = validate(entry)
    if errors:
        raise ValueError(f"invalid ledger entry {entry.figure!r}: {'; '.join(errors)}")

    path = Path(path)
    rendered = entry.render()
    if path.exists() and path.stat().st_size > 0:
        existing = path.read_text()
        if existing.endswith("\n\n"):
            separator = ""
        elif existing.endswith("\n"):
            separator = "\n"
        else:
            separator = "\n\n"
        with path.open("a") as f:
            f.write(separator + rendered)
    else:
        with path.open("w") as f:
            f.write(rendered)


def read(path: str | Path = DEFAULT_LEDGER_PATH) -> list[LedgerEntry]:
    """Parse `LEDGER.md`-formatted content at `path` into `LedgerEntry` objects."""
    path = Path(path)
    if not path.exists():
        return []
    text = path.read_text()
    return parse(text)


def parse(text: str) -> list[LedgerEntry]:
    """Parse LEDGER.md-formatted markdown text into `LedgerEntry` objects."""
    entries: list[LedgerEntry] = []
    lines = text.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        header = _ENTRY_HEADER_RE.match(lines[i])
        if not header:
            i += 1
            continue
        fields: dict[str, str] = {}
        checks: list[str] = []
        i += 1
        in_checks = False
        while i < n and not _ENTRY_HEADER_RE.match(lines[i]):
            line = lines[i]
            if in_checks:
                check_match = _CHECK_LINE_RE.match(line)
                if check_match:
                    checks.append(check_match.group("line"))
                    i += 1
                    continue
                in_checks = False
                continue  # re-process this line as a normal field
            field_match = _FIELD_RE.match(line)
            if field_match:
                key, value = field_match.group("key"), field_match.group("value")
                if key == "checks":
                    in_checks = True
                else:
                    fields[key] = value
            i += 1

        entries.append(
            LedgerEntry(
                timestamp=header.group("timestamp"),
                figure=header.group("figure"),
                value=fields.get("value", ""),
                script=fields.get("script", ""),
                sources=fields.get("sources", ""),
                filters=fields.get("filters", ""),
                assumptions=fields.get("assumptions", "none"),
                checks=checks,
                git_hash=fields.get("git_hash"),
            )
        )
    return entries


def entry_from_check_results(
    *,
    timestamp: str,
    figure: str,
    value: str,
    script: str,
    sources: str,
    filters: str,
    checks: list,
    assumptions: str = "none",
    git_hash: str | None = None,
) -> LedgerEntry:
    """Build a `LedgerEntry` from a list of `helpers.checks.CheckResult` objects.

    Equivalent to appending each result's line one at a time via
    `CheckResult.append_to_ledger`.
    """
    entry = LedgerEntry(
        timestamp=timestamp,
        figure=figure,
        value=value,
        script=script,
        sources=sources,
        filters=filters,
        assumptions=assumptions,
        checks=[],
        git_hash=git_hash,
    )
    for check_result in checks:
        check_result.append_to_ledger(entry)
    return entry
