"""The access rules: who may open which sidebar item.

How a non-admin user's access to one item is decided:

1. The user's own setting for the item, if they have one (an override).
2. Otherwise, if the user is in any groups: allowed if any of them allows it.
3. Otherwise the Default setting for the item.

A group with no setting of its own for an item follows the Default.
The Default for items that existed when HA-ACL was first set up is "allowed";
items that appear later start "blocked".
"""

from __future__ import annotations

from typing import Any
import uuid

from .const import ALWAYS_ALLOWED


def empty_data() -> dict[str, Any]:
    """Return the stored data for a new install."""
    return {
        "initialised": False,
        "known": [],
        "default": {},
        "groups": {},
        "users": {},
    }


class Acl:
    """Access rules, held in memory and saved by the caller."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        base = empty_data()
        if data:
            base.update(data)
        self.initialised: bool = bool(base["initialised"])
        self.known: set[str] = set(base["known"])
        self.default: dict[str, bool] = dict(base["default"])
        self.groups: dict[str, dict[str, Any]] = {
            gid: {
                "name": str(g.get("name", "")),
                "members": list(g.get("members", [])),
                "items": dict(g.get("items", {})),
            }
            for gid, g in base["groups"].items()
        }
        self.users: dict[str, dict[str, bool]] = {
            uid: dict(items) for uid, items in base["users"].items()
        }

    def as_dict(self) -> dict[str, Any]:
        """Return the data to save."""
        return {
            "initialised": self.initialised,
            "known": sorted(self.known),
            "default": dict(self.default),
            "groups": {
                gid: {"name": g["name"], "members": list(g["members"]), "items": dict(g["items"])}
                for gid, g in self.groups.items()
            },
            "users": {uid: dict(items) for uid, items in self.users.items() if items},
        }

    # -- learning about sidebar items ------------------------------------

    def sync_items(self, items: set[str]) -> bool:
        """Record sidebar items. Return True if anything changed.

        On the first sync every existing item starts allowed. Items seen for
        the first time after that start blocked.
        """
        new = items - self.known
        if not new and self.initialised:
            return False
        for key in new:
            self.default.setdefault(key, not self.initialised)
        self.known |= new
        self.initialised = True
        return True

    # -- reading ---------------------------------------------------------

    def default_value(self, item: str) -> bool:
        """Return the Default setting for an item."""
        if item in self.default:
            return self.default[item]
        # An item never seen yet: allowed until HA-ACL has looked at the
        # sidebar for the first time, blocked after that.
        return not self.initialised

    def group_value(self, group_id: str, item: str) -> bool:
        """Return a group's setting for an item (falling back to the Default)."""
        items = self.groups[group_id]["items"]
        if item in items:
            return items[item]
        return self.default_value(item)

    def groups_of(self, user_id: str) -> list[str]:
        """Return the ids of the groups a user is in."""
        return [gid for gid, g in self.groups.items() if user_id in g["members"]]

    def inherited_value(self, user_id: str, item: str) -> bool:
        """Return what a user gets for an item from their groups (or the Default)."""
        groups = self.groups_of(user_id)
        if groups:
            return any(self.group_value(gid, item) for gid in groups)
        return self.default_value(item)

    def is_allowed(self, user_id: str, is_admin: bool, item: str) -> bool:
        """Return True if the user may see and open the item."""
        if is_admin or item in ALWAYS_ALLOWED:
            return True
        override = self.users.get(user_id, {})
        if item in override:
            return override[item]
        return self.inherited_value(user_id, item)

    # -- changing --------------------------------------------------------

    def set_default(self, item: str, allowed: bool) -> None:
        """Set the Default for an item."""
        self.default[item] = allowed
        self.known.add(item)

    def set_group_item(self, group_id: str, item: str, allowed: bool | None) -> None:
        """Set (or with None, clear) a group's setting for an item.

        A setting that matches the Default is cleared, so the group keeps
        following the Default for that item.
        """
        items = self.groups[group_id]["items"]
        if allowed is None or allowed == self.default_value(item):
            items.pop(item, None)
        else:
            items[item] = allowed

    def set_user_item(self, user_id: str, item: str, allowed: bool | None) -> None:
        """Set (or with None, clear) a user's own override for an item.

        An override that matches what the user's groups give is cleared, so
        the user keeps following their groups for that item.
        """
        items = self.users.setdefault(user_id, {})
        if allowed is None or allowed == self.inherited_value(user_id, item):
            items.pop(item, None)
        else:
            items[item] = allowed
        if not items:
            self.users.pop(user_id, None)

    def save_group(self, group_id: str | None, name: str, members: list[str]) -> str:
        """Create or update a group and return its id."""
        if group_id is None:
            group_id = uuid.uuid4().hex
            self.groups[group_id] = {"name": name, "members": [], "items": {}}
        group = self.groups[group_id]
        group["name"] = name
        group["members"] = list(dict.fromkeys(members))
        return group_id

    def delete_group(self, group_id: str) -> None:
        """Delete a group."""
        self.groups.pop(group_id, None)
