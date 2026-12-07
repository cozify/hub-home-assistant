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


from unittest.mock import AsyncMock, patch  # noqa: E402

HUB_ID = "00000000-0000-0000-0000-000000000001"
HUB_IP = "192.0.2.75"
EMAIL = "user@example.com"

# Placeholder devices in the hub API's shape (GET /cc/1.14/devices), no real installation.
DEVICES = {
    "dev-light": {"name": "Ceiling", "type": "LIGHT", "room": ["room-1"],
                  "capabilities": {"values": ["ON_OFF", "BRIGHTNESS"]},
                  "state": {"type": "STATE_LIGHT", "isOn": True, "brightness": 0.5, "reachable": True}},
    "dev-plug": {"name": "Plug", "type": "POWER_SOCKET", "room": ["room-1"],
                 "capabilities": {"values": ["ON_OFF", "MEASURE_POWER"]},
                 "state": {"type": "STATE_SOCKET", "isOn": False, "activePower": 12.5, "reachable": True}},
    "dev-multi": {"name": "Hall sensor", "type": "MULTI_SENSOR", "room": ["room-1"],
                  "capabilities": {"values": ["TEMPERATURE", "HUMIDITY", "MOTION"]},
                  "state": {"type": "STATE_MULTI_SENSOR", "temperature": 21.5, "humidity": 40, "motion": False,
                            "reachable": True}},
}
# One device per controllable platform, in the firmware's state types and units.
DEVICES.update({
    "dev-thermostat": {"name": "Floor", "type": "THERMOSTAT", "minHeatLimit": 10, "maxHeatLimit": 35,
                       "capabilities": {"type": "SET", "values": ["CONTROL_TEMPERATURE", "TEMPERATURE", "ON_OFF"]},
                       "state": {"type": "STATE_THERMOSTAT", "temperature": 20.5, "targetTemp": 22.0,
                                 "heatingDemand": 0.4, "isOn": True}},
    "dev-shutter": {"name": "Blind", "type": "SHUTTER",
                    "capabilities": {"type": "SET", "values": ["SHUTTER", "LIFT", "TILT"]},
                    "state": {"type": "STATE_SHUTTER", "liftPct": 25, "tiltPct": 10}},
    "dev-vu": {"name": "Ventilation", "type": "VENTILATION",
               "capabilities": {"type": "SET", "values": ["VU", "VU_FN_FIREPLACE", "FAN_MODE", "TEMPERATURE"]},
               "state": {"type": "STATE_VENTILATION", "mode": 3, "fanMode": 3, "fn_fireplace": False,
                         "supplyTemperature": 18.0}},
    "dev-valve": {"name": "Water", "type": "VALVE",
                  "capabilities": {"type": "SET", "values": ["VALVE"]},
                  "state": {"type": "STATE_VALVE", "openPct": 0.75}},
    "dev-ct": {"name": "Desk", "type": "LIGHT",
               "capabilities": {"type": "SET", "values": ["ON_OFF", "BRIGHTNESS", "COLOR_TEMP"]},
               "state": {"type": "STATE_LIGHT", "isOn": True, "brightness": 1.0, "colorMode": "ct",
                         "temperature": 2700, "minTemperature": 2200, "maxTemperature": 4000}},
})
ROOMS = {"room-1": {"id": "room-1", "name": "Hall"}}


@pytest.fixture
def hub_api():
    """The hub's local API, answering with the placeholder devices."""
    mocks = dict(
        get_devices=AsyncMock(return_value=DEVICES),
        get_rooms=AsyncMock(return_value=ROOMS),
        get_scenes=AsyncMock(return_value={}),
        get_groups=AsyncMock(return_value={}),
        get_alarms=AsyncMock(return_value={}),
        turn_on=AsyncMock(), turn_off=AsyncMock(), set_brightness=AsyncMock(),
        set_color_temperature=AsyncMock(), set_target_temperature=AsyncMock(), set_shutter_lift=AsyncMock(),
        set_shutter_tilt=AsyncMock(), set_ventilation=AsyncMock(), set_valve_position=AsyncMock(),
    )
    with patch.multiple("custom_components.cozify_hub.api.CozifyHubApi", **mocks):
        yield mocks


@pytest.fixture
def cloud():
    """The Cozify cloud sign-in: code accepted, one hub on the account, the hub found at HUB_IP."""
    mocks = dict(
        request_otp=AsyncMock(),
        verify_otp=AsyncMock(return_value="cloud-token"),
        get_hub_keys=AsyncMock(return_value={HUB_ID: "hub-key"}),
        get_hub_info_local=AsyncMock(return_value={"reachable": True, "online": True, "hubId": HUB_ID,
                                                   "name": "Cozify HUB"}),
    )
    with patch.multiple("custom_components.cozify_hub.api.CozifyHubAuth", **mocks):
        yield mocks


def entry_data(**over):
    data = {"connection_mode": "local", "api_environment": "production", "email": EMAIL,
            "cloud_token": "cloud-token", "hub_id": HUB_ID, "hub_token": "hub-key",
            "hub_name": "Cozify HUB", "hub_host": HUB_IP}
    data.update(over)
    return data
