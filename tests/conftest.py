"""Fixtures for the Cozify HUB tests (placeholder data only)."""
import importlib.util

import pytest

# Bind the custom_components package to this repository now: the test package later puts its own
# testing_config/custom_components on the path, and the loader would find only that one.
import custom_components.cozify_hub  # noqa: F401,E402

if importlib.util.find_spec("pytest_homeassistant_custom_component"):
    # up to Home Assistant 2026.10; pytest-homeassistant (2026.11+) loads itself and enables custom integrations
    pytest_plugins = "pytest_homeassistant_custom_component"

    @pytest.fixture(autouse=True)
    def auto_enable_custom_integrations(enable_custom_integrations):
        yield
