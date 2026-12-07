"""The API client against the hub and the Cozify cloud at the HTTP level: URLs, headers, bodies, and how
each failure is reported (a refused key is an authentication error, everything else a connection error)."""
import aiohttp
import pytest

from custom_components.cozify_hub.api import (
    CozifyHubApi,
    CozifyHubAuth,
    CozifyHubAuthError,
    CozifyHubConnectionError,
)

from .conftest import HUB_IP, HUB_URL

CLOUD = "https://cloudapi.cozify.io/ui/0.2"
CLOUD_FALLBACK = "https://cloud2.cozify.fi/ui/0.2"
TEST_CLOUD = "https://testapi.cozify.fi/ui/0.2"


@pytest.fixture
async def session(hass, aioclient_mock):
    session = aioclient_mock.create_session(hass.loop)
    yield session
    await session.close()


def local(session):
    return CozifyHubApi(session, hub_token="hub-key", hub_host=HUB_IP)


# ── hub: reads ──

async def test_local_read(session, aioclient_mock):
    aioclient_mock.get(f"{HUB_URL}/devices", json={"dev-1": {"name": "One"}})
    assert await local(session).get_devices() == {"dev-1": {"name": "One"}}
    _, url, body, headers = aioclient_mock.mock_calls[0]
    assert str(url) == f"{HUB_URL}/devices" and body is None
    assert headers["Authorization"] == "hub-key"


async def test_cloud_read_goes_through_the_remote_path_with_both_keys(session, aioclient_mock):
    aioclient_mock.get(f"{CLOUD}/hub/remote/cc/1.14/rooms", json={})
    api = CozifyHubApi(session, hub_token="hub-key", connection_mode="cloud", cloud_token="cloud-token")
    assert await api.get_rooms() == {}
    headers = aioclient_mock.mock_calls[0][3]
    assert (headers["Authorization"], headers["X-Hub-Key"]) == ("cloud-token", "hub-key")


async def test_cloud_environment_and_unknown_environment(session, aioclient_mock):
    aioclient_mock.get(f"{TEST_CLOUD}/hub/remote/cc/1.14/scenes", json={"s": {}})
    aioclient_mock.get(f"{CLOUD}/hub/remote/cc/1.14/scenes", json={})
    dev = CozifyHubApi(session, hub_token="k", connection_mode="cloud", cloud_token="t", api_environment="development")
    assert await dev.get_scenes() == {"s": {}}
    other = CozifyHubApi(session, hub_token="k", connection_mode="cloud", cloud_token="t", api_environment="nope")
    assert await other.get_scenes() == {}  # unknown environment falls back to production


@pytest.mark.parametrize(("answer", "expected"), [
    ({"text": ""}, {}),
    ({"text": "not json"}, "not json"),
    ({"json": [1, 2]}, [1, 2]),
])
async def test_answer_bodies(session, aioclient_mock, answer, expected):
    aioclient_mock.get(f"{HUB_URL}/groups", **answer)
    assert await local(session).get_groups() == expected


@pytest.mark.parametrize(("answer", "error"), [
    ({"status": 401}, CozifyHubAuthError),
    ({"status": 403}, CozifyHubAuthError),
    ({"status": 408}, CozifyHubConnectionError),  # cloud: the hub is not connected
    ({"status": 500}, CozifyHubConnectionError),
    ({"status": 404}, CozifyHubConnectionError),
    ({"exc": TimeoutError()}, CozifyHubConnectionError),
    ({"exc": aiohttp.ClientConnectionError()}, CozifyHubConnectionError),
])
async def test_hub_failures(session, aioclient_mock, answer, error):
    aioclient_mock.get(f"{HUB_URL}/alarms", **answer)
    with pytest.raises(error):
        await local(session).get_alarms()


# ── hub: commands, in the firmware's terms ──

def _cmd(device_id, **state):
    return [{"id": device_id, "type": "CMD_DEVICE", "state": state}]


@pytest.mark.parametrize(("method", "args", "kwargs", "body"), [
    ("turn_on", ("d",), {}, [{"id": "d", "type": "CMD_DEVICE_ON"}]),
    ("turn_off", ("d",), {}, [{"id": "d", "type": "CMD_DEVICE_OFF"}]),
    ("set_brightness", ("d", 0.5), {}, _cmd("d", type="STATE_LIGHT", brightness=0.5)),
    ("set_color_hs", ("d", 1.0, 0.25), {}, _cmd("d", type="STATE_LIGHT", colorMode="hs", hue=1.0, saturation=0.25)),
    ("set_color_hs", ("d", 1.0, 0.25, 0.75), {},
     _cmd("d", type="STATE_LIGHT", colorMode="hs", hue=1.0, saturation=0.25, brightness=0.75)),
    ("set_color_temperature", ("d", 2700), {}, _cmd("d", type="STATE_LIGHT", colorMode="ct", temperature=2700)),
    ("set_color_temperature", ("d", 2700, 0.1), {},
     _cmd("d", type="STATE_LIGHT", colorMode="ct", temperature=2700, brightness=0.1)),
    ("set_target_temperature", ("d", 21.5), {}, _cmd("d", type="STATE_THERMOSTAT", targetTemp=21.5)),
    ("set_shutter_lift", ("d", 100), {}, _cmd("d", type="STATE_SHUTTER", liftPct=100)),
    ("set_shutter_tilt", ("d", 45), {}, _cmd("d", type="STATE_SHUTTER", tiltPct=45)),
    ("set_shutter_open", ("d", True), {}, _cmd("d", type="STATE_SHUTTER", isOn=True)),
    ("set_ventilation", ("d",), {"mode": 2}, _cmd("d", type="STATE_VENTILATION", mode=2)),
    ("set_ventilation", ("d",), {"mode": 4, "fan_mode": 5, "fireplace": False},
     _cmd("d", type="STATE_VENTILATION", mode=4, fanMode=5, fn_fireplace=False)),
    ("set_valve_position", ("d", 0.25), {}, _cmd("d", type="STATE_VALVE", openPct=0.25)),
])
async def test_device_commands(session, aioclient_mock, method, args, kwargs, body):
    aioclient_mock.put(f"{HUB_URL}/devices/command")
    await getattr(local(session), method)(*args, **kwargs)
    assert aioclient_mock.mock_calls[0][2] == body


async def test_scene_command(session, aioclient_mock):
    aioclient_mock.put(f"{HUB_URL}/scenes/command")
    await local(session).activate_scene("s")
    assert aioclient_mock.mock_calls[0][2] == [{"id": "s", "type": "CMD_SCENE_ON"}]


# ── cloud sign-in ──

async def test_sign_in(session, aioclient_mock):
    aioclient_mock.post(f"{CLOUD}/user/requestlogin", text="")
    aioclient_mock.post(f"{CLOUD}/user/emaillogin", text='"cloud-token"\n')
    aioclient_mock.get(f"{CLOUD}/user/hubkeys", json={"hub-1": "key-1"})
    auth = CozifyHubAuth(session)
    await auth.request_otp("user+tag@example.com")
    assert await auth.verify_otp("user@example.com", "123456") == "cloud-token"
    assert await auth.get_hub_keys("cloud-token") == {"hub-1": "key-1"}
    (_, otp_url, _, _), (_, _, login_body, login_headers), (_, _, _, keys_headers) = aioclient_mock.mock_calls
    assert otp_url.query["email"] == "user+tag@example.com"  # encoded, not pasted into the URL
    assert login_body == "email=user%40example.com&password=123456"
    assert login_headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert keys_headers["Authorization"] == "cloud-token"


@pytest.mark.parametrize("status", [401, 403, 404])
async def test_the_fallback_address_is_tried_when_the_main_one_refuses(session, aioclient_mock, status):
    aioclient_mock.get(f"{CLOUD}/user/hubkeys", status=status)
    aioclient_mock.get(f"{CLOUD_FALLBACK}/user/hubkeys", json={"hub-1": "key-1"})
    assert await CozifyHubAuth(session).get_hub_keys("t") == {"hub-1": "key-1"}


@pytest.mark.parametrize(("answer", "error"), [
    ({"status": 400}, CozifyHubAuthError),
    ({"status": 401}, CozifyHubAuthError),
    ({"status": 403}, CozifyHubAuthError),
    ({"status": 404}, CozifyHubConnectionError),
    ({"status": 500}, CozifyHubConnectionError),
    ({"exc": TimeoutError()}, CozifyHubConnectionError),
    ({"exc": aiohttp.ClientConnectionError()}, CozifyHubConnectionError),
])
async def test_cloud_failures(session, aioclient_mock, answer, error):
    aioclient_mock.post(f"{TEST_CLOUD}/user/emaillogin", **answer)  # the test cloud has no fallback
    with pytest.raises(error):
        await CozifyHubAuth(session, "development").verify_otp("user@example.com", "000000")


async def test_cloud_main_address_refuses_and_fallback_fails(session, aioclient_mock):
    aioclient_mock.post(f"{CLOUD}/user/requestlogin", status=404)
    aioclient_mock.post(f"{CLOUD_FALLBACK}/user/requestlogin", status=401)
    with pytest.raises(CozifyHubAuthError):
        await CozifyHubAuth(session).request_otp("user@example.com")


# ── the hub's own description ──

async def test_local_hub_info(session, aioclient_mock):
    aioclient_mock.get(f"http://{HUB_IP}:8893/hub", json={"hubId": "hub-1", "name": "Cozify HUB"})
    info = await CozifyHubAuth(session).get_hub_info_local(HUB_IP)
    assert info == {"online": True, "reachable": True, "hubId": "hub-1", "name": "Cozify HUB"}
    assert "Authorization" not in (aioclient_mock.mock_calls[0][3] or {})  # no key needed


@pytest.mark.parametrize(("answer", "expected"), [
    ({"status": 503}, {"online": False, "reachable": True}),
    ({"exc": TimeoutError()}, {"online": False, "reachable": False}),
    ({"exc": aiohttp.ClientConnectionError()}, {"online": False, "reachable": False}),
])
async def test_local_hub_info_failures(session, aioclient_mock, answer, expected):
    aioclient_mock.get(f"http://{HUB_IP}:8893/hub", **answer)
    assert await CozifyHubAuth(session).get_hub_info_local(HUB_IP) == expected
