"""Verification playbook primitives for the verifiable-data-analyst skill.

Small, generic check functions used by analysis scripts to triangulate and
reconcile reported figures (see skill/SKILL.md, "Verification playbook").
Each function returns a `CheckResult` that can be displayed in a notebook
cell and appended to `LEDGER.md` via `helpers.ledger`.

Signatures are load-bearing: skill/SKILL.md's worked examples call these
functions exactly as declared here. Do not change them.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass
class CheckResult:
    """Outcome of a single verification check.

    Attributes:
        name: short check identifier, e.g. "triangulate" or "bounds".
        passed: whether the check passed.
        values: the values compared, kept exact for the ledger.
        message: one-line human-readable summary, e.g. what to print/display.
    """

    name: str
    passed: bool
    values: dict[str, Any]
    message: str

    def __repr__(self) -> str:  # notebook-friendly single-line display
        status = "PASS" if self.passed else "FAIL"
        return f"CheckResult({self.name}: {status} — {self.message})"

    def to_ledger_line(self) -> str:
        """Render as one `- <name>: PASS/FAIL — <message>` ledger bullet."""
        status = "PASS" if self.passed else "FAIL"
        return f"  - {self.name}: {status} — {self.message}"

    def append_to_ledger(self, entry: Any) -> Any:
        """Attach this result's formatted line to a ledger entry.

        `entry` is a `helpers.ledger.LedgerEntry` (or anything exposing a
        mutable `.checks: list[str]` attribute). Appends this result's
        "<name>: PASS/FAIL — <message>" line and returns the entry for
        chaining, e.g. `triangulate(a, b).append_to_ledger(entry)`.
        """
        status = "PASS" if self.passed else "FAIL"
        entry.checks.append(f"{self.name}: {status} — {self.message}")
        return entry


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def triangulate(a: Any, b: Any, rtol: float = 1e-6) -> CheckResult:
    """Compare two independently-computed values (or equal-length sequences).

    Pass if `a` and `b` agree within relative tolerance `rtol`. Accepts a
    pair of scalars, or two equal-length numeric sequences compared
    elementwise (all elementwise pairs must agree for an overall PASS).
    """
    if _is_number(a) and _is_number(b):
        passed = math.isclose(a, b, rel_tol=rtol, abs_tol=rtol)
        return CheckResult(
            name="triangulate",
            passed=passed,
            values={"a": a, "b": b, "rtol": rtol},
            message=f"{a} vs {b} (rtol={rtol})",
        )

    seq_a = list(a)
    seq_b = list(b)
    if len(seq_a) != len(seq_b):
        return CheckResult(
            name="triangulate",
            passed=False,
            values={"a": seq_a, "b": seq_b, "rtol": rtol},
            message=f"length mismatch: len(a)={len(seq_a)} vs len(b)={len(seq_b)}",
        )
    pairwise = [math.isclose(x, y, rel_tol=rtol, abs_tol=rtol) for x, y in zip(seq_a, seq_b)]
    passed = all(pairwise)
    return CheckResult(
        name="triangulate",
        passed=passed,
        values={"a": seq_a, "b": seq_b, "rtol": rtol},
        message=f"{seq_a} vs {seq_b} (rtol={rtol})",
    )


def reconcile_total(parts: Iterable[float], total: float, rtol: float = 1e-9) -> CheckResult:
    """Pass if sum(parts) == total within relative tolerance `rtol`."""
    parts_list = list(parts)
    parts_sum = sum(parts_list)
    passed = math.isclose(parts_sum, total, rel_tol=rtol, abs_tol=rtol)
    return CheckResult(
        name="reconcile_total",
        passed=passed,
        values={"parts_sum": parts_sum, "total": total, "parts": parts_list, "rtol": rtol},
        message=f"sum(parts)={parts_sum} vs total={total}",
    )


def bounds(series: Iterable[Any], lo: Any = None, hi: Any = None) -> CheckResult:
    """Pass if every value in `series` is within [lo, hi].

    `lo`/`hi` may be `None` for unbounded on that side. Works for numeric
    values as well as date-like/string values that support `<`/`>`
    comparison (e.g. ISO date strings, `datetime`/`date` objects).
    """
    values = list(series)
    violations = [v for v in values if (lo is not None and v < lo) or (hi is not None and v > hi)]
    passed = len(violations) == 0
    actual_min = min(values) if values else None
    actual_max = max(values) if values else None
    message = f"range=[{actual_min}, {actual_max}] expected=[{lo}, {hi}]"
    if not passed:
        message += f" violations={violations[:5]}{'...' if len(violations) > 5 else ''}"
    return CheckResult(
        name="bounds",
        passed=passed,
        values={
            "lo": lo,
            "hi": hi,
            "min": actual_min,
            "max": actual_max,
            "n_violations": len(violations),
        },
        message=message,
    )


def accounted(rows_in: int, kept: int, excluded: Mapping[str, int]) -> CheckResult:
    """Pass if `kept + sum(excluded.values()) == rows_in`.

    `excluded` maps a human-readable reason to a row count, e.g.
    `{"out_of_date_range": 36311}`.
    """
    excluded_total = sum(excluded.values())
    accounted_for = kept + excluded_total
    passed = accounted_for == rows_in
    return CheckResult(
        name="accounted",
        passed=passed,
        values={
            "rows_in": rows_in,
            "kept": kept,
            "excluded": dict(excluded),
            "excluded_total": excluded_total,
        },
        message=f"rows_in={rows_in} kept={kept} excluded={dict(excluded)} "
        f"(kept+excluded={accounted_for})",
    )
