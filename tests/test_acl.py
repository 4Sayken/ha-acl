"""Tests for the access rules on their own."""

from custom_components.ha_acl.acl import Acl


def _acl() -> Acl:
    acl = Acl()
    acl.sync_items({"kids", "map", "energy"})
    return acl


def test_first_sync_allows_existing_items() -> None:
    acl = _acl()
    assert acl.is_allowed("u1", False, "kids")
    assert acl.is_allowed("u1", False, "map")


def test_items_added_later_start_blocked() -> None:
    acl = _acl()
    assert acl.sync_items({"kids", "map", "energy", "new"})
    assert not acl.is_allowed("u1", False, "new")
    assert not acl.sync_items({"kids", "new"})


def test_unknown_item_blocked_after_first_sync() -> None:
    acl = _acl()
    assert not acl.is_allowed("u1", False, "never_seen")
    assert Acl().is_allowed("u1", False, "never_seen")


def test_admins_and_system_pages_always_allowed() -> None:
    acl = _acl()
    acl.set_default("kids", False)
    assert acl.is_allowed("admin", True, "kids")
    assert acl.is_allowed("u1", False, "profile")


def test_default_applies_to_users_without_groups() -> None:
    acl = _acl()
    acl.set_default("energy", False)
    assert not acl.is_allowed("u1", False, "energy")


def test_any_group_allowing_wins() -> None:
    acl = _acl()
    kids = acl.save_group(None, "Kids", ["u1"])
    tablets = acl.save_group(None, "Tablets", ["u1"])
    acl.set_group_item(kids, "map", False)
    acl.set_group_item(tablets, "map", True)
    assert acl.is_allowed("u1", False, "map")
    acl.set_group_item(tablets, "map", False)
    assert not acl.is_allowed("u1", False, "map")


def test_group_follows_default_until_changed() -> None:
    acl = _acl()
    kids = acl.save_group(None, "Kids", ["u1"])
    acl.set_default("energy", False)
    assert not acl.group_value(kids, "energy")
    acl.set_group_item(kids, "energy", True)
    assert acl.is_allowed("u1", False, "energy")
    # Setting it back to match the Default stops overriding it.
    acl.set_group_item(kids, "energy", False)
    assert "energy" not in acl.groups[kids]["items"]


def test_user_override_beats_groups() -> None:
    acl = _acl()
    kids = acl.save_group(None, "Kids", ["u1"])
    acl.set_group_item(kids, "kids", True)
    acl.set_user_item("u1", "kids", False)
    assert not acl.is_allowed("u1", False, "kids")
    acl.set_group_item(kids, "map", False)
    acl.set_user_item("u1", "map", True)
    assert acl.is_allowed("u1", False, "map")
    # Clearing the override goes back to the groups.
    acl.set_user_item("u1", "kids", None)
    assert acl.is_allowed("u1", False, "kids")
    assert acl.users["u1"] == {"map": True}


def test_override_matching_groups_is_dropped() -> None:
    acl = _acl()
    acl.set_user_item("u1", "kids", True)
    assert "u1" not in acl.users


def test_round_trip() -> None:
    acl = _acl()
    gid = acl.save_group(None, "Kids", ["u1", "u1", "u2"])
    acl.set_group_item(gid, "map", False)
    acl.set_user_item("u2", "map", True)
    again = Acl(acl.as_dict())
    assert again.as_dict() == acl.as_dict()
    assert again.groups[gid]["members"] == ["u1", "u2"]
    assert again.is_allowed("u2", False, "map")
    assert not again.is_allowed("u1", False, "map")


def test_delete_group() -> None:
    acl = _acl()
    gid = acl.save_group(None, "Kids", ["u1"])
    acl.set_group_item(gid, "kids", False)
    assert not acl.is_allowed("u1", False, "kids")
    acl.delete_group(gid)
    assert acl.is_allowed("u1", False, "kids")
