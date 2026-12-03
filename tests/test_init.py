"""Tests for setup, the setup assistant and the page."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.stats_porter.const import CONF_SIDEBAR, DOMAIN, PANEL_URL


async def _setup(hass: HomeAssistant, **options) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SIDEBAR: True}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_setup_panel_and_unload(
    hass: HomeAssistant, hass_client: ClientSessionGenerator
) -> None:
    """The page appears for admins only, its file loads, unloading removes it."""
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    panel = hass.data["frontend_panels"][PANEL_URL]
    assert panel.sidebar_title == "Stats Porter"
    assert panel.require_admin
    module_url = panel.config["_panel_custom"]["module_url"]
    assert "?v=" in module_url

    client = await hass_client()
    response = await client.get(module_url)
    assert response.status == 200
    assert "stats-porter-panel" in await response.text()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert PANEL_URL not in hass.data["frontend_panels"]


async def test_hidden_from_sidebar(hass: HomeAssistant) -> None:
    """With the option off the page exists but is not listed."""
    await _setup(hass, **{CONF_SIDEBAR: False})
    assert hass.data["frontend_panels"][PANEL_URL].sidebar_title is None


async def test_config_flow_and_options(hass: HomeAssistant) -> None:
    """One click setup, one instance only, the option can be changed later."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SIDEBAR: True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    await hass.async_block_till_done()

    again = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert again["type"] is FlowResultType.ABORT
    assert again["reason"] == "single_instance_allowed"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SIDEBAR: False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.data["frontend_panels"][PANEL_URL].sidebar_title is None
