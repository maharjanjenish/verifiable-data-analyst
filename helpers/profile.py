"""Source profiling for the verifiable-data-analyst skill's data intake protocol.

Profiles either a file path (CSV/parquet, read via duckdb) or an in-memory
pandas DataFrame: row count, columns + dtypes, a grain hypothesis with
duplicate-key check, date coverage, null rates on key columns, and top
categories for categorical columns. Emits both a structured dict and a
human-readable `docs_profile_<source>.md` (see skill/SKILL.md, "Data intake
protocol").
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd


def _load(source: str | Path | pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Return (dataframe, default_name) for a path or an in-memory DataFrame."""
    if isinstance(source, pd.DataFrame):
        return source, "dataframe"

    path = Path(source)
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        df = duckdb.sql(f"SELECT * FROM read_parquet('{path.as_posix()}')").df()
    elif suffix == ".csv":
        df = duckdb.sql(f"SELECT * FROM read_csv_auto('{path.as_posix()}')").df()
    else:
        raise ValueError(f"unsupported source type: {path} (expected .csv or .parquet)")
    return df, path.name


def profile_source(
    source: str | Path | pd.DataFrame,
    *,
    key: str | None = None,
    date_col: str | None = None,
    null_check_cols: list[str] | None = None,
    categorical_cols: list[str] | None = None,
    name: str | None = None,
    docs_dir: str | Path = ".",
) -> dict[str, Any]:
    """Profile `source` and write `docs_profile_<name>.md` into `docs_dir`.

    `source` is either a path to a `.csv`/`.parquet` file (read via duckdb)
    or an in-memory `pandas.DataFrame`. Returns a structured profile dict
    with the same keys used to render the markdown.
    """
    df, default_name = _load(source)
    resolved_name = name or Path(default_name).stem

    rows = len(df)
    columns = [{"name": col, "dtype": str(df[col].dtype)} for col in df.columns]

    grain: dict[str, Any] | None = None
    if key is not None:
        duplicates = int(df.duplicated(subset=[key]).sum())
        grain = {"key": key, "hypothesis": f"one row per {key}", "duplicates": duplicates}

    date_coverage: dict[str, Any] | None = None
    if date_col is not None:
        non_null = df[date_col].dropna()
        date_coverage = {
            "column": date_col,
            "min": non_null.min() if len(non_null) else None,
            "max": non_null.max() if len(non_null) else None,
        }

    null_rates: dict[str, float] = {}
    for col in null_check_cols or []:
        null_rates[col] = float(df[col].isna().mean())

    top_categories: dict[str, dict[Any, float]] = {}
    for col in categorical_cols or []:
        counts = df[col].value_counts(normalize=True, dropna=False).head(10)
        top_categories[col] = {str(k): float(v) for k, v in counts.items()}

    profile: dict[str, Any] = {
        "name": resolved_name,
        "rows": rows,
        "columns": columns,
        "grain": grain,
        "date_coverage": date_coverage,
        "null_rates": null_rates,
        "top_categories": top_categories,
    }

    markdown_path = Path(docs_dir) / f"docs_profile_{resolved_name}.md"
    markdown_path.write_text(_render_markdown(profile))
    profile["markdown_path"] = str(markdown_path)
    return profile


def _render_markdown(profile: dict[str, Any]) -> str:
    lines = [f"# Profile: {profile['name']}", ""]
    lines.append(f"rows={profile['rows']}")

    cols_str = " ".join(f"{c['name']}({c['dtype']})" for c in profile["columns"])
    lines.append(f"columns: {cols_str}")

    grain = profile["grain"]
    if grain is not None:
        lines.append(
            f"grain hypothesis: {grain['hypothesis']}  -> duplicates on {grain['key']}: "
            f"{grain['duplicates']}"
        )

    date_coverage = profile["date_coverage"]
    if date_coverage is not None:
        lines.append(f"date coverage: {date_coverage['min']} .. {date_coverage['max']}")

    if profile["null_rates"]:
        rates_str = "  ".join(
            f"{col}={rate * 100:.1f}%" for col, rate in profile["null_rates"].items()
        )
        lines.append(f"null rates: {rates_str}")

    for col, counts in profile["top_categories"].items():
        top_str = " ".join(f"{val}={pct * 100:.0f}%" for val, pct in counts.items())
        lines.append(f"top {col}: {top_str}")

    lines.append("")
    return "\n".join(lines)
