"""Constants for HA-ACL."""

from __future__ import annotations

DOMAIN = "ha_acl"
NAME = "HA-ACL"

STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1

PANEL_URL_PATH = "ha-acl"
PANEL_COMPONENT = "ha-acl-panel"
PANEL_TITLE = "HA-ACL"
PANEL_ICON = "mdi:shield-account"
STATIC_URL = "/ha_acl_static"

# Pages every user always keeps: their own profile and the pages the frontend
# needs to work (the "not found" page, my.home-assistant.io links, app pages).
ALWAYS_ALLOWED = frozenset({"profile", "notfound", "_my_redirect", "app"})

# The websocket command the frontend uses to read the sidebar, and the one a
# dashboard uses to load its cards.
WS_GET_PANELS = "get_panels"
WS_LOVELACE_CONFIG = "lovelace/config"
DEFAULT_DASHBOARD = "lovelace"
