"""Shared fixtures for converter integration tests."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def example_crate() -> Path:
    """Return the sample MRC RO-Crate used for end-to-end coverage."""
    return (
        Path(__file__).parent.parent
        / "example-crate"
        / "deployment-20261010-usv-gobelijn-01"
    )
