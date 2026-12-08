"""A HAN reader that is also set up in the Cozify HAN integration is one device, not two.

The hub lists a Cozify HAN reader (type HAN_READER) that it reads over the LAN. When the same reader is set up in
the Cozify HAN integration (domain cozify_han), the hub does not make a device of its own for it: its status
entities join the HAN integration's device, hidden by default, and its measurements are left to the HAN
integration.

The HAN integration identifies a reader by its uuid and shows its serial number. The hub keeps the uuid to itself,
so the serial number (in the hub's model, "HAN <serial>") is what matches; a uuid is used when the hub reports one.
"""
from __future__ import annotations

import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN

HAN_DOMAIN = "cozify_han"
HAN_READER = "HAN_READER"
_SERIAL = re.compile(r"\b(SN-[A-Z0-9]+-[A-Z0-9]+)\b", re.IGNORECASE)


def han_serial(device: dict) -> str | None:
    """The reader's serial number as the hub reports it, in its model ("HAN <serial>") or name."""
    for text in (device.get("model"), device.get("name")):
        if isinstance(text, str) and (match := _SERIAL.search(text)):
            return match.group(1).upper()
    return None


def _han_uuids(device: dict) -> set[str]:
    """The uuids the reader may have: the one the hub reports, otherwise its hub id (which may be the uuid)."""
    if device.get("uuid"):
        return {str(device["uuid"]).lower()}
    return {str(device["id"]).lower()} if device.get("id") else set()


def _is_han_device(hass: HomeAssistant, device: dr.DeviceEntry) -> bool:
    """A device of a Cozify HAN config entry that is not disabled. Whether that entry has loaded yet does not
    matter: at startup the hub may be set up first, and the reader is the same device either way."""
    if not any(domain == HAN_DOMAIN for domain, _ in device.identifiers):
        return False
    return any((entry := hass.config_entries.async_get_entry(entry_id)) and entry.domain == HAN_DOMAIN
               and not entry.disabled_by for entry_id in device.config_entries)


def find_han_device(hass: HomeAssistant, device: dict) -> dr.DeviceEntry | None:
    """The Cozify HAN integration's device for this hub device, if it is a HAN reader set up there."""
    if device.get("type") != HAN_READER:
        return None
    # a uuid the hub reports decides; the serial number (from a name that a user may edit) only without one
    serial, uuids = (None if device.get("uuid") else han_serial(device)), _han_uuids(device)
    for candidate in dr.async_get(hass).devices.values():
        if not _is_han_device(hass, candidate):
            continue
        ids = {str(ident).lower() for domain, ident in candidate.identifiers if domain == HAN_DOMAIN}
        if uuids & ids or (serial and (candidate.serial_number or "").upper() == serial):
            return candidate
    return None


def hub_device(hass: HomeAssistant, entry_id: str, device_id: str) -> dr.DeviceEntry | None:
    """The hub's own device for a hub device id (identifiers are unique per config entry since 2026.12)."""
    reg = dr.async_get(hass)
    if hasattr(reg, "async_get_device_by_identifier"):
        return reg.async_get_device_by_identifier((DOMAIN, device_id), entry_id)
    return reg.async_get_device(identifiers={(DOMAIN, device_id)})
