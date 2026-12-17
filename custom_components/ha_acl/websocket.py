"""Admin-only websocket commands used by the HA-ACL page."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from .const import DOMAIN
from .manager import AclManager


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands (once per Home Assistant run)."""
    websocket_api.async_register_command(hass, ws_get)
    websocket_api.async_register_command(hass, ws_set)
    websocket_api.async_register_command(hass, ws_save_group)
    websocket_api.async_register_command(hass, ws_delete_group)


def _manager(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> AclManager | None:
    manager: AclManager | None = hass.data.get(DOMAIN)
    if manager is None:
        connection.send_error(msg["id"], "not_loaded", "HA-ACL isn't loaded")
    return manager


async def _users(hass: HomeAssistant) -> list[Any]:
    users = await hass.auth.async_get_users()
    return sorted(
        (u for u in users if not u.system_generated and u.is_active),
        key=lambda u: (u.name or "").lower(),
    )


async def _snapshot(hass: HomeAssistant, manager: AclManager) -> dict[str, Any]:
    acl = manager.acl
    items = sorted(manager.items().values(), key=lambda i: str(i["title"]).lower())
    keys = [i["key"] for i in items]
    users = []
    for user in await _users(hass):
        entry: dict[str, Any] = {
            "id": user.id,
            "name": user.name or "(no name)",
            "is_admin": user.is_admin,
            "groups": acl.groups_of(user.id),
        }
        if not user.is_admin:
            # What their groups (or the Default) give, and their own exceptions.
            overrides = acl.users.get(user.id, {})
            entry["inherited"] = {k: acl.inherited_value(user.id, k) for k in keys}
            entry["overrides"] = {k: v for k, v in overrides.items() if k in keys}
        users.append(entry)
    groups = [
        {
            "id": gid,
            "name": group["name"],
            "members": list(group["members"]),
            "effective": {k: acl.group_value(gid, k) for k in keys},
            "own": {k: v for k, v in group["items"].items() if k in keys},
        }
        for gid, group in sorted(acl.groups.items(), key=lambda kv: kv[1]["name"].lower())
    ]
    return {
        "items": items,
        "users": users,
        "groups": groups,
        "default": {k: acl.default_value(k) for k in keys},
        "enforced": manager.enforced(),
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/get"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
    """Return everything the page shows."""
    if (manager := _manager(hass, connection, msg)) is None:
        return
    connection.send_result(msg["id"], await _snapshot(hass, manager))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set",
        vol.Required("scope"): vol.In(["default", "group", "user"]),
        vol.Optional("target_id"): str,
        vol.Required("item"): str,
        vol.Required("allowed"): vol.Any(bool, None),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
    """Turn one item on or off for the Default, a group or a user."""
    if (manager := _manager(hass, connection, msg)) is None:
        return
    acl = manager.acl
    scope, item, allowed = msg["scope"], msg["item"], msg["allowed"]
    target = msg.get("target_id")
    if scope == "default":
        if allowed is None:
            connection.send_error(msg["id"], "invalid", "The Default needs on or off")
            return
        acl.set_default(item, allowed)
    elif scope == "group":
        if target not in acl.groups:
            connection.send_error(msg["id"], "not_found", "No such group")
            return
        acl.set_group_item(target, item, allowed)
    else:
        if not target or await hass.auth.async_get_user(target) is None:
            connection.send_error(msg["id"], "not_found", "No such user")
            return
        acl.set_user_item(target, item, allowed)
    manager.changed()
    connection.send_result(msg["id"], await _snapshot(hass, manager))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/save_group",
        vol.Optional("group_id"): str,
        vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=60)),
        vol.Required("members"): [str],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_group(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
    """Create a group, or rename it / change who's in it."""
    if (manager := _manager(hass, connection, msg)) is None:
        return
    group_id = msg.get("group_id")
    if group_id is not None and group_id not in manager.acl.groups:
        connection.send_error(msg["id"], "not_found", "No such group")
        return
    valid = {u.id for u in await _users(hass)}
    members = [m for m in msg["members"] if m in valid]
    group_id = manager.acl.save_group(group_id, msg["name"], members)
    manager.changed()
    snapshot = await _snapshot(hass, manager)
    snapshot["group_id"] = group_id
    connection.send_result(msg["id"], snapshot)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/delete_group", vol.Required("group_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_delete_group(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
    """Delete a group."""
    if (manager := _manager(hass, connection, msg)) is None:
        return
    manager.acl.delete_group(msg["group_id"])
    manager.changed()
    connection.send_result(msg["id"], await _snapshot(hass, manager))
