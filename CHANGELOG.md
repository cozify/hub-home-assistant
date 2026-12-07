# Changelog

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
