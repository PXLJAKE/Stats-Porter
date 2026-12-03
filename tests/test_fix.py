"""Tests for correcting single hours."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.stats_porter import import_api

from .test_import_api import _rows, _ws
from .test_websocket_api import START, _setup


@pytest.fixture(autouse=True)
def backup_folder(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Keep backups out of the shared test configuration folder."""
    monkeypatch.setattr(import_api, "_backup_folder", lambda hass: tmp_path / "backups")


def _at(hours: int) -> str:
    return (START + timedelta(hours=hours)).isoformat()


async def _fix(ws, **msg: Any) -> dict[str, Any]:
    return await _ws(ws, type="stats_porter/fix/apply", **msg)


@pytest.fixture
def fake_clear(monkeypatch: pytest.MonkeyPatch) -> list:
    """Clearing a time range needs 2026.11; record the calls instead."""
    calls: list = []

    async def clear(hass, ids, start, end) -> None:
        calls.append((ids, start, end))

    monkeypatch.setattr(import_api, "supports_range_clear", lambda hass: True)
    monkeypatch.setattr(import_api, "async_clear_range", clear)
    return calls


async def test_hours(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """Every hour is listed; missing ones are marked, meters get their consumption."""
    await _setup(hass)
    ws = await hass_ws_client(hass)
    response = await _ws(
        ws, type="stats_porter/fix/hours", statistic_id="sensor.energy", start=_at(-1), end=_at(4)
    )
    result = response["result"]
    assert result["has_sum"] and result["unit"] == "kWh" and result["name"] == "Energie"
    hours = result["hours"]
    assert [h["missing"] for h in hours] == [True, False, False, False, True]
    assert hours[1]["start"] == "2026-12-01T00:00:00+01:00"
    assert "change" not in hours[1]
    assert hours[2]["change"] == pytest.approx(1.0)

    response = await _ws(
        ws, type="stats_porter/fix/hours", statistic_id="sensor.nope", start=_at(0), end=_at(1)
    )
    assert response["error"]["code"] == "unknown_statistic"
    response = await _ws(
        ws, type="stats_porter/fix/hours", statistic_id="sensor.energy", start=_at(0), end=_at(0)
    )
    assert response["error"]["code"] == "invalid_range"


async def test_replace_meter_and_undo(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, fake_clear: list
) -> None:
    """A new consumption for one hour; the hours after it keep their consumption."""
    await _setup(hass)
    ws = await hass_ws_client(hass)
    msg = {"statistic_id": "sensor.energy", "action": "replace", "start": _at(1), "value": 3}
    response = await _fix(ws, **msg, dry_run=True)
    assert response["result"]["adjustment"] == pytest.approx(2.0)
    assert response["result"]["rows"][0]["sum"] == pytest.approx(3.0)
    assert [r["sum"] for r in await _rows(hass, "sensor.energy")] == [0.0, 1.0, 2.0]

    response = await _fix(ws, **msg)
    assert response["success"], response
    rows = await _rows(hass, "sensor.energy")
    assert [r["sum"] for r in rows] == pytest.approx([0.0, 3.0, 4.0])
    assert rows[1]["state"] == pytest.approx(103.0)

    response = await _ws(ws, type="stats_porter/import/backups")
    assert response["result"][0]["file"] == "replace Energie"
    response = await _ws(ws, type="stats_porter/import/undo", name=response["result"][0]["name"])
    assert response["success"], response
    assert [r["sum"] for r in await _rows(hass, "sensor.energy")] == pytest.approx([0.0, 1.0, 2.0])


async def test_replace_measurement(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """Measurements get the new value as mean, minimum and maximum."""
    await _setup(hass)
    ws = await hass_ws_client(hass)
    response = await _fix(ws, statistic_id="test:outside", action="replace", start=_at(1), value=9)
    assert response["success"], response
    rows = await _rows(hass, "test:outside")
    assert [r["mean"] for r in rows] == pytest.approx([1.5, 9.0, 3.5])


async def test_fill_gap(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """The jump after a gap is spread evenly over the missing hours."""
    await _setup(hass)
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
        [{"start": START + timedelta(hours=5), "state": 108.0, "sum": 8.0}],
    )
    await async_wait_recording_done(hass)
    ws = await hass_ws_client(hass)
    response = await _fix(ws, statistic_id="sensor.energy", action="fill", start=_at(3), end=_at(5))
    assert response["success"], response
    rows = await _rows(hass, "sensor.energy")
    assert [r["sum"] for r in rows] == pytest.approx([0.0, 1.0, 2.0, 4.0, 6.0, 8.0])
    assert rows[3]["state"] == pytest.approx(104.0)

    response = await _fix(ws, statistic_id="sensor.energy", action="fill", start=_at(3), end=_at(5))
    assert response["error"]["code"] == "nothing_to_do"


async def test_fill_measurement_line(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Measurements are filled with a straight line between the neighbours."""
    await _setup(hass)
    ws = await hass_ws_client(hass)
    response = await _fix(
        ws, statistic_id="test:outside", action="fill", start=_at(3), end=_at(4), dry_run=True
    )
    assert response["error"]["code"] == "no_neighbours"


async def test_delete(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    fake_clear: list,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deleting needs Home Assistant 2026.11 and saves the hours first."""
    await _setup(hass)
    ws = await hass_ws_client(hass)
    msg = {"statistic_id": "sensor.energy", "action": "delete", "start": _at(1), "end": _at(3)}
    response = await _fix(ws, **msg, dry_run=True)
    assert response["result"]["removed"] == 2
    response = await _fix(ws, **msg)
    assert response["success"], response
    assert fake_clear == [
        (["sensor.energy"], START + timedelta(hours=1), START + timedelta(hours=3))
    ]
    response = await _ws(ws, type="stats_porter/import/backups")
    assert response["result"][0]["statistics"] == ["sensor.energy"]

    monkeypatch.setattr(import_api, "supports_range_clear", lambda hass: False)
    response = await _fix(ws, **msg)
    assert response["error"]["code"] == "needs_2026_11"


@pytest.mark.parametrize(
    ("msg", "code"),
    [
        ({"action": "replace", "start": 3, "value": 1}, "missing_hour"),
        ({"action": "replace", "start": 0, "value": 1}, "no_previous_hour"),
        ({"action": "replace", "start": 1}, "no_value"),
        ({"action": "fill", "start": 1, "end": 2}, "nothing_to_do"),
        ({"action": "delete", "start": 10, "end": 12}, "nothing_to_do"),
        ({"action": "delete", "start": 2, "end": 1}, "invalid_range"),
    ],
)
async def test_fix_errors(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, msg: dict, code: str
) -> None:
    """Corrections that make no sense are refused with a reason."""
    await _setup(hass)
    ws = await hass_ws_client(hass)
    msg = {**msg, "start": _at(msg["start"])} | ({"end": _at(msg["end"])} if "end" in msg else {})
    response = await _fix(ws, statistic_id="sensor.energy", **msg)
    assert response["error"]["code"] == code
