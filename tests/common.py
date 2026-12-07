"""Test helpers from whichever Home Assistant test package is installed.

Home Assistant 2026.11 and later: pytest-homeassistant (from Home Assistant core). Up to 2026.10:
pytest-homeassistant-custom-component, which stopped at 2026.10. Never install both.
"""
try:
    from pytest_homeassistant.common import MockConfigEntry  # noqa: F401
except ImportError:
    from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: F401
