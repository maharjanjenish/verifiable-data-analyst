"""Tests for helpers/checks.py — hand-computed pass and fail fixtures for every check."""

from helpers.checks import CheckResult, accounted, bounds, reconcile_total, triangulate
from helpers.ledger import LedgerEntry


class TestTriangulate:
    def test_pass_scalars_within_rtol(self) -> None:
        result = triangulate(100.0, 100.0000001, rtol=1e-6)
        assert isinstance(result, CheckResult)
        assert result.passed is True
        assert result.name == "triangulate"

    def test_fail_scalars_outside_rtol(self) -> None:
        result = triangulate(100, 101)
        assert result.passed is False

    def test_pass_exact_ints(self) -> None:
        result = triangulate(42, 42)
        assert result.passed is True

    def test_pass_elementwise_sequences(self) -> None:
        result = triangulate([1.0, 2.0, 3.0], [1.0000001, 2.0000001, 3.0000001], rtol=1e-6)
        assert result.passed is True

    def test_fail_elementwise_sequences_one_off(self) -> None:
        result = triangulate([1.0, 2.0, 3.0], [1.0, 2.0, 5.0])
        assert result.passed is False

    def test_fail_length_mismatch(self) -> None:
        result = triangulate([1.0, 2.0], [1.0, 2.0, 3.0])
        assert result.passed is False
        assert "length mismatch" in result.message

    def test_values_recorded_for_ledger(self) -> None:
        result = triangulate(100.0, 100.0)
        assert result.values["a"] == 100.0
        assert result.values["b"] == 100.0


class TestReconcileTotal:
    def test_pass_exact_sum(self) -> None:
        result = reconcile_total([1, 2, 3], 6)
        assert result.passed is True
        assert result.values["parts_sum"] == 6

    def test_fail_wrong_total(self) -> None:
        result = reconcile_total([1, 2, 3], 7)
        assert result.passed is False

    def test_pass_floats_within_rtol(self) -> None:
        result = reconcile_total([0.1, 0.2], 0.30000000001, rtol=1e-9)
        assert result.passed is True

    def test_fail_floats_outside_rtol(self) -> None:
        result = reconcile_total([100.0, 200.0], 300.5, rtol=1e-9)
        assert result.passed is False

    def test_pass_empty_parts_zero_total(self) -> None:
        result = reconcile_total([], 0)
        assert result.passed is True


class TestBounds:
    def test_pass_all_within_range(self) -> None:
        result = bounds([1, 2, 3, 4], lo=0, hi=10)
        assert result.passed is True

    def test_fail_value_below_lo(self) -> None:
        result = bounds([-1, 2, 3], lo=0, hi=None)
        assert result.passed is False
        assert result.values["n_violations"] == 1

    def test_fail_value_above_hi(self) -> None:
        result = bounds([0.5, 0.9, 1.5], lo=0, hi=1)
        assert result.passed is False

    def test_pass_unbounded_both_sides(self) -> None:
        result = bounds([-100, 0, 100], lo=None, hi=None)
        assert result.passed is True

    def test_pass_date_strings_within_coverage(self) -> None:
        result = bounds(
            ["2024-06-01", "2025-01-01", "2026-06-30"], lo="2024-01-01", hi="2026-06-30"
        )
        assert result.passed is True

    def test_fail_date_string_outside_coverage(self) -> None:
        result = bounds(["2024-01-01", "2027-01-01"], lo="2024-01-01", hi="2026-06-30")
        assert result.passed is False

    def test_pass_rate_like_column_in_zero_one(self) -> None:
        result = bounds([0.0, 0.5, 1.0], lo=0, hi=1)
        assert result.passed is True


class TestAccounted:
    def test_pass_counts_match(self) -> None:
        result = accounted(rows_in=48213, kept=11902, excluded={"out_of_range": 36311})
        assert result.passed is True

    def test_fail_counts_dont_sum(self) -> None:
        result = accounted(rows_in=100, kept=50, excluded={"bad": 40})
        assert result.passed is False

    def test_pass_multiple_exclusion_reasons(self) -> None:
        result = accounted(
            rows_in=100, kept=70, excluded={"nulls": 10, "duplicates": 15, "out_of_range": 5}
        )
        assert result.passed is True

    def test_pass_no_exclusions_all_kept(self) -> None:
        result = accounted(rows_in=10, kept=10, excluded={})
        assert result.passed is True

    def test_fail_kept_exceeds_rows_in(self) -> None:
        result = accounted(rows_in=10, kept=15, excluded={"x": 0})
        assert result.passed is False


class TestAppendToLedger:
    def test_append_to_ledger_adds_formatted_line(self) -> None:
        entry = LedgerEntry(
            timestamp="2026-07-26T14:00:00",
            figure="test figure",
            value="42",
            script="analysis/999_test.py",
            sources="none",
            filters="none",
        )
        result = triangulate(100.0, 100.0)
        result.append_to_ledger(entry)
        assert len(entry.checks) == 1
        assert entry.checks[0].startswith("triangulate: PASS")

    def test_append_to_ledger_records_failure(self) -> None:
        entry = LedgerEntry(
            timestamp="2026-07-26T14:00:00",
            figure="test figure",
            value="42",
            script="analysis/999_test.py",
            sources="none",
            filters="none",
        )
        reconcile_total([1, 2], 10).append_to_ledger(entry)
        assert "FAIL" in entry.checks[0]
