"""HA-ACL: choose which dashboards and sidebar pages each user can open."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.loader import async_get_integration

from . import websocket
from .const import DOMAIN, PANEL_COMPONENT, PANEL_ICON, PANEL_TITLE, PANEL_URL_PATH, STATIC_URL
from .enforce import Enforcer
from .manager import AclManager

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

FRONTEND_DIR = Path(__file__).parent / "frontend"
_REGISTERED = f"{DOMAIN}_registered"


async def _async_register_once(hass: HomeAssistant) -> None:
    """Register the page's files and the admin commands (can't be undone, so once)."""
    if hass.data.get(_REGISTERED):
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=False)]
    )
    websocket.async_register(hass)
    hass.data[_REGISTERED] = True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up HA-ACL."""
    await _async_register_once(hass)

    manager = AclManager(hass)
    await manager.async_load()
    enforcer = Enforcer(hass, manager)
    manager.enforcer = enforcer
    enforcer.install()
    hass.data[DOMAIN] = manager

    @callback
    def _started(_hass: HomeAssistant) -> None:
        # Some commands (dashboards) may only appear once Home Assistant has started.
        if hass.data.get(DOMAIN) is manager:
            enforcer.install()
            manager.sync()

    entry.async_on_unload(async_at_started(hass, _started))

    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        module_url=f"{STATIC_URL}/ha-acl-panel.js?v={version}",
        require_admin=True,
        config={},
    )

    # Browsers that are already open read their sidebar again.
    hass.bus.async_fire(EVENT_PANELS_UPDATED)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload HA-ACL and give everyone their full sidebar back."""
    manager: AclManager | None = hass.data.pop(DOMAIN, None)
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    if manager is not None:
        if manager.enforcer is not None:
            manager.enforcer.uninstall()
        manager.async_unload()
        await manager.async_flush()
    hass.bus.async_fire(EVENT_PANELS_UPDATED)
    return True
