"""Smoke test for Phase 0: confirms the package installs and imports."""

import helpers


def test_helpers_package_imports() -> None:
    assert helpers is not None
