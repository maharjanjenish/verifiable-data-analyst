"""Tests for helpers/profile.py — profiling a DataFrame and a CSV file."""

import pandas as pd

from helpers.profile import profile_source


def make_orders_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": [1, 2, 3, 4, 5, 5],  # order_id=5 duplicated on purpose
            "order_date": [
                "2024-01-01",
                "2024-06-15",
                "2025-01-01",
                "2025-06-15",
                "2026-06-30",
                "2026-06-30",
            ],
            "region": ["NA", "EU", "NA", "APAC", "NA", "NA"],
            "amount": [10.0, 20.0, 30.0, 40.0, None, 50.0],
        }
    )


class TestProfileDataFrame:
    def test_row_count(self, tmp_path) -> None:
        profile = profile_source(make_orders_df(), name="orders", docs_dir=tmp_path)
        assert profile["rows"] == 6

    def test_columns_and_dtypes(self, tmp_path) -> None:
        profile = profile_source(make_orders_df(), name="orders", docs_dir=tmp_path)
        names = [c["name"] for c in profile["columns"]]
        assert names == ["order_id", "order_date", "region", "amount"]
        assert all("dtype" in c for c in profile["columns"])

    def test_grain_hypothesis_and_duplicate_count(self, tmp_path) -> None:
        profile = profile_source(
            make_orders_df(), key="order_id", name="orders", docs_dir=tmp_path
        )
        assert profile["grain"]["key"] == "order_id"
        assert profile["grain"]["duplicates"] == 1  # order_id=5 appears twice -> 1 duplicate row

    def test_date_coverage(self, tmp_path) -> None:
        profile = profile_source(
            make_orders_df(), date_col="order_date", name="orders", docs_dir=tmp_path
        )
        assert profile["date_coverage"]["min"] == "2024-01-01"
        assert profile["date_coverage"]["max"] == "2026-06-30"

    def test_null_rates(self, tmp_path) -> None:
        profile = profile_source(
            make_orders_df(), null_check_cols=["order_id", "amount"], name="orders",
            docs_dir=tmp_path,
        )
        assert profile["null_rates"]["order_id"] == 0.0
        assert round(profile["null_rates"]["amount"], 4) == round(1 / 6, 4)

    def test_top_categories(self, tmp_path) -> None:
        profile = profile_source(
            make_orders_df(), categorical_cols=["region"], name="orders", docs_dir=tmp_path
        )
        top_region = profile["top_categories"]["region"]
        assert top_region["NA"] > top_region["EU"]
        assert round(sum(top_region.values()), 6) == 1.0

    def test_markdown_file_written_with_expected_sections(self, tmp_path) -> None:
        profile = profile_source(
            make_orders_df(),
            key="order_id",
            date_col="order_date",
            null_check_cols=["order_id", "amount"],
            categorical_cols=["region"],
            name="orders",
            docs_dir=tmp_path,
        )
        md_path = tmp_path / "docs_profile_orders.md"
        assert md_path.exists()
        assert profile["markdown_path"] == str(md_path)
        text = md_path.read_text()
        assert "# Profile: orders" in text
        assert "rows=6" in text
        assert "columns: order_id(" in text
        assert "grain hypothesis: one row per order_id" in text
        assert "duplicates on order_id: 1" in text
        assert "date coverage: 2024-01-01 .. 2026-06-30" in text
        assert "null rates:" in text
        assert "top region:" in text


class TestProfileCsvFile:
    def test_profile_reads_csv_via_duckdb(self, tmp_path) -> None:
        csv_path = tmp_path / "orders.csv"
        make_orders_df().to_csv(csv_path, index=False)

        profile = profile_source(csv_path, key="order_id", docs_dir=tmp_path)
        assert profile["rows"] == 6
        assert profile["name"] == "orders"
        assert profile["grain"]["duplicates"] == 1
        assert (tmp_path / "docs_profile_orders.md").exists()
