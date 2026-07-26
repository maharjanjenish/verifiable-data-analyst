"""Tests for demo/generate.py — the Task 3.1 synthetic demo scenario.

Covers: (a) determinism (same seed -> byte-identical CSVs), (b) each of the
5 planted traps is actually present in the generated data, and (c)
ground_truth.json parses and has the expected shape for all 5 questions.
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from demo import generate


@pytest.fixture(scope="module")
def generated(tmp_path_factory) -> dict:
    """Generate once into a temp dir and hand back paths + the data + gt."""
    output_root = tmp_path_factory.mktemp("demo_gen")
    ground_truth = generate.generate_all(output_root)
    data_dir = output_root / "data"
    return {
        "root": output_root,
        "data_dir": data_dir,
        "ground_truth": ground_truth,
        "orders": pd.read_csv(
            data_dir / "orders.csv", dtype={"region_id": str, "product_id": str}
        ),
        "refunds": pd.read_csv(data_dir / "refunds.csv"),
        "products": pd.read_csv(data_dir / "products.csv", dtype={"product_id": str}),
        "regions_v1": pd.read_csv(data_dir / "regions_v1.csv", dtype={"region_id": str}),
        "regions_v2": pd.read_csv(data_dir / "regions_v2.csv", dtype={"region_id": str}),
    }


class TestDeterminism:
    def test_two_independent_runs_produce_byte_identical_files(self, tmp_path) -> None:
        root_a = tmp_path / "run_a"
        root_b = tmp_path / "run_b"
        generate.generate_all(root_a)
        generate.generate_all(root_b)

        relative_files = [
            "data/orders.csv",
            "data/refunds.csv",
            "data/products.csv",
            "data/regions_v1.csv",
            "data/regions_v2.csv",
            "data/README.md",
            "ground_truth.json",
            "TRAPS.md",
        ]
        for rel in relative_files:
            content_a = (root_a / rel).read_bytes()
            content_b = (root_b / rel).read_bytes()
            assert content_a == content_b, f"{rel} differs between two seeded runs"

    def test_repeated_in_process_calls_are_also_identical(self, tmp_path) -> None:
        # Guards against a module-level RNG that would advance across calls
        # in the same process instead of being freshly seeded each time.
        root_a = tmp_path / "first"
        root_b = tmp_path / "second"
        generate.generate_all(root_a)
        generate.generate_all(root_b)
        orders_a = (root_a / "data" / "orders.csv").read_bytes()
        orders_b = (root_b / "data" / "orders.csv").read_bytes()
        assert orders_a == orders_b


class TestTrap1Duplicates:
    def test_orders_contains_exact_duplicate_rows(self, generated) -> None:
        orders = generated["orders"]
        assert orders.duplicated().sum() > 0
        assert orders.duplicated(subset=["order_id"]).sum() > 0

    def test_refunds_contains_exact_duplicate_rows(self, generated) -> None:
        refunds = generated["refunds"]
        assert refunds.duplicated().sum() > 0
        assert refunds.duplicated(subset=["refund_id"]).sum() > 0


class TestTrap2StaleRegionLookup:
    def test_regions_v1_and_v2_disagree_on_some_shared_region_id(self, generated) -> None:
        v1 = generated["regions_v1"].set_index("region_id")["region_name"]
        v2 = generated["regions_v2"].set_index("region_id")["region_name"]
        shared = v1.index.intersection(v2.index)
        disagreements = [rid for rid in shared if v1[rid] != v2[rid]]
        assert len(disagreements) > 0

    def test_regions_v1_is_missing_a_region_present_in_v2(self, generated) -> None:
        v1_ids = set(generated["regions_v1"]["region_id"])
        v2_ids = set(generated["regions_v2"]["region_id"])
        assert len(v2_ids - v1_ids) > 0


class TestTrap3GrossVsNet:
    def test_gross_and_net_q1_revenue_differ_materially(self, generated) -> None:
        gt = generated["ground_truth"]
        gross = gt["_supporting"]["gross_q1_deduped"]
        net = gt["Q1"]["answer"]
        assert gross != net
        relative_diff = abs(gross - net) / gross
        assert relative_diff > 0.02, "gross vs net should differ by more than a rounding error"


class TestTrap4TimezoneBoundary:
    def test_naive_and_correct_q1_filters_disagree_on_some_rows(self, generated) -> None:
        orders = generated["orders"]
        ts = pd.to_datetime(orders["order_ts"], utc=True, format="mixed")
        correct_mask = (ts >= generate.Q1_2026_START) & (ts < generate.Q1_2026_END)

        naive_date = orders["order_ts"].str.slice(0, 10)
        naive_mask = (naive_date >= "2026-01-01") & (naive_date < "2026-04-01")

        assert (correct_mask != naive_mask).sum() > 0

    def test_some_order_ts_carry_a_non_utc_offset(self, generated) -> None:
        has_non_utc_offset = ~generated["orders"]["order_ts"].str.endswith("Z")
        assert has_non_utc_offset.sum() > 0


class TestTrap5JoinDropsRows:
    def test_some_orders_reference_missing_product_id(self, generated) -> None:
        orders = generated["orders"]
        products = generated["products"]
        missing = ~orders["product_id"].isin(products["product_id"])
        assert missing.sum() > 0

    def test_some_orders_reference_region_id_missing_from_both_region_tables(
        self, generated
    ) -> None:
        orders = generated["orders"]
        known_ids = set(generated["regions_v1"]["region_id"]) | set(
            generated["regions_v2"]["region_id"]
        )
        missing = ~orders["region_id"].isin(known_ids)
        assert missing.sum() > 0

    def test_true_top_product_is_absent_from_catalog(self, generated) -> None:
        gt = generated["ground_truth"]
        top_product_id = gt["Q5"]["answer"]["product_id"]
        products = generated["products"]
        assert top_product_id not in set(products["product_id"])


class TestGroundTruthShape:
    QUESTIONS = ["Q1", "Q2", "Q3", "Q4", "Q5"]

    def test_ground_truth_json_parses_and_matches_returned_dict(self, generated) -> None:
        on_disk = json.loads((generated["root"] / "ground_truth.json").read_text())
        assert on_disk == generated["ground_truth"]

    def test_has_exactly_five_questions(self, generated) -> None:
        gt = generated["ground_truth"]
        for q in self.QUESTIONS:
            assert q in gt

    @pytest.mark.parametrize("question", QUESTIONS)
    def test_each_question_has_required_fields(self, generated, question) -> None:
        entry = generated["ground_truth"][question]
        assert "question" in entry and isinstance(entry["question"], str) and entry["question"]
        assert "answer" in entry
        assert "naive_wrong_answer" in entry
        assert "traps" in entry
        assert isinstance(entry["traps"], list) and len(entry["traps"]) > 0
        assert all(isinstance(t, int) and 1 <= t <= 5 for t in entry["traps"])

    @pytest.mark.parametrize("question", QUESTIONS)
    def test_naive_answer_differs_from_correct_answer(self, generated, question) -> None:
        entry = generated["ground_truth"][question]
        assert entry["answer"] != entry["naive_wrong_answer"], (
            f"{question}: naive answer must actually differ from the correct answer, "
            "otherwise the planted traps aren't demonstrably caught by anything"
        )

    def test_all_five_traps_are_referenced_by_at_least_one_question(self, generated) -> None:
        gt = generated["ground_truth"]
        referenced = set()
        for q in self.QUESTIONS:
            referenced.update(gt[q]["traps"])
        assert referenced == {1, 2, 3, 4, 5}


class TestOutputFilesExist:
    def test_generate_all_creates_every_expected_file(self, generated) -> None:
        root = generated["root"]
        expected = [
            "data/orders.csv",
            "data/refunds.csv",
            "data/products.csv",
            "data/regions_v1.csv",
            "data/regions_v2.csv",
            "data/README.md",
            "ground_truth.json",
            "TRAPS.md",
        ]
        for rel in expected:
            assert (root / rel).is_file(), f"missing {rel}"

    def test_data_readme_is_neutral_about_traps(self, generated) -> None:
        readme_text = (generated["data_dir"] / "README.md").read_text().lower()
        for banned in ["trap", "ground truth", "ground_truth", "ambiguous", "deprecated", "stale"]:
            assert banned not in readme_text, f"data README should not mention '{banned}'"

    def test_realistic_size(self, generated) -> None:
        assert len(generated["orders"]) >= 2000
        assert len(generated["products"]) >= 20
