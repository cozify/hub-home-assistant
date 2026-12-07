"""Cozify HUB API client."""
from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urlencode

import aiohttp

from .const import (
    API_URLS,
    API_URLS_FALLBACK,
    API_ENVIRONMENT_PRODUCTION,
    COZIFY_API_VERSION,
    COZIFY_LOCAL_API_PORT,
    CONNECTION_MODE_LOCAL,
)

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=15)
LOCAL_INFO_TIMEOUT = aiohttp.ClientTimeout(total=5)


class CozifyHubApiError(Exception):
    """Base exception for Cozify HUB API errors."""


class CozifyHubAuthError(CozifyHubApiError):
    """Authentication error."""


class CozifyHubConnectionError(CozifyHubApiError):
    """Connection error."""


class CozifyHubApi:
    """Cozify HUB API client supporting local and cloud connection modes."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        hub_token: str,
        connection_mode: str = CONNECTION_MODE_LOCAL,
        cloud_token: str | None = None,
        hub_host: str | None = None,
        api_environment: str = API_ENVIRONMENT_PRODUCTION,
    ) -> None:
        self._session = session
        self._hub_token = hub_token
        self._connection_mode = connection_mode
        self._cloud_token = cloud_token
        self._hub_host = hub_host
        self._api_environment = api_environment
        self._cloud_base_url = API_URLS.get(api_environment, API_URLS[API_ENVIRONMENT_PRODUCTION])
        self._cloud_fallback_url = API_URLS_FALLBACK.get(api_environment)

    def update_tokens(self, cloud_token: str | None = None, hub_token: str | None = None) -> None:
        """Update tokens."""
        if cloud_token:
            self._cloud_token = cloud_token
        if hub_token:
            self._hub_token = hub_token

    @property
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._connection_mode == CONNECTION_MODE_LOCAL:
            headers["Authorization"] = self._hub_token
        else:
            headers["Authorization"] = self._cloud_token
            headers["X-Hub-Key"] = self._hub_token
        return headers

    def _build_url(self, endpoint: str) -> str:
        if self._connection_mode == CONNECTION_MODE_LOCAL:
            return f"http://{self._hub_host}:{COZIFY_LOCAL_API_PORT}/cc/{COZIFY_API_VERSION}/{endpoint}"
        return f"{self._cloud_base_url}/hub/remote/cc/{COZIFY_API_VERSION}/{endpoint}"

    async def _request(self, method: str, endpoint: str, data: Any = None) -> Any:
        url = self._build_url(endpoint)
        # Local mode uses HTTP — no SSL needed. Cloud uses HTTPS with SSL.
        kwargs: dict = {"headers": self._headers, "json": data}
        if self._connection_mode != CONNECTION_MODE_LOCAL:
            kwargs["ssl"] = True
        try:
            async with asyncio.timeout(15):
                async with self._session.request(method, url, **kwargs) as resp:
                    _LOGGER.debug("%s %s: %s", method, endpoint, resp.status)
                    if resp.status in (401, 403):
                        raise CozifyHubAuthError(f"The hub refused the key ({resp.status})")
                    if resp.status == 408:
                        raise CozifyHubConnectionError("Hub not connected to cloud (408)")
                    resp.raise_for_status()
                    text = await resp.text()
                    if not text:
                        return {}
                    try:
                        return await resp.json(content_type=None)
                    except Exception:
                        return text
        except TimeoutError as err:
            raise CozifyHubConnectionError(f"Timeout: {method} {endpoint}") from err
        except aiohttp.ClientError as err:
            raise CozifyHubConnectionError(f"{method} {endpoint}: {type(err).__name__}") from err

    # ── Hub Info ──

    async def get_hub_info(self) -> dict[str, Any]:
        """Get hub information."""
        if self._connection_mode == CONNECTION_MODE_LOCAL:
            url = f"http://{self._hub_host}:{COZIFY_LOCAL_API_PORT}/hub"
            async with self._session.get(url, headers=self._headers, timeout=TIMEOUT) as resp:
                resp.raise_for_status()
                return await resp.json(content_type=None)
        else:
            url = f"{self._cloud_base_url}/hub/remote/hub"
            async with self._session.get(url, headers=self._headers, ssl=True, timeout=TIMEOUT) as resp:
                resp.raise_for_status()
                return await resp.json(content_type=None)

    # ── Devices ──

    async def get_devices(self) -> dict[str, Any]:
        return await self._request("GET", "devices")

    async def get_rooms(self) -> dict[str, Any]:
        return await self._request("GET", "rooms")

    async def get_scenes(self) -> dict[str, Any]:
        return await self._request("GET", "scenes")

    async def get_rules(self) -> dict[str, Any]:
        return await self._request("GET", "rules")

    async def get_groups(self) -> dict[str, Any]:
        return await self._request("GET", "groups")

    async def get_alarms(self) -> dict[str, Any]:
        return await self._request("GET", "alarms")

    # ── Device Commands ──

    async def turn_on(self, device_id: str) -> None:
        await self._request("PUT", "devices/command", [{"id": device_id, "type": "CMD_DEVICE_ON"}])

    async def turn_off(self, device_id: str) -> None:
        await self._request("PUT", "devices/command", [{"id": device_id, "type": "CMD_DEVICE_OFF"}])

    async def set_brightness(self, device_id: str, brightness: float) -> None:
        """Set brightness 0.0–1.0."""
        await self._request("PUT", "devices/command", [{
            "id": device_id, "type": "CMD_DEVICE",
            "state": {"type": "STATE_LIGHT", "brightness": brightness},
        }])

    async def set_color_hs(self, device_id: str, hue_rad: float, saturation: float,
                            brightness: float | None = None) -> None:
        """Set color. hue in radians (0–2π), saturation 0.0–1.0."""
        state: dict[str, Any] = {
            "type": "STATE_LIGHT", "colorMode": "hs",
            "hue": hue_rad, "saturation": saturation,
        }
        if brightness is not None:
            state["brightness"] = brightness
        await self._request("PUT", "devices/command", [{"id": device_id, "type": "CMD_DEVICE", "state": state}])

    async def set_color_temperature(self, device_id: str, kelvin: int,
                                     brightness: float | None = None) -> None:
        """Set color temperature in Kelvin."""
        state: dict[str, Any] = {"type": "STATE_LIGHT", "colorMode": "ct", "temperature": kelvin}
        if brightness is not None:
            state["brightness"] = brightness
        await self._request("PUT", "devices/command", [{"id": device_id, "type": "CMD_DEVICE", "state": state}])

    async def _set_state(self, device_id: str, state: dict[str, Any]) -> None:
        """CMD_DEVICE with a partial state. The hub ignores a state without its ``type``."""
        await self._request("PUT", "devices/command", [{"id": device_id, "type": "CMD_DEVICE", "state": state}])

    async def set_target_temperature(self, device_id: str, temperature: float) -> None:
        """Thermostat setpoint in °C."""
        await self._set_state(device_id, {"type": "STATE_THERMOSTAT", "targetTemp": temperature})

    async def set_shutter_lift(self, device_id: str, lift_pct: int) -> None:
        """Shutter lift 0–100, 0 = open, 100 = closed."""
        await self._set_state(device_id, {"type": "STATE_SHUTTER", "liftPct": lift_pct})

    async def set_shutter_tilt(self, device_id: str, tilt_pct: int) -> None:
        """Shutter tilt 0–100."""
        await self._set_state(device_id, {"type": "STATE_SHUTTER", "tiltPct": tilt_pct})

    async def set_shutter_open(self, device_id: str, is_open: bool) -> None:
        """Open or close a shutter that has no position (isOn means open)."""
        await self._set_state(device_id, {"type": "STATE_SHUTTER", "isOn": is_open})

    async def set_ventilation(self, device_id: str, *, mode: int | None = None, fan_mode: int | None = None,
                              fireplace: bool | None = None) -> None:
        """Ventilation unit: mode TRAVELING 1, AWAY 2, HOME 3, BOOST 4; fanMode MIN 1 … MAX 5, AUTO 6;
        the fireplace function on or off."""
        state: dict[str, Any] = {"type": "STATE_VENTILATION"}
        if mode is not None:
            state["mode"] = mode
        if fan_mode is not None:
            state["fanMode"] = fan_mode
        if fireplace is not None:
            state["fn_fireplace"] = fireplace
        await self._set_state(device_id, state)

    async def set_valve_position(self, device_id: str, fraction: float) -> None:
        """Valve opening as a fraction 0–1."""
        await self._set_state(device_id, {"type": "STATE_VALVE", "openPct": fraction})

    # ── Scene Commands ──

    async def activate_scene(self, scene_id: str) -> None:
        await self._request("PUT", "scenes/command", [{"id": scene_id, "type": "CMD_SCENE_ON"}])

    async def deactivate_scene(self, scene_id: str) -> None:
        await self._request("PUT", "scenes/command", [{"id": scene_id, "type": "CMD_SCENE_OFF"}])


class CozifyHubAuth:
    """Sign in to the Cozify cloud and get the hubs' keys."""

    def __init__(self, session: aiohttp.ClientSession,
                 api_environment: str = API_ENVIRONMENT_PRODUCTION) -> None:
        self._session = session
        self._base_url = API_URLS.get(api_environment, API_URLS[API_ENVIRONMENT_PRODUCTION])
        self._fallback_url = API_URLS_FALLBACK.get(api_environment)

    async def _call(self, method: str, path: str, *, data: str | None = None,
                    headers: dict | None = None, as_json: bool = False) -> Any:
        """Call the cloud, trying the fallback address if the main one refuses the path."""
        urls = [self._base_url] + ([self._fallback_url] if self._fallback_url else [])
        status = 0
        try:
            for base in urls:
                async with self._session.request(method, f"{base}{path}", data=data,
                                                 headers=headers or {}, timeout=TIMEOUT) as resp:
                    status = resp.status
                    if status in (401, 403, 404) and base != urls[-1]:
                        continue
                    if status in (400, 401, 403):
                        raise CozifyHubAuthError(f"The Cozify cloud refused the request ({status})")
                    resp.raise_for_status()
                    return await resp.json(content_type=None) if as_json else await resp.text()
        except TimeoutError as err:
            raise CozifyHubConnectionError("Timeout calling the Cozify cloud") from err
        except aiohttp.ClientResponseError as err:
            raise CozifyHubConnectionError(f"The Cozify cloud answered {err.status}") from err
        except aiohttp.ClientError as err:
            raise CozifyHubConnectionError(f"Cozify cloud: {type(err).__name__}") from err
        raise CozifyHubConnectionError(f"The Cozify cloud answered {status}")

    async def request_otp(self, email: str) -> None:
        """Ask the cloud to mail a one-time sign-in code."""
        await self._call("POST", f"/user/requestlogin?{urlencode({'email': email})}")

    async def verify_otp(self, email: str, otp: str) -> str:
        """Sign in with the one-time code; returns the cloud token."""
        token = await self._call(
            "POST", "/user/emaillogin",
            data=urlencode({"email": email, "password": otp}),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        return token.strip().strip('"')

    async def get_hub_keys(self, cloud_token: str) -> dict[str, str]:
        """The account's hubs: hub id → hub key."""
        return await self._call("GET", "/user/hubkeys", headers={"Authorization": cloud_token}, as_json=True)

    async def refresh_session(self, cloud_token: str) -> str:
        """Refresh the cloud token (it expires after about 28 days)."""
        token = await self._call("POST", "/user/refreshsession", headers={"Authorization": cloud_token})
        return token.strip().strip('"')

    async def get_hub_info_local(self, hub_host: str) -> dict[str, Any]:
        """The hub's own description from its local /hub endpoint (no key needed)."""
        url = f"http://{hub_host}:{COZIFY_LOCAL_API_PORT}/hub"
        try:
            async with self._session.get(url, timeout=LOCAL_INFO_TIMEOUT) as resp:
                if resp.ok:
                    data = await resp.json(content_type=None)
                    return {"online": True, "reachable": True, **data}
                return {"online": False, "reachable": True}
        except (TimeoutError, aiohttp.ClientError):
            return {"online": False, "reachable": False}
