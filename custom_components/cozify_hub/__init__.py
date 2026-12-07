"""Cozify HUB integration: ION, ZEN and DIN hubs on the local network."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CozifyHubApi
from .const import (
    API_ENVIRONMENT_PRODUCTION,
    CONF_API_ENVIRONMENT,
    CONF_CLOUD_TOKEN,
    CONF_CONNECTION_MODE,
    CONF_HUB_HOST,
    CONF_HUB_NAME,
    CONF_HUB_PORT,
    CONF_HUB_TOKEN,
    CONNECTION_MODE_CLOUD,
    CONNECTION_MODE_LOCAL,
    DOMAIN,
    PLATFORMS,
)
from .coordinator import CozifyHubCoordinator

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
    )
    coordinator = CozifyHubCoordinator(
        hass, api,
        hub_name=entry.data.get(CONF_HUB_NAME, "Cozify HUB"),
        connection_mode=connection_mode,
        entry=entry,
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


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
