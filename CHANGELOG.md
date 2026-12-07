# Changelog

## 0.2.0-rc2 – 2026-12-07

The integration now follows the hub's firmware version: it uses the hub API version and the Cozify cloud that the hub's firmware uses, and keeps working when the hub is updated.

**Do I need to do anything?** No. Update and restart Home Assistant.

<details>
<summary>Technical details</summary>

- The hub's version, read from its local `/hub` during setup, gives the API prefix (`/cc/1.14/` for 1.14.x) and the cloud: `api.cozify.fi` before 1.14.15, `cloudapi.cozify.io` from 1.14.15. The account and the sign-in are the same on both, so signing in tries one and then the other.
- When the hub answers `410 Gone` after a firmware update, the integration reads the version again, retries with the new prefix and stores the version.
- The `cloud2.cozify.fi` fallback is gone: it is the hub's own address, not one for clients.

</details>

## 0.2.0-rc1 – 2026-12-07

Cozify now maintains the integration, and this release brings it to the Silver level of the Home Assistant integration quality scale. Commands now reach the hub in the format its firmware expects, so thermostats, blinds, ventilation units and valves work as they should. Names no longer repeat the device name, and the hub can be signed in again from Home Assistant when its key changes.

**Do I need to do anything?** No. Update and restart Home Assistant. Entity ids, history and automations stay as they are. Names get shorter ("Hall sensor Motion" instead of "Hall sensor Hall sensor Motion"). Two kinds of entity that were wrong are removed: a light's colour temperature shown as a temperature sensor, and a thermostat's separate switch (the thermostat itself turns on and off). If you installed 0.0.x, its entities are carried over too.

<details>
<summary>Technical details</summary>

- Commands checked against the hub firmware: thermostat setpoint (`targetTemp`), shutter lift and tilt (0 = open), valve position as a fraction, ventilation mode, fan speed and fireplace function.
- `TEMPERATURE` (°C) and `COLOR_TEMP` (K) share the state key `temperature`; only a thermometer gives a temperature reading.
- Re-authentication through the Cozify account when the hub refuses the key; clear errors for a wrong e-mail, code or address.
- A command the hub does not take fails the action with an error.
- The hub going away and coming back is logged once each, not on every poll; entities are unavailable while the hub does not answer, when the hub reports a device unreachable, and when a device is gone from the hub.
- Config entries from 0.0.x are migrated (entity unique ids kept).
- Entities an older release made and this one does not are removed for devices the hub still lists.
- Climate uses the temperature members of Home Assistant 2026.12 and keeps working on 2026.7–2026.11.
- New brand images, English, Finnish and Swedish translations, tests on Home Assistant 2026.7–2026.12.
- Not yet tested on a real hub: this release candidate is for that.

</details>

## 0.1.2 – 2026-04-01

The Cozify HUB integration rewritten on the Cozify API, with all common device types.

**Do I need to do anything?** No.

<details>
<summary>Technical details</summary>

- Rewritten on the Cozify API v2 documentation; setup through the Cozify account (e-mail and a one-time code), then local connection to the hub.
- Platforms: light, switch, sensor, binary sensor, climate, cover, fan, valve, scene.
- Correct command format (`CMD_DEVICE_ON/OFF`, `CMD_DEVICE` with state objects) and units (brightness and saturation 0.0–1.0, hue in radians).
- Devices, rooms, scenes, groups and alarms are fetched in parallel; token refresh; several hubs.

</details>

## 0.0.4 – 2026-03-29

- First release, cloud connection only.
