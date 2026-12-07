"""What each platform shows and what it sends to the hub, in the hub firmware's units."""
import pytest
from homeassistant.helpers import entity_registry as er

from .common import MockConfigEntry
from .conftest import HUB_ID, entry_data

DOMAIN = "cozify_hub"


@pytest.fixture
async def ids(hass, hub_api):
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return {e.unique_id: e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}


async def call(hass, domain, service, entity_id, **data):
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)


async def test_thermostat(hass, hub_api, ids):
    st = hass.states.get(ids["dev-thermostat"])
    assert st.state == "heat"
    assert (st.attributes["current_temperature"], st.attributes["temperature"]) == (20.5, 22.0)
    assert (st.attributes["min_temp"], st.attributes["max_temp"]) == (10, 35)
    assert st.attributes["hvac_action"] == "heating"
    await call(hass, "climate", "set_temperature", ids["dev-thermostat"], temperature=21)
    hub_api["set_target_temperature"].assert_awaited_with("dev-thermostat", 21)
    await call(hass, "climate", "set_hvac_mode", ids["dev-thermostat"], hvac_mode="off")
    hub_api["turn_off"].assert_awaited_with("dev-thermostat")


async def test_shutter_position_is_the_inverse_of_lift(hass, hub_api, ids):
    st = hass.states.get(ids["dev-shutter"])
    assert st.attributes["current_position"] == 75  # liftPct 25 = a quarter closed
    assert st.attributes["current_tilt_position"] == 10
    await call(hass, "cover", "set_cover_position", ids["dev-shutter"], position=40)
    hub_api["set_shutter_lift"].assert_awaited_with("dev-shutter", 60)
    await call(hass, "cover", "open_cover", ids["dev-shutter"])
    hub_api["set_shutter_lift"].assert_awaited_with("dev-shutter", 0)
    await call(hass, "cover", "close_cover", ids["dev-shutter"])
    hub_api["set_shutter_lift"].assert_awaited_with("dev-shutter", 100)


async def test_ventilation_modes_speeds_and_fireplace(hass, hub_api, ids):
    st = hass.states.get(ids["dev-vu"])
    assert st.state == "on"
    assert st.attributes["preset_mode"] == "home"
    assert st.attributes["preset_modes"] == ["traveling", "away", "home", "boost", "fireplace", "auto"]
    assert st.attributes["percentage"] == 60  # NORMAL = 3rd of 5 speeds
    await call(hass, "fan", "set_preset_mode", ids["dev-vu"], preset_mode="boost")
    hub_api["set_ventilation"].assert_awaited_with("dev-vu", mode=4, fireplace=None)
    await call(hass, "fan", "set_preset_mode", ids["dev-vu"], preset_mode="fireplace")
    hub_api["set_ventilation"].assert_awaited_with("dev-vu", fireplace=True)
    await call(hass, "fan", "set_percentage", ids["dev-vu"], percentage=100)
    hub_api["set_ventilation"].assert_awaited_with("dev-vu", fan_mode=5)
    await call(hass, "fan", "turn_on", ids["dev-vu"])
    hub_api["set_ventilation"].assert_awaited_with("dev-vu", mode=3)


async def test_valve_position_is_a_fraction_at_the_hub(hass, hub_api, ids):
    st = hass.states.get(ids["dev-valve"])
    assert st.attributes["current_position"] == 75
    await call(hass, "valve", "set_valve_position", ids["dev-valve"], position=30)
    hub_api["set_valve_position"].assert_awaited_with("dev-valve", 0.3)
    await call(hass, "valve", "close_valve", ids["dev-valve"])
    hub_api["set_valve_position"].assert_awaited_with("dev-valve", 0.0)


async def test_colour_temperature_light_has_no_temperature_sensor(hass, hub_api, ids):
    st = hass.states.get(ids["dev-ct"])
    assert st.attributes["color_mode"] == "color_temp"
    assert st.attributes["color_temp_kelvin"] == 2700
    assert (st.attributes["min_color_temp_kelvin"], st.attributes["max_color_temp_kelvin"]) == (2200, 4000)
    assert "dev-ct_temperature" not in ids  # the light's Kelvin is not a room temperature


async def test_switch_and_light_commands(hass, hub_api, ids):
    await call(hass, "switch", "turn_on", ids["dev-plug"])
    hub_api["turn_on"].assert_awaited_with("dev-plug")
    await call(hass, "light", "turn_on", ids["dev-light"], brightness=255)
    hub_api["set_brightness"].assert_awaited_with("dev-light", 1.0)
    assert "dev-thermostat" not in [k for k, v in ids.items() if v.startswith("switch.")]
