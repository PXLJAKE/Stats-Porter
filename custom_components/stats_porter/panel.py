"""The Stats Porter page in the sidebar."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN, NAME, PANEL_URL

STATIC_URL = f"/{DOMAIN}_static"
FRONTEND_DIR = Path(__file__).parent / "frontend"
_STATIC_REGISTERED = f"{DOMAIN}_static_registered"


async def async_register_panel(hass: HomeAssistant, version: str, show_in_sidebar: bool) -> None:
    """Serve the page files and register the page (admins only).

    Statistics are household data and the page can change them, so only
    administrators see it. Without a sidebar entry the page still exists
    under /stats-porter, it is just not listed.
    """
    if not hass.data.get(_STATIC_REGISTERED):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=True)]
        )
        hass.data[_STATIC_REGISTERED] = True

    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="stats-porter-panel",
        sidebar_title=NAME if show_in_sidebar else None,
        sidebar_icon="mdi:database-export-outline" if show_in_sidebar else None,
        # The version in the URL makes browsers load the new file after an update.
        module_url=f"{STATIC_URL}/stats-porter-panel.js?v={version}",
        config={"version": version},
        require_admin=True,
    )


def async_remove_panel(hass: HomeAssistant) -> None:
    """Remove the page from the sidebar."""
    frontend.async_remove_panel(hass, PANEL_URL)
