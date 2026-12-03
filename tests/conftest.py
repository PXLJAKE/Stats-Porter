"""Shared test fixtures."""

from __future__ import annotations

from homeassistant.components.recorder import Recorder
import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    recorder_mock: Recorder, enable_custom_integrations: None
) -> None:
    """Start the recorder first, then allow loading custom_components/stats_porter.

    Stats Porter needs the recorder in every test. It has to be created before
    Home Assistant itself, so it comes first here.
    """
