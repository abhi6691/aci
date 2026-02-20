"""Shared test fixtures for ci-shell tests."""

import pytest


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Remove CI_SHELL and AWS env vars to ensure test isolation.

    Without this, tests can be polluted by the developer's shell environment
    (e.g., AWS_REGION, AWS_PROFILE set for actual AWS usage).
    """
    for var in ("CI_SHELL_CI_ID", "AWS_REGION", "AWS_PROFILE", "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        monkeypatch.delenv(var, raising=False)
