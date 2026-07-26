"""Tests for helpers/run_nb.py — executes percent-format .py fixtures into .ipynb."""

import json

import pytest
from nbclient.exceptions import CellExecutionError

from helpers.run_nb import execute_one, main, resolve_paths

GOOD_SCRIPT = '''# %% [markdown]
# ## 001 -- Sample analysis
# Question: does execution embed outputs?

# %%
import pandas as pd

df = pd.DataFrame({"a": [1, 2, 3]})
print(f"[provenance] rows_in={len(df)}")

# %% [markdown]
# ### Show the frame

# %%
df.head()
'''

FAILING_SCRIPT = '''# %% [markdown]
# ## 002 -- Sample analysis with a broken cell

# %%
x = 1
print(x)

# %%
raise RuntimeError("deliberate failure for test")
'''


class TestExecuteOne:
    def test_executes_and_writes_ipynb_with_outputs(self, tmp_path) -> None:
        script = tmp_path / "001_sample.py"
        script.write_text(GOOD_SCRIPT)

        duration, cell_count, out_path = execute_one(script)

        assert out_path == tmp_path / "executed" / "001_sample.ipynb"
        assert out_path.exists()
        assert cell_count == 4  # 2 markdown + 2 code cells
        assert duration >= 0

        notebook = json.loads(out_path.read_text())
        code_cells = [c for c in notebook["cells"] if c["cell_type"] == "code"]
        assert any(c["outputs"] for c in code_cells), "expected at least one cell with output"

        # provenance print should show up as stream output text
        all_output_text = "".join(
            "".join(o.get("text", [])) for c in code_cells for o in c["outputs"]
        )
        assert "rows_in=3" in all_output_text

    def test_failing_cell_raises_cell_execution_error(self, tmp_path) -> None:
        script = tmp_path / "002_broken.py"
        script.write_text(FAILING_SCRIPT)

        with pytest.raises(CellExecutionError):
            execute_one(script)

        # the partially-executed notebook is still written for inspection
        out_path = tmp_path / "executed" / "002_broken.ipynb"
        assert out_path.exists()


class TestResolvePaths:
    def test_resolves_explicit_files(self, tmp_path) -> None:
        a = tmp_path / "a.py"
        b = tmp_path / "b.py"
        a.write_text(GOOD_SCRIPT)
        b.write_text(GOOD_SCRIPT)

        paths = resolve_paths([str(a), str(b)])
        assert paths == [a, b]

    def test_resolves_glob(self, tmp_path) -> None:
        (tmp_path / "010_first.py").write_text(GOOD_SCRIPT)
        (tmp_path / "020_second.py").write_text(GOOD_SCRIPT)

        paths = resolve_paths([str(tmp_path / "*.py")])
        assert len(paths) == 2

    def test_missing_file_raises(self, tmp_path) -> None:
        with pytest.raises(FileNotFoundError):
            resolve_paths([str(tmp_path / "does_not_exist.py")])


class TestMainCli:
    def test_main_returns_zero_on_success(self, tmp_path, capsys) -> None:
        script = tmp_path / "001_sample.py"
        script.write_text(GOOD_SCRIPT)

        code = main([str(script)])

        assert code == 0
        out = capsys.readouterr().out
        assert "ok" in out
        assert str(script) in out

    def test_main_returns_nonzero_on_failure(self, tmp_path, capsys) -> None:
        script = tmp_path / "002_broken.py"
        script.write_text(FAILING_SCRIPT)

        code = main([str(script)])

        assert code == 1
        err = capsys.readouterr().err
        assert "FAILED" in err

    def test_main_with_no_args_returns_usage_error(self, capsys) -> None:
        code = main([])
        assert code == 2
