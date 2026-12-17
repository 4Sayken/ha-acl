"""End-to-end tests: what a non-admin user's browser gets from Home Assistant."""

from typing import Any

from homeassistant.components import frontend, websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import voluptuous as vol

from custom_components.ha_acl.const import DOMAIN, PANEL_URL_PATH


@websocket_api.websocket_command(
    {
        vol.Required("type"): "lovelace/config",
        vol.Optional("url_path"): vol.Any(str, None),
        vol.Optional("force", default=False): bool,
    }
)
@callback
def _fake_lovelace_config(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
    connection.send_result(msg["id"], {"views": [{"title": msg.get("url_path") or "lovelace"}]})


def _add_panel(hass: HomeAssistant, url_path: str, **kwargs: Any) -> None:
    frontend.async_register_built_in_panel(
        hass,
        "lovelace",
        url_path.title(),
        "mdi:view-dashboard",
        frontend_url_path=url_path,
        update=True,
        **kwargs,
    )


@pytest.fixture
async def setup(hass: HomeAssistant) -> MockConfigEntry:
    """Set up the pieces of the frontend HA-ACL hooks into, then HA-ACL."""
    assert await async_setup_component(hass, "websocket_api", {})
    if hasattr(frontend, "DATA_PANELS_CONFIG"):
        hass.data[frontend.DATA_PANELS_CONFIG] = {}
    websocket_api.async_register_command(hass, frontend.websocket_get_panels)
    websocket_api.async_register_command(hass, _fake_lovelace_config)
    _add_panel(hass, "kids")
    _add_panel(hass, "lovelace")
    frontend.async_register_built_in_panel(hass, "map", "Map", "mdi:map", update=True)
    frontend.async_register_built_in_panel(
        hass, "config", "Settings", "mdi:cog", require_admin=True
    )
    frontend.async_register_built_in_panel(hass, "profile", update=True)

    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _panels(client: Any) -> set[str]:
    await client.send_json_auto_id({"type": "get_panels"})
    msg = await client.receive_json()
    assert msg["success"], msg
    return set(msg["result"])


async def _dashboard(client: Any, url_path: str | None) -> dict[str, Any]:
    payload: dict[str, Any] = {"type": "lovelace/config"}
    if url_path is not None:
        payload["url_path"] = url_path
    await client.send_json_auto_id(payload)
    return await client.receive_json()


async def _admin(client: Any, **payload: Any) -> dict[str, Any]:
    await client.send_json_auto_id(payload)
    msg = await client.receive_json()
    assert msg["success"], msg
    return msg["result"]


async def test_setup_and_unload(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    assert setup.state is ConfigEntryState.LOADED
    panel = hass.data[frontend.DATA_PANELS][PANEL_URL_PATH]
    assert panel.require_admin
    assert panel.sidebar_title == "HA-ACL"
    handler = hass.data["websocket_api"]["get_panels"][0]
    assert handler is not frontend.websocket_get_panels

    assert await hass.config_entries.async_unload(setup.entry_id)
    await hass.async_block_till_done()
    assert PANEL_URL_PATH not in hass.data[frontend.DATA_PANELS]
    assert hass.data["websocket_api"]["get_panels"][0] is frontend.websocket_get_panels
    assert hass.data["websocket_api"]["lovelace/config"][0] is _fake_lovelace_config

    # Setting up again works (panel and commands registered a second time).
    assert await hass.config_entries.async_setup(setup.entry_id)
    await hass.async_block_till_done()
    assert setup.state is ConfigEntryState.LOADED


async def test_existing_items_stay_allowed(
    hass: HomeAssistant,
    setup: MockConfigEntry,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    user = await hass_ws_client(hass, hass_read_only_access_token)
    panels = await _panels(user)
    assert {"kids", "lovelace", "map", "profile"} <= panels
    assert "config" not in panels
    assert PANEL_URL_PATH not in panels


async def test_blocking_and_groups(
    hass: HomeAssistant,
    setup: MockConfigEntry,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    hass_read_only_user: Any,
) -> None:
    admin = await hass_ws_client(hass)
    user = await hass_ws_client(hass, hass_read_only_access_token)
    uid = hass_read_only_user.id

    data = await _admin(admin, type="ha_acl/get")
    keys = {i["key"] for i in data["items"]}
    assert keys == {"kids", "lovelace", "map"}
    assert all(data["default"].values())

    # Default off: blocked for a user with no groups.
    await _admin(admin, type="ha_acl/set", scope="default", item="kids", allowed=False)
    await _admin(admin, type="ha_acl/set", scope="default", item="lovelace", allowed=False)
    panels = await _panels(user)
    assert "kids" not in panels
    assert "lovelace" not in panels
    msg = await _dashboard(user, "kids")
    assert not msg["success"]
    assert msg["error"]["code"] == "unauthorized"
    msg = await _dashboard(user, None)  # the default Overview dashboard
    assert not msg["success"]
    assert (await _dashboard(user, "map"))["success"]

    # Admins are never limited.
    assert "kids" in await _panels(admin)
    assert (await _dashboard(admin, "kids"))["success"]

    # A group that allows it gives it back.
    result = await _admin(admin, type="ha_acl/save_group", name="Kids", members=[uid])
    gid = result["group_id"]
    await _admin(admin, type="ha_acl/set", scope="group", target_id=gid, item="kids", allowed=True)
    assert "kids" in await _panels(user)
    assert (await _dashboard(user, "kids"))["success"]

    # The user's own setting overrides the group.
    data = await _admin(
        admin, type="ha_acl/set", scope="user", target_id=uid, item="kids", allowed=False
    )
    me = next(u for u in data["users"] if u["id"] == uid)
    assert me["overrides"] == {"kids": False}
    assert me["inherited"]["kids"] is True
    assert "inherited" not in next(u for u in data["users"] if u["is_admin"])
    assert "kids" not in await _panels(user)

    # Back to the group setting.
    await _admin(admin, type="ha_acl/set", scope="user", target_id=uid, item="kids", allowed=None)
    assert "kids" in await _panels(user)

    # Deleting the group falls back to the Default.
    await _admin(admin, type="ha_acl/delete_group", group_id=gid)
    assert "kids" not in await _panels(user)


async def test_new_items_start_blocked(
    hass: HomeAssistant,
    setup: MockConfigEntry,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    _add_panel(hass, "newdash")
    await hass.async_block_till_done()
    user = await hass_ws_client(hass, hass_read_only_access_token)
    assert "newdash" not in await _panels(user)
    admin = await hass_ws_client(hass)
    data = await _admin(admin, type="ha_acl/get")
    assert data["default"]["newdash"] is False
    assert "newdash" in await _panels(admin)


async def test_rules_are_saved(
    hass: HomeAssistant, setup: MockConfigEntry, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    admin = await hass_ws_client(hass)
    await _admin(admin, type="ha_acl/set", scope="default", item="map", allowed=False)
    assert await hass.config_entries.async_unload(setup.entry_id)
    assert hass_storage[DOMAIN]["data"]["default"]["map"] is False


async def test_admin_commands_need_admin(
    hass: HomeAssistant,
    setup: MockConfigEntry,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    user = await hass_ws_client(hass, hass_read_only_access_token)
    await user.send_json_auto_id({"type": "ha_acl/get"})
    msg = await user.receive_json()
    assert not msg["success"]
    assert msg["error"]["code"] == "unauthorized"
