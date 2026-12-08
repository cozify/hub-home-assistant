<!-- ha-marketplace:exclude-start -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/cozify_hub/brand/dark_logo@2x.png">
    <img src="custom_components/cozify_hub/brand/logo@2x.png" alt="Cozify" width="280">
  </picture>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=cozify&repository=hub-home-assistant&category=integration"><img src="https://my.home-assistant.io/badges/marketplace_repository.svg" alt="Open your Home Assistant instance and open this repository in the Marketplace."></a>
</p>

<p align="center">
  <a href="https://github.com/cozify/hub-home-assistant/releases/latest"><img src="https://img.shields.io/github/v/release/cozify/hub-home-assistant?label=release" alt="Latest release"></a>
  <a href="https://github.com/cozify/hub-home-assistant/releases"><img src="https://img.shields.io/github/v/release/cozify/hub-home-assistant?include_prereleases&label=pre-release" alt="Latest pre-release"></a>
  <a href="https://github.com/cozify/hub-home-assistant/releases"><img src="https://img.shields.io/github/downloads/cozify/hub-home-assistant/total?label=downloads" alt="Downloads, all releases"></a>
  <a href="https://github.com/cozify/hub-home-assistant/releases/latest"><img src="https://img.shields.io/github/downloads/cozify/hub-home-assistant/latest/total?label=downloads%40latest" alt="Downloads, latest release"></a>
  <a href="https://github.com/cozify/hub-home-assistant/actions/workflows/validate.yml"><img src="https://github.com/cozify/hub-home-assistant/actions/workflows/validate.yml/badge.svg" alt="Validate"></a>
  <a href="https://github.com/cozify/hub-home-assistant/actions/workflows/tests.yml"><img src="https://github.com/cozify/hub-home-assistant/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/cozify/hub-home-assistant/blob/main/LICENSE"><img src="https://img.shields.io/github/license/cozify/hub-home-assistant" alt="License"></a>
</p>
<!-- ha-marketplace:exclude-end -->

# Cozify HUB for Home Assistant

Custom integration for Home Assistant for the **Cozify HUB** product family (ION, ZEN, DIN). It brings
the devices connected to the hub into Home Assistant. For the Cozify HAN meter reader, use the separate
[Cozify HAN integration](https://github.com/cozify/han-home-assistant). A HAN reader that the hub also reads
is shown once: when the Cozify HAN integration has it (matched by serial number), the hub adds only its
status entities to that device, hidden, and leaves the measurements to the HAN integration.

The Cozify HUB is available at <https://www.cozify.fi/products/cozify-ion>.

If you find this integration useful, we would be grateful if you could add a star ⭐ at <https://github.com/cozify/hub-home-assistant>.

> **Support.** Cozify supports this integration on a best-effort basis. It is a contribution to the ecosystem by Cozify and open to the community for further development. Problems can be reported as an issue on GitHub; pull requests are welcome. What changed in each version is in the [releases](https://github.com/cozify/hub-home-assistant/releases).

**Languages.** English is the default. With Home Assistant set to Swedish or Finnish, the setup pages and their messages are in that language. Devices and entities take the names they have in the Cozify app.

## Features

| Platform | Devices |
|---|---|
| `light` | Dimmable lights, colour temperature, RGB/HS colour |
| `switch` | Smart plugs, relays |
| `sensor` | Temperature, humidity, pressure, lux, CO₂, VOC, power, energy, power, current and voltage per phase (L1–L3), water flow, battery, signal |
| `binary_sensor` | Motion, door/contact, smoke, moisture, CO, twilight, siren |
| `climate` | Thermostats with target temperature, HVAC modes, presets |
| `cover` | Blinds with position and tilt |
| `fan` | Ventilation units, fan speed |
| `valve` | Water and gas valves with position |
| `scene` | Scene activation |

## Requirements

- Home Assistant 2026.7 or later; the two latest releases are supported.
- A Cozify HUB (ION, ZEN or DIN) on the same network as Home Assistant.
- A Cozify account.

## Installation

### Step 1: Install from the Marketplace

Cozify HUB is in the Home Assistant Marketplace (Home Assistant 2026.11 or later). On older versions, install it from HACS.

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=cozify&repository=hub-home-assistant&category=integration)

1. Go to **Settings → Marketplace** and search for **Cozify HUB**.
2. Open the result and select **Install**, check the version and select **Install** again.
<!-- ha-marketplace:exclude-end -->
3. Restart Home Assistant if Settings → Repairs asks for it.

To try a release candidate before it is released, enable the **Pre-release** switch of the repository under **Settings → Devices & services → Marketplace** (the entity is disabled by default).

### Step 2: Add the integration

Go to **Settings → Devices & services**, select **Add integration** and search for **Cozify HUB**. The setup asks for these, one step at a time:

- **E-mail address**: the address you sign in to the Cozify app with. The Cozify cloud mails a sign-in
  code to it.
- **Sign-in code**: the one-time code in that e-mail. It is single-use and expires quickly; if it has
  expired, start again to get a new one.
- **HUB**: the hubs on your Cozify account that are not set up in Home Assistant yet, by name, with the
  local address where each was found. A single new hub is used without asking; the list is shown when
  there are several, or when a hub is set up already. The list also has an address field: enter the new
  address of a hub set up already there to update it. To add another hub of the same account later, add
  the integration again: only the hubs not yet set up are offered.
- **The HUB's IP address (e.g. 192.0.2.75)**: asked only when the hub was not found on the local network
  (for example when it is at another location, or Home Assistant reaches the internet through a
  different connection than the hub). Find it in your router's list of connected devices or in the Cozify
  app. Give it a fixed address (a DHCP reservation in the router) so it does not change; if it does
  change, add the integration again and enter the new address: the existing hub takes it.

Before anything is saved, Home Assistant checks that the hub you chose answers at the address. The errors
say what went wrong: nothing answers at the address, something that is not a Cozify HUB answers, a
different hub answers, the hub is not on the account you signed in with, or the Cozify cloud did not list
all of the account's hubs (try again).

The integration gets the hub's key through the Cozify cloud and then talks to the hub directly on the
local network.

## Removing

Settings → Devices & services → **Cozify HUB** → ⋮ → **Delete**. Then remove the integration from the
Marketplace (Settings → Marketplace → Cozify HUB → ⋮ → **Remove**) and restart Home Assistant. Nothing
is changed on the hub or in your Cozify account.

## How it works

- Sign-in: e-mail and one-time code → a Cozify cloud token → the hubs' own keys, from both Cozify clouds
  (one account and one sign-in serve both). The hubs are shown by the name in their key.
- Finding the hub: the Cozify cloud lists the local addresses of the hubs behind the same public internet
  address as Home Assistant (`GET /ui/0.2/hub/lan_ip`). Each address is asked who it is
  (`http://<address>:8893/hub`, no key needed), and only the hubs on your account are used. The hub id
  from that answer is the hub's identity in Home Assistant.
- The hub is a device of its own in Home Assistant (name and firmware version from the hub); the devices
  connected to it are shown as connected via the hub.
- The hub is polled over its local API, `http://<hub-ip>:8893/cc/<api version>/`, on the local network, every
  10 seconds. A change made from Home Assistant is read back right away.
- The hub's firmware version picks the API version (`1.14.12.20` → `1.14`) and the Cozify cloud the hub uses
  (`api.cozify.fi` before 1.14.15, `cloudapi.cozify.io` from 1.14.15). When the hub is updated, the integration
  notices, reads the new version and carries on.
- If the hub refuses the key, Home Assistant asks you to sign in again (Settings → Devices & services).
- If the hub stops answering, its entities become unavailable. The log says so once, and once more when
  the hub is back, not on every poll. A device the hub reports unreachable is unavailable on its own.
- A command the hub does not take fails the action with an error, so automations and scripts see it.

## Troubleshooting

- **Could not connect to the Cozify cloud:** check Home Assistant's internet connection and try again.
- **Nothing answers at this address:** check that the hub answers at `http://<hub-ip>:8893/hub` in a
  browser on the same network as Home Assistant.
- **Invalid code:** one-time codes are single-use and expire quickly; request a new one.
- Debug logging in `configuration.yaml`:
  ```yaml
  logger:
    default: warning
    logs:
      custom_components.cozify_hub: debug
  ```

## Development, versions and releases

**Contributing.** This repository is the source. Fork `cozify/hub-home-assistant`, make your change on
a branch of your fork and open a pull request against `main`. Keep the pull request to one topic,
include tests, and leave the version number alone: it is set when a release is made. Code is always
English; text that users see goes in the translation files (`translations/en.json`, `fi.json`,
`sv.json` and `strings.json`). Never include anything from your own home (serial numbers, hub ids,
addresses, names of people, places or devices, screenshots). Pull requests are merged after review and
green checks. More in [CONTRIBUTING](.github/CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).

**Development happens on `main`.** Changes land there through pull requests; `main` is what the next
release is made from.

**Versions** follow semantic versioning: `X.Y.Z`, where Z is a fix, Y adds features, and X means users
must do something when they update. Release candidates are `X.Y.Z-rcN`. Tags have no `v` prefix.

**Releases** are made from `main`, release candidates included. A release candidate is published as a
GitHub pre-release; only users who turn on the Pre-release switch in the Marketplace are offered it.
Fixes found in testing go to `main` and into the next candidate. When a candidate has been tested on a
real Cozify HUB and a maintainer has approved the release, `X.Y.Z` is published from `main` as a regular
GitHub release. The Marketplace offers it to everyone within about 10 hours.

**Supported Home Assistant versions:** the two latest releases are supported, and the integration
works back to the version in `hacs.json`.

---
*Note: Cozify Oy develops and tests this integration. Support is given on a best-effort basis.*
