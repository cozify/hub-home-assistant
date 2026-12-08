"""Cozify HUB integration: ION, ZEN and DIN hubs on the local network."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CozifyHubApi, CozifyHubApiError
from .const import (
    API_ENVIRONMENT_PRODUCTION,
    CONF_API_ENVIRONMENT,
    CONF_CLOUD_TOKEN,
    CONF_CONNECTION_MODE,
    CONF_HUB_HOST,
    CONF_HUB_ID,
    CONF_HUB_NAME,
    CONF_HUB_PORT,
    CONF_HUB_TOKEN,
    CONF_HUB_VERSION,
    CONNECTION_MODE_CLOUD,
    CONNECTION_MODE_LOCAL,
    DOMAIN,
    MANUFACTURER,
    PLATFORMS,
)
from .coordinator import CozifyHubCoordinator
from .han_link import HAN_READER, find_han_device, hub_device

_LOGGER = logging.getLogger(__name__)

type CozifyHubConfigEntry = ConfigEntry[CozifyHubCoordinator]

# Entity keys of the 0.0.x releases (config entry version 1) and the keys that replaced them in 0.1.0.
_V1_KEYS = {
    "temperature": "temperature",
    "humidity": "humidity",
    "pressure": "pressure",
    "activePower": "active_power",
    "totalPower": "total_power",
    "selfMotion": "motion",
    "contact": "open",
}


async def async_setup_entry(hass: HomeAssistant, entry: CozifyHubConfigEntry) -> bool:
    """Set up a Cozify HUB."""
    session = async_get_clientsession(hass)
    connection_mode = entry.data.get(CONF_CONNECTION_MODE, CONNECTION_MODE_LOCAL)
    api = CozifyHubApi(
        session=session,
        hub_token=entry.data[CONF_HUB_TOKEN],
        connection_mode=connection_mode,
        hub_host=entry.data.get(CONF_HUB_HOST) if connection_mode == CONNECTION_MODE_LOCAL else None,
        cloud_token=entry.data.get(CONF_CLOUD_TOKEN) if connection_mode == CONNECTION_MODE_CLOUD else None,
        api_environment=entry.data.get(CONF_API_ENVIRONMENT, API_ENVIRONMENT_PRODUCTION),
        hub_version=entry.data.get(CONF_HUB_VERSION),
    )
    coordinator = CozifyHubCoordinator(
        hass, api,
        hub_name=entry.data.get(CONF_HUB_NAME, "Cozify HUB"),
        connection_mode=connection_mode,
        entry=entry,
    )
    try:
        await api.refresh_version()  # the hub may have been updated since the last start
    except CozifyHubApiError as err:
        _LOGGER.debug("Reading the hub's version failed: %s", err)  # the first refresh reports an unreachable hub
    await coordinator.async_config_entry_first_refresh()
    if api.hub_version and api.hub_version != entry.data.get(CONF_HUB_VERSION):
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HUB_VERSION: api.hub_version})
    entry.runtime_data = coordinator
    _register_hub_device(hass, entry, api)  # before the platforms: their devices are connected via the hub
    _link_han_readers(hass, coordinator)
    was_on = _entity_devices(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _remove_entities_no_longer_made(hass, entry, coordinator)
    _remove_linked_hub_devices(hass, entry, coordinator)
    _set_linked_visibility(hass, entry, coordinator, was_on)
    changed = _han_change_listener(hass, entry, coordinator)
    entry.async_on_unload(hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, changed))
    changed(None)  # a change while the platforms were set up, before the listener
    return True


@callback
def _link_han_readers(hass: HomeAssistant, coordinator: CozifyHubCoordinator) -> None:
    """Find the HAN readers that the Cozify HAN integration also shows (see han_link)."""
    coordinator.han_links = _han_links(hass, coordinator)


def _han_links(hass: HomeAssistant, coordinator: CozifyHubCoordinator) -> dict[str, str]:
    return {
        device_id: han.id
        for device_id, device in coordinator.data["devices"].items()
        if (han := find_han_device(hass, device))
    }


@callback
def _entity_devices(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, str | None]:
    return {e.entity_id: e.device_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}


@callback
def _set_linked_visibility(hass: HomeAssistant, entry: ConfigEntry, coordinator: CozifyHubCoordinator,
                           was_on: dict[str, str | None]) -> None:
    """When a reader becomes linked, hide the hub's entities of it; when the link is gone, show the ones this
    integration hid. Only at those moments, so a user's own Show or Hide later is kept."""
    ent_reg, linked_to = er.async_get(hass), set(coordinator.han_links.values())
    for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        if entity.entity_id not in was_on or entity.device_id == was_on[entity.entity_id]:
            continue  # new (created hidden or not) or on the same device as before
        if entity.device_id in linked_to and entity.hidden_by is None:
            ent_reg.async_update_entity(entity.entity_id, hidden_by=er.RegistryEntryHider.INTEGRATION)
        elif entity.device_id not in linked_to and entity.hidden_by is er.RegistryEntryHider.INTEGRATION:
            ent_reg.async_update_entity(entity.entity_id, hidden_by=None)


@callback
def _remove_linked_hub_devices(hass: HomeAssistant, entry: ConfigEntry, coordinator: CozifyHubCoordinator) -> None:
    """An older setup made a device of the hub's own for a reader the Cozify HAN integration shows: remove the
    hub's measurement entities of it and the device, now that its status entities are on the HAN's device."""
    ent_reg, dev_reg = er.async_get(hass), dr.async_get(hass)
    for device_id in coordinator.han_links:
        own = hub_device(hass, entry.entry_id, device_id)
        if own is None:
            continue
        for entity in _hub_entities(ent_reg, entry, own.id):
            ent_reg.async_remove(entity.entity_id)
        if not er.async_entries_for_device(ent_reg, own.id, include_disabled_entities=True):
            dev_reg.async_update_device(own.id, remove_config_entry_id=entry.entry_id)


def _hub_entities(ent_reg: er.EntityRegistry, entry: ConfigEntry, device_id: str) -> list[er.RegistryEntry]:
    return [e for e in er.async_entries_for_device(ent_reg, device_id, include_disabled_entities=True)
            if e.config_entry_id == entry.entry_id]


def _han_change_listener(hass: HomeAssistant, entry: ConfigEntry, coordinator: CozifyHubCoordinator):
    """Reload when a HAN reader starts or stops being shown by the Cozify HAN integration, so the hub's entities
    move to the right device."""
    reloading = False

    @callback
    def changed(event) -> None:
        nonlocal reloading
        if reloading or not any(d.get("type") == HAN_READER for d in coordinator.data["devices"].values()):
            return
        if _han_links(hass, coordinator) != coordinator.han_links:
            reloading = True  # one reload for a burst of registry events; the next setup listens anew
            hass.config_entries.async_schedule_reload(entry.entry_id)
    return changed


@callback
def _register_hub_device(hass: HomeAssistant, entry: ConfigEntry, api: CozifyHubApi) -> None:
    """The hub itself as a device, identified by its hub id; the devices connected to it point to it."""
    hub_id = entry.data.get(CONF_HUB_ID) or entry.unique_id
    if not hub_id:
        return
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, hub_id)},
        name=api.hub_info.get("name") or entry.data.get(CONF_HUB_NAME) or entry.title,
        manufacturer=MANUFACTURER,
        model="Cozify HUB",
        sw_version=api.hub_version,
    )


@callback
def _remove_entities_no_longer_made(hass: HomeAssistant, entry: ConfigEntry, coordinator: CozifyHubCoordinator) -> None:
    """Remove the entities an older release made that this one does not (a light's colour temperature read as a
    temperature sensor, a thermostat's separate switch), for devices the hub still has. A device the hub does not
    list right now keeps its entities."""
    ent_reg, dev_reg = er.async_get(hass), dr.async_get(hass)
    present = set(coordinator.data["devices"])
    for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        if entity.disabled_by:
            continue  # a disabled entity has no state either way; leave it to the user
        state = hass.states.get(entity.entity_id)
        if state is not None and not state.attributes.get("restored"):
            continue  # made in this setup
        device = dev_reg.async_get(entity.device_id) if entity.device_id else None
        hub_ids = {ident for domain, ident in (device.identifiers if device else ()) if domain == DOMAIN}
        if hub_ids & present:
            _LOGGER.info("Removing %s: this release no longer provides it", entity.entity_id)
            ent_reg.async_remove(entity.entity_id)


async def async_unload_entry(hass: HomeAssistant, entry: CozifyHubConfigEntry) -> bool:
    """Unload a Cozify HUB."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Bring an entry made by an older release up to the current version."""
    if entry.version > 2:
        return False  # made by a newer release; refuse rather than guess

    if entry.version == 1:
        # 0.0.x: local connection with a configurable port, entity unique ids prefixed with the domain.
        data = {k: v for k, v in entry.data.items() if k != CONF_HUB_PORT}
        data.setdefault(CONF_CONNECTION_MODE, CONNECTION_MODE_LOCAL)
        data.setdefault(CONF_API_ENVIRONMENT, API_ENVIRONMENT_PRODUCTION)
        data.setdefault(CONF_HUB_NAME, entry.title or "Cozify HUB")

        prefix = f"{DOMAIN}_"

        @callback
        def _new_unique_id(entity: er.RegistryEntry) -> dict[str, str] | None:
            uid = entity.unique_id
            if not uid.startswith(prefix) or uid.startswith(f"{prefix}scene_"):
                return None  # not ours, or a scene, whose unique id kept its prefix in version 2
            rest = uid[len(prefix):]
            for old, new in _V1_KEYS.items():
                if rest.endswith(f"_{old}"):
                    return {"new_unique_id": f"{rest[: -len(old) - 1]}_{new}"}
            return {"new_unique_id": rest}

        await er.async_migrate_entries(hass, entry.entry_id, _new_unique_id)
        hass.config_entries.async_update_entry(entry, data=data, version=2, minor_version=1)
        _LOGGER.info("Cozify HUB entry migrated from version 1 to 2")

    return True
