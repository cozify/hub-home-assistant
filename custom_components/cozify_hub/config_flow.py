"""Config flow for Cozify HUB."""
from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CozifyHubAuth, CozifyHubAuthError, CozifyHubConnectionError
from .const import (
    API_ENVIRONMENT_PRODUCTION,
    CONF_API_ENVIRONMENT,
    CONF_CLOUD_TOKEN,
    CONF_CONNECTION_MODE,
    CONF_EMAIL,
    CONF_HUB_HOST,
    CONF_HUB_ID,
    CONF_HUB_NAME,
    CONF_HUB_TOKEN,
    CONF_HUB_VERSION,
    CONNECTION_MODE_LOCAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class CozifyHubConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a Cozify HUB.

    1. E-mail of the Cozify account; the cloud mails a one-time code.
    2. The code; the cloud returns the account's hub keys.
    3. The hub's local IP address; the hub tells its id, which picks its key, and its firmware version, which picks
       the hub API version and the cloud the hub uses. The account and the sign-in are the same in either cloud.

    Re-authentication runs steps 1–2 again and replaces the keys of the existing entry.
    """

    VERSION = 2
    MINOR_VERSION = 1

    def __init__(self) -> None:
        self._email: str | None = None
        self._cloud_token: str | None = None
        self._hub_keys: dict[str, str] = {}
        self._hub_version: str | None = None
        self._auth_client: CozifyHubAuth | None = None

    def _auth(self) -> CozifyHubAuth:
        """One client for the whole flow, so every step talks to the cloud address that answered first."""
        if self._auth_client is None:
            self._auth_client = CozifyHubAuth(
                async_get_clientsession(self.hass), API_ENVIRONMENT_PRODUCTION, hub_version=self._hub_version
            )
        return self._auth_client

    async def _has_key_for(self, hub_id: str) -> bool:
        """Whether the account has the hub's key, asking every cloud address if the first one did not list it."""
        if hub_id not in self._hub_keys and self._cloud_token:
            self._hub_keys = {**await self._auth().get_all_hub_keys(self._cloud_token), **self._hub_keys}
        return hub_id in self._hub_keys

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Step 1: the account's e-mail address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            try:
                await self._auth().request_otp(email)
            except CozifyHubAuthError:
                errors["base"] = "invalid_email"
            except CozifyHubConnectionError as err:
                _LOGGER.debug("Requesting the sign-in code failed: %s", err)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error requesting the sign-in code")
                errors["base"] = "unknown"
            else:
                self._email = email
                return await self.async_step_otp()

        reauth = self.source == SOURCE_REAUTH
        default = self._email or (self._get_reauth_entry().data.get(CONF_EMAIL, "") if reauth else "")
        return self.async_show_form(
            step_id="reauth_confirm" if reauth else "user",
            data_schema=vol.Schema({vol.Required(CONF_EMAIL, default=default): str}),
            errors=errors,
        )

    async def async_step_otp(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Step 2: the one-time code; fetch the account's hub keys."""
        errors: dict[str, str] = {}
        if user_input is not None:
            auth = self._auth()
            try:
                self._cloud_token = await auth.verify_otp(self._email or "", user_input["otp"].strip())
                self._hub_keys = await auth.get_hub_keys(self._cloud_token) or {}
            except CozifyHubAuthError:
                errors["base"] = "invalid_auth"
            except CozifyHubConnectionError as err:
                _LOGGER.debug("Signing in failed: %s", err)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error signing in")
                errors["base"] = "unknown"
            else:
                if not self._hub_keys:
                    errors["base"] = "no_hubs"
                elif self.source == SOURCE_REAUTH:
                    return await self._finish_reauth()
                else:
                    return await self.async_step_hub_ip()

        return self.async_show_form(
            step_id="otp",
            data_schema=vol.Schema({vol.Required("otp"): str}),
            errors=errors,
            description_placeholders={"email": self._email or ""},
        )

    async def async_step_hub_ip(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Step 3: the hub's local IP address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            hub_ip = user_input["hub_ip"].strip()
            info = await self._auth().get_hub_info_local(hub_ip)
            hub_id = info.get("hubId", "")
            if not info.get("reachable") or not hub_id:
                errors["base"] = "cannot_connect"
            elif not await self._has_key_for(hub_id):
                errors["base"] = "hub_not_on_account"
            else:
                version = info.get("version")
                await self.async_set_unique_id(hub_id)
                self._abort_if_unique_id_configured(
                    updates={CONF_HUB_HOST: hub_ip, **({CONF_HUB_VERSION: version} if version else {})}
                )
                name = info.get("name") or "Cozify HUB"
                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_CONNECTION_MODE: CONNECTION_MODE_LOCAL,
                        CONF_API_ENVIRONMENT: API_ENVIRONMENT_PRODUCTION,
                        CONF_EMAIL: self._email,
                        CONF_CLOUD_TOKEN: self._cloud_token,
                        CONF_HUB_ID: hub_id,
                        CONF_HUB_TOKEN: self._hub_keys[hub_id],
                        CONF_HUB_NAME: name,
                        CONF_HUB_HOST: hub_ip,
                        CONF_HUB_VERSION: version,
                    },
                )

        return self.async_show_form(
            step_id="hub_ip",
            data_schema=vol.Schema({vol.Required("hub_ip"): str}),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The hub or the cloud refused the stored key: sign in again."""
        self._hub_version = entry_data.get(CONF_HUB_VERSION)
        host = entry_data.get(CONF_HUB_HOST)
        if host:  # the hub may have been updated since: its version picks the cloud to sign in to
            info = await CozifyHubAuth(async_get_clientsession(self.hass)).get_hub_info_local(host)
            self._hub_version = info.get("version") or self._hub_version
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Re-authentication, step 1: the account's e-mail address."""
        return await self.async_step_user(user_input)

    async def _finish_reauth(self) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        hub_id = entry.data.get(CONF_HUB_ID) or entry.unique_id
        if not await self._has_key_for(hub_id):
            return self.async_abort(reason="hub_not_on_account")
        return self.async_update_reload_and_abort(
            entry,
            data_updates={
                CONF_EMAIL: self._email,
                CONF_CLOUD_TOKEN: self._cloud_token,
                CONF_HUB_TOKEN: self._hub_keys[hub_id],
                **({CONF_HUB_VERSION: self._hub_version} if self._hub_version else {}),
            },
        )
