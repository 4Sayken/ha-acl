"""Keeps the access rules, saves them, and lists the sidebar items."""

from __future__ import annotations

from typing import Any

from homeassistant.components import frontend
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .acl import Acl
from .const import ALWAYS_ALLOWED, PANEL_URL_PATH, STORAGE_KEY, STORAGE_VERSION

SAVE_DELAY = 2


class AclManager:
    """Access rules for one Home Assistant."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.acl = Acl()
        self._unsub: list[Any] = []
        self.enforcer: Any = None

    async def async_load(self) -> None:
        """Load the saved rules and start watching the sidebar."""
        self.acl = Acl(await self._store.async_load())
        self._unsub.append(self.hass.bus.async_listen(EVENT_PANELS_UPDATED, self._panels_updated))
        if self.hass.is_running:
            self.sync()

    @callback
    def async_unload(self) -> None:
        """Stop watching the sidebar."""
        for unsub in self._unsub:
            unsub()
        self._unsub.clear()

    async def async_flush(self) -> None:
        """Save any pending changes now."""
        await self._store.async_save(self.acl.as_dict())

    @callback
    def save(self) -> None:
        """Save the rules soon."""
        self._store.async_delay_save(self.acl.as_dict, SAVE_DELAY)

    @callback
    def _panels_updated(self, _event: Event | None = None) -> None:
        self.sync()

    @callback
    def sync(self) -> None:
        """Note any new sidebar items (they start blocked) and save."""
        if self.acl.sync_items(set(self.items())):
            self.save()

    @callback
    def changed(self) -> None:
        """Save, and tell open browsers to read their sidebar again."""
        self.save()
        self.hass.bus.async_fire(EVENT_PANELS_UPDATED)

    @callback
    def items(self) -> dict[str, dict[str, Any]]:
        """Return the items HA-ACL controls, by url path.

        These are all the pages a non-admin user could open: dashboards and
        integration pages, whether or not they're shown in the sidebar.
        Admin-only pages and the always-allowed system pages are left out.
        """
        panels = self.hass.data.get(frontend.DATA_PANELS, {})
        overrides = self.hass.data.get(getattr(frontend, "DATA_PANELS_CONFIG", ""), {}) or {}
        result: dict[str, dict[str, Any]] = {}
        for key, panel in panels.items():
            if key in ALWAYS_ALLOWED or key == PANEL_URL_PATH:
                continue
            override = overrides.get(key)
            try:
                info = panel.to_response(override) if override else panel.to_response()
            except TypeError:
                info = panel.to_response()
            if info.get("require_admin"):
                continue
            result[key] = {
                "key": key,
                "title": info.get("title") or self._dashboard_title(key) or key,
                "icon": info.get("icon"),
                "component": info.get("component_name"),
                "in_sidebar": bool(info.get("show_in_sidebar", True) and info.get("title")),
            }
        return result

    @callback
    def enforced(self) -> list[str]:
        """Return the Home Assistant commands HA-ACL is currently filtering."""
        return self.enforcer.installed if self.enforcer else []

    @callback
    def _dashboard_title(self, key: str) -> str | None:
        """Return a hidden dashboard's own title (hidden ones have no sidebar title)."""
        try:
            dashboard = self.hass.data["lovelace"].dashboards[key]
            return dashboard.config.get("title")
        except (KeyError, AttributeError, TypeError):
            return None

    @callback
    def is_allowed(self, user: Any, item: str) -> bool:
        """Return True if this Home Assistant user may open the item."""
        if user is None:
            return False
        return self.acl.is_allowed(user.id, user.is_admin, item)
