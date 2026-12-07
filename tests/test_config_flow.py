"""Adding a hub, its errors, and signing in again."""
import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.cozify_hub.api import CozifyHubAuthError, CozifyHubConnectionError

from .common import MockConfigEntry
from .conftest import EMAIL, HUB_ID, HUB_IP, HUB_VERSION, entry_data

DOMAIN = "cozify_hub"


async def _to_hub_ip(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": f" {EMAIL} "})
    assert result["step_id"] == "otp"
    assert result["description_placeholders"] == {"email": EMAIL}
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"otp": "123456"})


async def test_full_flow_creates_the_entry(hass, cloud, hub_api):
    result = await _to_hub_ip(hass)
    assert result["step_id"] == "hub_ip"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"hub_ip": HUB_IP})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Cozify HUB"
    assert result["result"].unique_id == HUB_ID
    assert result["data"] == entry_data(hub_version=HUB_VERSION)
    cloud["request_otp"].assert_awaited_once_with(EMAIL)


@pytest.mark.parametrize(("error", "expected"), [
    (CozifyHubAuthError("refused"), "invalid_email"),
    (CozifyHubConnectionError("down"), "cannot_connect"),
    (RuntimeError("boom"), "unknown"),
])
async def test_email_step_errors(hass, cloud, error, expected):
    cloud["request_otp"].side_effect = error
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"base": expected}


@pytest.mark.parametrize(("error", "expected"), [
    (CozifyHubAuthError("wrong code"), "invalid_auth"),
    (CozifyHubConnectionError("down"), "cannot_connect"),
])
async def test_code_step_errors(hass, cloud, error, expected):
    cloud["verify_otp"].side_effect = error
    result = await _to_hub_ip(hass)
    assert result["step_id"] == "otp" and result["errors"] == {"base": expected}


async def test_no_hubs_on_the_account(hass, cloud):
    cloud["get_hub_keys"].return_value = {}
    result = await _to_hub_ip(hass)
    assert result["errors"] == {"base": "no_hubs"}


async def test_hub_not_reachable_or_on_another_account(hass, cloud):
    result = await _to_hub_ip(hass)
    cloud["get_hub_info_local"].return_value = {"reachable": False, "online": False}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"hub_ip": HUB_IP})
    assert result["errors"] == {"base": "cannot_connect"}
    cloud["get_hub_info_local"].return_value = {"reachable": True, "hubId": "other-hub"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"hub_ip": HUB_IP})
    assert result["errors"] == {"base": "hub_not_on_account"}


async def test_same_hub_again_aborts_and_keeps_the_new_address(hass, cloud, hub_api):
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data(hub_host="192.0.2.1"))
    entry.add_to_hass(hass)
    result = await _to_hub_ip(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"hub_ip": HUB_IP})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data["hub_host"] == HUB_IP and entry.data["hub_version"] == HUB_VERSION


async def test_reauth_replaces_the_keys(hass, cloud, hub_api):
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID,
                            data=entry_data(cloud_token="old", hub_token="old"))
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"otp": "123456"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reauth_successful"
    assert entry.data["hub_token"] == "hub-key" and entry.data["cloud_token"] == "cloud-token"
    assert entry.data["hub_version"] == HUB_VERSION  # read from the hub when the reauth started
    # the reauth reloaded the entry: unload it, so its coordinator leaves no timer behind
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_reauth_with_an_account_without_the_hub(hass, cloud):
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    entry.add_to_hass(hass)
    cloud["get_hub_keys"].return_value = {"other-hub": "key"}
    cloud["get_all_hub_keys"].return_value = {"other-hub": "key"}
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"otp": "123456"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "hub_not_on_account"


async def test_unexpected_error_signing_in(hass, cloud):
    cloud["verify_otp"].side_effect = RuntimeError("boom")
    result = await _to_hub_ip(hass)
    assert result["step_id"] == "otp" and result["errors"] == {"base": "unknown"}


async def test_reauth_form_keeps_the_stored_address_and_shows_errors(hass, cloud):
    entry = MockConfigEntry(domain=DOMAIN, version=2, unique_id=HUB_ID, data=entry_data())
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["data_schema"]({}) == {"email": EMAIL}  # the stored address is the default
    cloud["request_otp"].side_effect = CozifyHubConnectionError("down")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    assert result["step_id"] == "reauth_confirm" and result["errors"] == {"base": "cannot_connect"}
    cloud["request_otp"].side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    assert result["step_id"] == "otp"
    cloud["verify_otp"].side_effect = CozifyHubAuthError("wrong code")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"otp": "000000"})
    assert result["step_id"] == "otp" and result["errors"] == {"base": "invalid_auth"}
    assert entry.data["hub_token"] == "hub-key"  # nothing changed by a failed attempt


async def test_hub_that_answers_without_an_id(hass, cloud):
    result = await _to_hub_ip(hass)
    cloud["get_hub_info_local"].return_value = {"reachable": True, "online": False}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"hub_ip": f" {HUB_IP} "})
    assert result["errors"] == {"base": "cannot_connect"}
    cloud["get_hub_info_local"].assert_awaited_with(HUB_IP)  # the address is trimmed


async def test_hub_listed_only_by_the_older_cloud(hass, aioclient_mock, hub_api):
    """At the HTTP level: the account signs in on cloudapi.cozify.io, whose key list lacks the hub; the hub runs
    1.14.12.20, so its key is on api.cozify.fi, and the entry is made with that key."""
    new, old = "https://cloudapi.cozify.io/ui/0.2", "https://api.cozify.fi/ui/0.2"
    aioclient_mock.post(f"{new}/user/requestlogin", text="")
    aioclient_mock.post(f"{new}/user/emaillogin", text="cloud-token")
    aioclient_mock.get(f"{new}/user/hubkeys", json={"other-hub": "other-key"})
    aioclient_mock.get(f"{old}/user/hubkeys", json={HUB_ID: "hub-key"})
    aioclient_mock.get(f"http://{HUB_IP}:8893/hub", json={"hubId": HUB_ID, "name": "Cozify HUB",
                                                          "version": HUB_VERSION})
    result = await _to_hub_ip(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"hub_ip": HUB_IP})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == entry_data(hub_version=HUB_VERSION)
