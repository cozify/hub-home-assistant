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


async def test_refused_key_starts_reauthentication(hass, hub_api, cloud):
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


async def test_version_1_migration_leaves_scenes_and_foreign_ids_alone(hass, hub_api):
    """Scenes kept their prefixed unique id in version 2; an id without the prefix is not from 0.0.x."""
    hub_api["get_scenes"].return_value = {"scene-1": {"id": "scene-1", "name": "Evening"}}
    v1 = {"hub_host": HUB_IP, "hub_port": 8893, "cloud_token": "cloud-token", "hub_token": "hub-key",
          "hub_id": HUB_ID}
    entry = MockConfigEntry(domain=DOMAIN, version=1, unique_id=HUB_ID, title="", data=v1)
    entry.add_to_hass(hass)
    reg = er.async_get(hass)
    scene = reg.async_get_or_create("scene", DOMAIN, f"{DOMAIN}_scene_scene-1", config_entry=entry,
                                    suggested_object_id="evening")
    plain = reg.async_get_or_create("switch", DOMAIN, "dev-plug", config_entry=entry, suggested_object_id="plug")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert entry.data["hub_name"] == "Cozify HUB"  # no title to take the name from
    assert reg.async_get(scene.entity_id).unique_id == f"{DOMAIN}_scene_scene-1"
    assert reg.async_get(plain.entity_id).unique_id == "dev-plug"
    # the scene is the same entity, not a second one next to it
    assert [e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id) if e.domain == "scene"] == [
        scene.entity_id]


async def test_cloud_connection_entry(hass, aioclient_mock):
    """An entry with the cloud connection reads the hub through the cloud's remote path."""
    from .conftest import HubHttp

    hub = HubHttp(aioclient_mock, base="https://cloudapi.cozify.io/ui/0.2/hub/remote/cc/1.14", version="1.14.15.3")
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID,
                            data=entry_data(connection_mode="cloud", hub_host=None))
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    headers = hub.calls("get", "devices")[0][3]
    assert (headers["Authorization"], headers["X-Hub-Key"]) == ("cloud-token", "hub-key")


async def test_entities_no_longer_made_are_removed(hass, hub_api):
    """An entity an older release made for a device the hub still has is removed; others stay."""
    from homeassistant.helpers import device_registry as dr, entity_registry as er

    entry = MockConfigEntry(domain=DOMAIN, version=2, minor_version=1, unique_id=HUB_ID, data=entry_data())
    entry.add_to_hass(hass)
    dev_reg, ent_reg = dr.async_get(hass), er.async_get(hass)
    desk = dev_reg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, "dev-ct")})
    gone = dev_reg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, "dev-unpaired")})
    old = ent_reg.async_get_or_create("sensor", DOMAIN, "dev-ct_temperature", config_entry=entry, device_id=desk.id)
    kept = ent_reg.async_get_or_create("sensor", DOMAIN, "dev-unpaired_power", config_entry=entry, device_id=gone.id)
    disabled = ent_reg.async_get_or_create("sensor", DOMAIN, "dev-ct_rssi", config_entry=entry, device_id=desk.id,
                                           disabled_by=er.RegistryEntryDisabler.USER)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert ent_reg.async_get(old.entity_id) is None
    assert ent_reg.async_get(kept.entity_id) is not None
    assert ent_reg.async_get(disabled.entity_id) is not None
    assert ent_reg.async_get_entity_id("light", DOMAIN, "dev-ct") is not None


async def test_updated_hub_firmware_is_followed_and_remembered(hass, aioclient_mock):
    """The hub was updated while Home Assistant was down: setup reads the new version, uses its prefix, and the
    entry keeps the version for the next start."""
    from .conftest import HUB_IP, HubHttp

    aioclient_mock.get(f"http://{HUB_IP}:8893/cc/1.14/devices", status=410)
    aioclient_mock.get(f"http://{HUB_IP}:8893/hub", json={"hubId": HUB_ID, "version": "1.15.0.1"})
    HubHttp(aioclient_mock, base=f"http://{HUB_IP}:8893/cc/1.15")
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data(hub_version="1.14.16.2"))
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data["hub_version"] == "1.15.0.1"


async def test_entry_without_a_version_gets_one(hass, aioclient_mock):
    """An entry made by 0.1.2 or 0.2.0-rc1 has no version: the first start reads and stores it."""
    from .conftest import HUB_VERSION, HubHttp

    HubHttp(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED and entry.data["hub_version"] == HUB_VERSION


async def test_hub_description_unreadable_at_start_is_not_fatal(hass, aioclient_mock):
    from .conftest import HUB_IP, HubHttp

    aioclient_mock.get(f"http://{HUB_IP}:8893/hub", status=500)
    HubHttp(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED and "hub_version" not in entry.data
