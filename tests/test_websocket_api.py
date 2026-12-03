"""Tests for the page commands, the download and the export action."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    async_import_statistics,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from custom_components.stats_porter import export
from custom_components.stats_porter.const import CONF_SIDEBAR, DOMAIN

START = datetime(2026, 11, 30, 23, 0, tzinfo=dt_util.UTC)


async def _setup(hass: HomeAssistant) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SIDEBAR: True})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    async_import_statistics(
        hass,
        {
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
            "name": "Energie",
            "source": "recorder",
            "statistic_id": "sensor.energy",
            "unit_class": "energy",
            "unit_of_measurement": "kWh",
        },
        [
            {"start": START + timedelta(hours=i), "state": 100 + i, "sum": float(i)}
            for i in range(3)
        ],
    )
    async_add_external_statistics(
        hass,
        {
            "has_sum": False,
            "mean_type": StatisticMeanType.ARITHMETIC,
            "name": "Außen",
            "source": "test",
            "statistic_id": "test:outside",
            "unit_class": "temperature",
            "unit_of_measurement": "°C",
        },
        [
            {"start": START + timedelta(hours=i), "mean": 1.5 + i, "min": 1.0, "max": 3.0}
            for i in range(3)
        ],
    )
    await async_wait_recording_done(hass)


FIELDS = {
    "statistic_ids": ["sensor.energy", "test:outside"],
    "start": "2026-12-01T00:00:00",
    "end": "2026-12-01T03:00:00",
    "period": "hour",
}


async def test_list_statistics(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """The page gets every statistic, sorted by name."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "stats_porter/statistics"})
    response = await client.receive_json()
    assert response["success"]
    assert [item["statistic_id"] for item in response["result"]] == [
        "test:outside",
        "sensor.energy",
    ]
    assert response["result"][1] == {
        "statistic_id": "sensor.energy",
        "name": "Energie",
        "unit": "kWh",
        "has_sum": True,
        "source": "recorder",
    }


async def test_entity_name_and_end(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """Entity statistics use the entity's name; days end at the chosen end."""
    await _setup(hass)
    hass.states.async_set("sensor.energy", "3", {"friendly_name": "Stromzähler"})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "stats_porter/preview",
            **FIELDS,
            "statistic_ids": ["sensor.energy"],
            "start": "2026-11-30T00:00:00",
            "end": "2026-12-01T00:00:00",
            "period": "day",
        }
    )
    response = await client.receive_json()
    assert response["result"]["headers"] == ["start", "end", "Stromzähler (kWh)"]
    # The values start at 1 December; the day that begins at the end is left out.
    assert response["result"]["rows"] == []

    await client.send_json_auto_id(
        {
            "type": "stats_porter/preview",
            **FIELDS,
            "statistic_ids": ["sensor.energy"],
            "start": "2026-12-01T00:00:00",
            "end": "2026-12-02T00:00:00",
            "period": "day",
        }
    )
    response = await client.receive_json()
    assert [row[0] for row in response["result"]["rows"]] == ["2026-12-01T00:00:00+01:00"]

    await client.send_json_auto_id({"type": "stats_porter/statistics"})
    names = {i["statistic_id"]: i["name"] for i in (await client.receive_json())["result"]}
    assert names["sensor.energy"] == "Stromzähler"


async def test_preview(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """The preview shows the table head and the number of rows."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "stats_porter/preview", **FIELDS})
    response = await client.receive_json()
    assert response["success"], response
    result = response["result"]
    assert result["headers"] == ["start", "end", "Energie (kWh)", "Außen (°C)"]
    assert result["total"] == 3
    # The first hour has no change because there is no earlier value to compare.
    assert result["rows"][0][0] == "2026-12-01T00:00:00+01:00"
    assert result["rows"][1][2:] == [1.0, 2.5]


async def test_preview_errors(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Wrong ranges and huge exports get a clear error."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "stats_porter/preview", **FIELDS, "end": "2026-11-01T00:00:00"}
    )
    response = await client.receive_json()
    assert response["error"]["code"] == "invalid_range"

    await client.send_json_auto_id(
        {"type": "stats_porter/preview", "statistic_ids": ["sensor.energy"]}
    )
    response = await client.receive_json()
    assert response["error"]["code"] == "invalid_range"

    monkeypatch.setattr(export, "MAX_ROWS", 1)
    await client.send_json_auto_id({"type": "stats_porter/preview", **FIELDS})
    response = await client.receive_json()
    assert response["error"] == {"code": "too_large", "message": "2"}


async def test_preset(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """A preset replaces start and end."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "stats_porter/preview", "statistic_ids": ["sensor.energy"], "preset": "today"}
    )
    response = await client.receive_json()
    assert response["success"]


async def test_download(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    """The signed address delivers the file as a download, without a login header."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    http = await hass_client_no_auth()

    await client.send_json_auto_id({"type": "stats_porter/download_url", **FIELDS})
    response = await client.receive_json()
    url = response["result"]["url"]
    assert "authSig=" in url

    result = await http.get(url)
    assert result.status == 200
    assert result.headers["Content-Type"] == "text/csv; charset=utf-8"
    assert (
        result.headers["Content-Disposition"]
        == 'attachment; filename="statistics_2026-12-01_2026-12-01_hour.csv"'
    )
    text = await result.text()
    assert "2026-12-01 01:00;2026-12-01 02:00;1;2,5" in text

    await client.send_json_auto_id(
        {"type": "stats_porter/download_url", **FIELDS, "format": "xlsx", "layout": "long"}
    )
    url = (await client.receive_json())["result"]["url"]
    result = await http.get(url)
    assert result.status == 200
    assert result.headers["Content-Type"].startswith("application/vnd.openxmlformats")
    assert (await result.read())[:2] == b"PK"

    # Changing the address breaks the signature.
    assert (await http.get(url.replace("long", "wide"))).status == 401
    assert (await http.get("/api/stats_porter/export?ids=x")).status == 401


async def test_download_errors(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client: ClientSessionGenerator,
    hass_admin_user,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bad requests, huge exports and non-admins are refused."""
    await _setup(hass)
    http = await hass_client()
    base = (
        "/api/stats_porter/export?ids=sensor.energy&start=2026-12-01T00:00:00"
        "&end=2026-12-01T03:00:00&period=hour&layout=wide&format=csv&delimiter=;&decimal=,"
    )
    assert (await http.get(base)).status == 200
    assert (await http.get(base.replace("period=hour", "period=year"))).status == 400
    assert (await http.get(base.replace("ids=sensor.energy", "ids=,"))).status == 400
    assert (await http.get(base.replace("end=2026-12-01", "end=2026-10-01"))).status == 400

    monkeypatch.setattr(export, "MAX_ROWS", 1)
    assert (
        await http.get(base.replace("ids=sensor.energy", "ids=sensor.energy,test:outside"))
    ).status == 413

    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "stats_porter/download_url", **FIELDS, "end": "2026-11-01T00:00:00"}
    )
    assert (await client.receive_json())["error"]["code"] == "invalid_range"

    hass_admin_user.groups = []
    assert (await http.get(base)).status == 403


async def test_export_action(hass: HomeAssistant, tmp_path: Path) -> None:
    """The action writes the file into the config folder and says where."""
    hass.config.config_dir = str(tmp_path)
    await _setup(hass)
    response = await hass.services.async_call(
        DOMAIN,
        "export",
        {**FIELDS, "format": "xlsx", "filename": "../../evil/pellets"},
        blocking=True,
        return_response=True,
    )
    path = Path(response["path"])
    assert path == tmp_path / "stats_porter" / "pellets.xlsx"
    assert path.read_bytes()[:2] == b"PK"
    assert response["rows"] == 3

    await hass.services.async_call(DOMAIN, "export", FIELDS, blocking=True)
    assert (tmp_path / "stats_porter" / "statistics_2026-12-01_2026-12-01_hour.csv").exists()


async def test_export_action_errors(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Clear messages for a wrong range and for too many rows."""
    hass.config.config_dir = str(tmp_path)
    await _setup(hass)
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "export", {**FIELDS, "end": "2026-11-01T00:00:00"}, blocking=True
        )
    assert err.value.translation_key == "invalid_range"
    monkeypatch.setattr(export, "MAX_ROWS", 1)
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "export", FIELDS, blocking=True)
    assert err.value.translation_key == "too_large"


def test_safe_file_name() -> None:
    """Folders and odd characters are removed, the extension is added once."""
    from custom_components.stats_porter.services import safe_file_name

    assert safe_file_name("../x/Pellets 2026!", "csv") == "Pellets 2026_.csv"
    assert safe_file_name("a.CSV", "csv") == "a.CSV"
    assert safe_file_name("...", "xlsx") == "statistics.xlsx"
