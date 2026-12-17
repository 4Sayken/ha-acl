"""Make Home Assistant respect the access rules.

Home Assistant has no supported way to hide a page from one user, so HA-ACL
wraps two of its websocket commands:

* ``get_panels``: the list of pages a browser builds its sidebar and its
  routes from. Blocked pages are taken out, so they don't show in the sidebar
  and typing their address goes to the user's default page instead.
* ``lovelace/config``: what a dashboard loads its cards from. A blocked
  dashboard's cards are refused.

Admins are never filtered. If Home Assistant changes these commands in a
future version, HA-ACL logs a warning and leaves them alone rather than
breaking the frontend.
"""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DEFAULT_DASHBOARD, WS_GET_PANELS, WS_LOVELACE_CONFIG
from .manager import AclManager

_LOGGER = logging.getLogger(__name__)

HANDLERS_KEY = "websocket_api"

Handler = Callable[[HomeAssistant, Any, dict[str, Any]], Any]


class _FilteredConnection:
    """Passes everything through to the real connection, but filters the panel list."""

    def __init__(self, connection: Any, keep: Callable[[str], bool]) -> None:
        self._connection = connection
        self._keep = keep

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)

    def _filter(self, result: Any) -> Any:
        if isinstance(result, dict):
            return {key: value for key, value in result.items() if self._keep(key)}
        return result

    def send_message(self, message: Any) -> None:
        if isinstance(message, dict) and "result" in message:
            message = {**message, "result": self._filter(message["result"])}
        self._connection.send_message(message)

    def send_result(self, msg_id: int, result: Any = None) -> None:
        self._connection.send_result(msg_id, self._filter(result))


class Enforcer:
    """Installs and removes the wrapped websocket commands."""

    def __init__(self, hass: HomeAssistant, manager: AclManager) -> None:
        self.hass = hass
        self.manager = manager
        self._originals: dict[str, tuple[Handler, Any]] = {}
        self._wrappers: dict[str, Handler] = {}

    @callback
    def install(self) -> None:
        """Wrap the commands that exist now."""
        handlers = self.hass.data.get(HANDLERS_KEY)
        if not isinstance(handlers, dict):
            _LOGGER.warning("Home Assistant's websocket API isn't loaded; HA-ACL can't block pages")
            return
        self._wrap(handlers, WS_GET_PANELS, self._make_get_panels)
        self._wrap(handlers, WS_LOVELACE_CONFIG, self._make_lovelace_config)

    @callback
    def uninstall(self) -> None:
        """Put the original commands back."""
        handlers = self.hass.data.get(HANDLERS_KEY)
        if isinstance(handlers, dict):
            for command, original in self._originals.items():
                current = handlers.get(command)
                if current and current[0] is self._wrappers.get(command):
                    handlers[command] = original
        self._originals.clear()
        self._wrappers.clear()

    @property
    def installed(self) -> list[str]:
        """Commands currently wrapped."""
        return sorted(self._wrappers)

    def _wrap(
        self,
        handlers: dict[str, tuple[Handler, Any]],
        command: str,
        factory: Callable[[Handler], Handler],
    ) -> None:
        if command in self._wrappers:
            return
        entry = handlers.get(command)
        if not entry:
            _LOGGER.warning("Websocket command %s not found; HA-ACL can't filter it", command)
            return
        original, schema = entry
        wrapper = factory(original)
        self._originals[command] = (original, schema)
        self._wrappers[command] = wrapper
        handlers[command] = (wrapper, schema)

    def _make_get_panels(self, original: Handler) -> Handler:
        manager = self.manager

        @callback
        def get_panels(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> Any:
            user = connection.user
            if user is not None and user.is_admin:
                return original(hass, connection, msg)
            return original(
                hass,
                _FilteredConnection(connection, lambda key: manager.is_allowed(user, key)),
                msg,
            )

        return get_panels

    def _make_lovelace_config(self, original: Handler) -> Handler:
        manager = self.manager

        @callback
        def lovelace_config(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> Any:
            user = connection.user
            if user is None or not user.is_admin:
                url_path = msg.get("url_path") or DEFAULT_DASHBOARD
                if not manager.is_allowed(user, url_path):
                    connection.send_error(
                        msg["id"],
                        websocket_api.ERR_UNAUTHORIZED,
                        "You don't have access to this dashboard",
                    )
                    return None
            return original(hass, connection, msg)

        return lovelace_config
