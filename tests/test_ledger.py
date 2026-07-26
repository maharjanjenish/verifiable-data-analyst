"""Tests for helpers/ledger.py — append/read round-trip and validation rules."""

import pytest

from helpers.checks import bounds, triangulate
from helpers.ledger import LedgerEntry, append, entry_from_check_results, read, validate


def make_valid_entry(**overrides) -> LedgerEntry:
    defaults = dict(
        timestamp="2026-07-26T14:02:11",
        figure="Q1 2026 net revenue by region",
        value="{NA: 812340.55, EU: 654201.10}",
        script="analysis/014_revenue_by_region.py",
        sources="demo/data/orders.csv, demo/data/refunds.csv",
        filters="order_date >= '2026-01-01' AND order_date < '2026-04-01'",
        assumptions="A001 (sales = net of refunds)",
        checks=["triangulate(pandas_sum, duckdb_sum): PASS — 1976644.10 vs 1976644.10"],
        git_hash="4f8a2c1",
    )
    defaults.update(overrides)
    return LedgerEntry(**defaults)


class TestAppendReadRoundTrip:
    def test_append_then_read_recovers_entry(self, tmp_path) -> None:
        ledger_path = tmp_path / "LEDGER.md"
        entry = make_valid_entry()
        append(entry, path=ledger_path)

        entries = read(ledger_path)
        assert len(entries) == 1
        got = entries[0]
        assert got.timestamp == entry.timestamp
        assert got.figure == entry.figure
        assert got.value == entry.value
        assert got.script == entry.script
        assert got.sources == entry.sources
        assert got.filters == entry.filters
        assert got.assumptions == entry.assumptions
        assert got.checks == entry.checks
        assert got.git_hash == entry.git_hash

    def test_append_twice_preserves_both_entries_in_order(self, tmp_path) -> None:
        ledger_path = tmp_path / "LEDGER.md"
        first = make_valid_entry(figure="First figure")
        second = make_valid_entry(figure="Second figure", timestamp="2026-07-26T15:00:00")
        append(first, path=ledger_path)
        append(second, path=ledger_path)

        entries = read(ledger_path)
        assert len(entries) == 2
        assert entries[0].figure == "First figure"
        assert entries[1].figure == "Second figure"

    def test_append_never_rewrites_prior_entry_text(self, tmp_path) -> None:
        ledger_path = tmp_path / "LEDGER.md"
        append(make_valid_entry(figure="First"), path=ledger_path)
        before = ledger_path.read_text()
        append(make_valid_entry(figure="Second", timestamp="2026-07-26T15:00:00"), path=ledger_path)
        after = ledger_path.read_text()
        assert after.startswith(before)

    def test_read_missing_file_returns_empty_list(self, tmp_path) -> None:
        assert read(tmp_path / "nope.md") == []

    def test_entry_from_check_results_builds_checks_lines(self, tmp_path) -> None:
        ledger_path = tmp_path / "LEDGER.md"
        c1 = triangulate(100.0, 100.0)
        c2 = bounds([0, 1, 2], lo=0, hi=10)
        entry = entry_from_check_results(
            timestamp="2026-07-26T14:02:11",
            figure="demo figure",
            value="42",
            script="analysis/001_demo.py",
            sources="demo.csv",
            filters="none",
            checks=[c1, c2],
        )
        append(entry, path=ledger_path)
        got = read(ledger_path)[0]
        assert len(got.checks) == 2
        assert got.checks[0].startswith("triangulate: PASS")
        assert got.checks[1].startswith("bounds: PASS")


class TestValidate:
    def test_valid_entry_has_no_errors(self) -> None:
        assert validate(make_valid_entry()) == []

    def test_missing_script_is_rejected(self) -> None:
        entry = make_valid_entry(script="")
        errors = validate(entry)
        assert any("script" in e for e in errors)

    def test_missing_checks_is_rejected(self) -> None:
        entry = make_valid_entry(checks=[])
        errors = validate(entry)
        assert any("check" in e for e in errors)

    def test_append_raises_on_missing_script(self, tmp_path) -> None:
        entry = make_valid_entry(script="")
        with pytest.raises(ValueError, match="script"):
            append(entry, path=tmp_path / "LEDGER.md")

    def test_append_raises_on_missing_checks(self, tmp_path) -> None:
        entry = make_valid_entry(checks=[])
        with pytest.raises(ValueError, match="check"):
            append(entry, path=tmp_path / "LEDGER.md")

    def test_validate_file_catches_bad_entries(self, tmp_path) -> None:
        ledger_path = tmp_path / "LEDGER.md"
        # Write a malformed entry directly (bypassing append's own validation)
        # so validate(path) has something invalid to catch.
        ledger_path.write_text(make_valid_entry(script="").render())
        errors = validate(ledger_path)
        assert any("script" in e for e in errors)
