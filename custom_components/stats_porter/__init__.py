"""Stats Porter: export, import and fix long-term statistics in Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from . import fix, import_api, panel, services, websocket_api
from .const import CONF_SIDEBAR, DEFAULT_SIDEBAR, DOMAIN

_WS_REGISTERED = f"{DOMAIN}_ws_registered"


def show_in_sidebar(entry: ConfigEntry) -> bool:
    """Read the sidebar choice, options win over the original setup data."""
    return bool({**entry.data, **entry.options}.get(CONF_SIDEBAR, DEFAULT_SIDEBAR))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Stats Porter.

    Nothing runs in the background: no polling, no timers, no entities.
    Work only happens while somebody uses the page or calls an action.
    """
    if not hass.data.get(_WS_REGISTERED):
        # Commands and the download address cannot be removed again, so they
        # are registered once per Home Assistant start.
        websocket_api.async_register(hass)
        import_api.async_register(hass)
        fix.async_register(hass)
        hass.data[_WS_REGISTERED] = True
    services.async_register(hass)
    entry.async_on_unload(lambda: services.async_unregister(hass))

    integration = await async_get_integration(hass, entry.domain)
    await panel.async_register_panel(hass, str(integration.version), show_in_sidebar(entry))
    entry.async_on_unload(lambda: panel.async_remove_panel(hass))
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload Stats Porter."""
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Apply changed options by reloading."""
    await hass.config_entries.async_reload(entry.entry_id)
