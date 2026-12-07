"""Setting up a hub, entity names and ids, and entries made by older releases."""
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er

from custom_components.cozify_hub.api import CozifyHubAuthError

from .common import MockConfigEntry
from .conftest import HUB_ID, HUB_IP, entry_data

DOMAIN = "cozify_hub"


async def _setup(hass, entry):
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_entities_are_named_once_and_keep_their_ids(hass, hub_api):
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    reg = er.async_get(hass)
    ids = {e.unique_id: e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)}
    # unique ids are what the registry keys on: changing them would make new entities
    expected = {
        "dev-light": ("light", "Ceiling", "on"),
        "dev-plug": ("switch", "Plug", "off"),
        "dev-plug_active_power": ("sensor", "Plug Power", "12.5"),
        "dev-multi_temperature": ("sensor", "Hall sensor Temperature", "21.5"),
        "dev-multi_humidity": ("sensor", "Hall sensor Humidity", "40"),
        "dev-multi_motion": ("binary_sensor", "Hall sensor Motion", "off"),
    }
    assert set(expected) <= set(ids)
    for uid, (domain, name, state) in expected.items():
        st = hass.states.get(ids[uid])
        assert ids[uid].startswith(f"{domain}."), uid
        assert (st.attributes["friendly_name"], st.state) == (name, state), uid


async def test_unload(hass, hub_api):
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    await _setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_refused_key_starts_reauthentication(hass, hub_api):
    hub_api["get_devices"].side_effect = CozifyHubAuthError("refused")
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_a_failing_room_list_does_not_stop_the_hub(hass, hub_api):
    hub_api["get_rooms"].side_effect = TimeoutError()
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED


async def test_version_1_entry_is_migrated_with_its_entities(hass, hub_api):
    v1 = {"email": "user@example.com", "hub_host": HUB_IP, "hub_port": 8893, "cloud_token": "cloud-token",
          "hub_token": "hub-key", "hub_id": HUB_ID}
    entry = MockConfigEntry(domain=DOMAIN, version=1, unique_id=HUB_ID, title="Cozify HUB", data=v1)
    entry.add_to_hass(hass)
    reg = er.async_get(hass)
    old_light = reg.async_get_or_create("light", DOMAIN, f"{DOMAIN}_dev-light", config_entry=entry,
                                        suggested_object_id="ceiling")
    old_power = reg.async_get_or_create("sensor", DOMAIN, f"{DOMAIN}_dev-plug_activePower", config_entry=entry,
                                        suggested_object_id="plug_power")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert entry.version == 2
    assert "hub_port" not in entry.data and entry.data["connection_mode"] == "local"
    # the same registry entries (same entity ids, history and customisations) under the new unique ids
    assert reg.async_get(old_light.entity_id).unique_id == "dev-light"
    assert reg.async_get(old_power.entity_id).unique_id == "dev-plug_active_power"
    assert hass.states.get(old_power.entity_id).state == "12.5"


async def test_entry_from_a_newer_release_is_refused(hass, hub_api):
    entry = MockConfigEntry(domain=DOMAIN, version=3, unique_id=HUB_ID, data=entry_data())
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR
