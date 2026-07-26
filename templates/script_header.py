# %% [markdown]
# ## NNN — <short title>
# Question: <what question does this script answer?>
# Sources: <files/tables this script reads>

# %%
import pandas as pd

sources = "<file1.csv>, <file2.csv>"
df = pd.read_csv("<repo-root-relative-path>.csv")
print(f"[provenance] sources={sources} filters=none rows_in={len(df)}")
df.head()

# %% [markdown]
# ### <name the next transformation step, e.g. "Filter to Q1 2026">

# %%
# One logical step per cell: load, filter, join, aggregate, or check —
# never combine two of these in one cell. End this cell by displaying its
# result: `.shape`, `.head()`, `.describe()`, or a plot — a cell with no
# displayed output is invisible in the executed notebook.

# %% [markdown]
# ### Checks

# %%
# from helpers.checks import triangulate, reconcile_total, bounds, accounted
#
# result = triangulate(a, b, rtol=1e-6)
# result  # displays pass/fail + both values compared

# %% [markdown]
# ### Ledger

# %%
# from helpers.ledger import LedgerEntry, append
#
# append(
#     LedgerEntry(
#         timestamp="<ISO timestamp, e.g. 2026-07-26T14:02:11>",
#         figure="<figure name>",
#         value="<value>",
#         script=__file__,
#         sources=sources,
#         filters="<verbatim filter expression, or 'none'>",
#         assumptions="<IDs from ASSUMPTIONS.md, or 'none'>",
#         checks=[f"{result.name}: {'PASS' if result.passed else 'FAIL'} — {result.message}"],
#     )
# )
