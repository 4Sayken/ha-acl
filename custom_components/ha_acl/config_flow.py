"""Config flow for HA-ACL."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN, NAME


class HaAclConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add HA-ACL. There's nothing to fill in: everything is set on its own page."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm adding HA-ACL."""
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={})
        return self.async_show_form(step_id="user")
