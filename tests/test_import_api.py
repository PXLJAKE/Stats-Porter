"""Tests for uploading, writing and undoing imports."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from typing import Any

import aiohttp
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from custom_components.stats_porter import import_api

from .test_websocket_api import START, _setup


@pytest.fixture(autouse=True)
def backup_folder(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Keep backups out of the shared test configuration folder."""
    folder = tmp_path / "backups"
    monkeypatch.setattr(import_api, "_backup_folder", lambda hass: folder)
    return folder


async def _upload(client, content: bytes, field: str = "file") -> tuple[int, dict[str, Any]]:
    form = aiohttp.FormData()
    form.add_field(field, content, filename="../zähler.csv")
    response = await client.post("/api/stats_porter/import", data=form)
    return response.status, await response.json()


def _csv(*lines: str) -> bytes:
    return ("\n".join(lines) + "\n").encode()


async def _rows(hass: HomeAssistant, statistic_id: str) -> list[dict[str, Any]]:
    await async_wait_recording_done(hass)
    found = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        START - timedelta(days=1),
        START + timedelta(days=1),
        {statistic_id},
        "hour",
        None,
        {"sum", "state", "mean"},
    )
    return found.get(statistic_id, [])


async def _ws(client, **msg: Any) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


def _iso(hours: int) -> str:
    return (START + timedelta(hours=hours)).isoformat()


async def test_upload_needs_admin(
    hass: HomeAssistant, hass_client: ClientSessionGenerator, hass_read_only_access_token: str
) -> None:
    """Only admins can upload."""
    await _setup(hass)
    client = await hass_client(hass_read_only_access_token)
    form = aiohttp.FormData()
    form.add_field("file", b"a;b\n1;2\n", filename="a.csv")
    response = await client.post("/api/stats_porter/import", data=form)
    assert response.status == 403


async def test_upload_errors(hass: HomeAssistant, hass_client: ClientSessionGenerator) -> None:
    """A broken or missing file gets a reason the page can show."""
    await _setup(hass)
    client = await hass_client()
    assert await _upload(client, b"") == (400, {"error": "empty"})
    assert await _upload(client, b"a;b\n1;2\n", field="other") == (400, {"error": "no_file"})
    response = await client.post("/api/stats_porter/import", data=b"plain")
    assert response.status == 400


async def test_upload_too_big(
    hass: HomeAssistant, hass_client: ClientSessionGenerator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Large uploads stop while reading."""
    await _setup(hass)
    monkeypatch.setattr(import_api, "MAX_FILE_BYTES", 5)
    client = await hass_client()
    assert await _upload(client, b"a;b\n1;2\n" * 10) == (400, {"error": "too_big"})


async def test_import_meter_and_undo(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Readings in the middle are written, later hours move up, undo puts it back."""
    await _setup(hass)
    client = await hass_client()
    status, result = await _upload(
        client, _csv("statistic_id;start;state", f"sensor.energy;{_iso(1)};101,5")
    )
    assert status == 200
    assert result["file"] == "zähler.csv"
    assert result["mode"] == "multi"
    [plan] = result["plans"]
    assert plan["name"] == "Energie"
    assert plan["kind"] == "state"
    assert plan["overwritten"] == 1
    assert plan["adjustment"] == pytest.approx(0.5)
    assert result["can_apply"]

    ws = await hass_ws_client(hass)
    response = await _ws(ws, type="stats_porter/import/apply", token=result["token"])
    assert response["success"], response
    backup = response["result"]["backup"]
    assert response["result"]["rows"] == 1
    rows = await _rows(hass, "sensor.energy")
    assert [row["sum"] for row in rows] == pytest.approx([0.0, 1.5, 2.5])
    assert rows[1]["state"] == pytest.approx(101.5)

    # The token is used up.
    response = await _ws(ws, type="stats_porter/import/apply", token=result["token"])
    assert response["error"]["code"] == "expired"

    response = await _ws(ws, type="stats_porter/import/backups")
    [listed] = response["result"]
    assert listed["name"] == backup
    assert listed["file"] == "zähler.csv"
    assert listed["statistics"] == ["sensor.energy"]
    assert not listed["undone"]

    cleared: list[tuple] = []

    async def fake_clear(hass, ids, start, end) -> None:
        cleared.append((ids, start, end))

    monkeypatch.setattr(import_api, "supports_range_clear", lambda hass: True)
    monkeypatch.setattr(import_api, "async_clear_range", fake_clear)
    response = await _ws(ws, type="stats_porter/import/undo", name=backup)
    assert response["success"], response
    assert cleared == [(["sensor.energy"], START + timedelta(hours=1), START + timedelta(hours=2))]
    rows = await _rows(hass, "sensor.energy")
    assert [row["sum"] for row in rows] == pytest.approx([0.0, 1.0, 2.0])
    assert rows[1]["state"] == pytest.approx(101.0)

    response = await _ws(ws, type="stats_porter/import/undo", name=backup)
    assert response["error"]["code"] == "already_undone"
    response = await _ws(ws, type="stats_porter/import/backups")
    assert response["result"][0]["undone"]


async def test_new_external_statistic(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A single-column file goes to a chosen new statistic; undo removes it again."""
    await _setup(hass)
    client = await hass_client()
    status, result = await _upload(client, _csv("Zeit;Verbrauch", f"{_iso(0)};2", f"{_iso(1)};3"))
    assert status == 200
    assert result["mode"] == "single"
    assert result["plans"] == []
    assert not result["can_apply"]
    assert result["sample"][0] == [_iso(0), "2"]

    ws = await hass_ws_client(hass)
    response = await _ws(
        ws,
        type="stats_porter/import/analyze",
        token=result["token"],
        target="stats_porter:garden",
        value_column=1,
        kind="delta",
        unit="kWh",
    )
    [plan] = response["result"]["plans"]
    assert not plan["exists"]
    assert "new_statistic" in [issue["code"] for issue in plan["issues"]]
    response = await _ws(ws, type="stats_porter/import/apply", token=result["token"])
    assert response["success"], response
    rows = await _rows(hass, "stats_porter:garden")
    assert [row["sum"] for row in rows] == pytest.approx([2.0, 5.0])

    cleared: list[tuple] = []

    async def fake_clear(hass, ids, start, end) -> None:
        cleared.append(ids)

    monkeypatch.setattr(import_api, "supports_range_clear", lambda hass: True)
    monkeypatch.setattr(import_api, "async_clear_range", fake_clear)
    response = await _ws(ws, type="stats_porter/import/undo", name=response["result"]["backup"])
    assert response["success"]
    assert cleared == [["stats_porter:garden"]]


async def test_errors_and_expiry(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Files with errors can not be written; old uploads expire; few are kept."""
    await _setup(hass)
    client = await hass_client()
    status, result = await _upload(
        client, _csv("statistic_id;start;mean", f"not valid;{_iso(0)};1")
    )
    assert status == 200
    assert result["plans"][0]["issues"][0]["code"] == "invalid_statistic_id"
    ws = await hass_ws_client(hass)
    response = await _ws(ws, type="stats_porter/import/apply", token=result["token"])
    assert response["error"]["code"] == "not_ready"

    # A statistic that exists but whose rows all failed still finds its metadata.
    status, result = await _upload(client, _csv("statistic_id;start;mean", "test:outside;kaputt;1"))
    assert result["plans"][0]["exists"]

    for _ in range(3):
        await _upload(client, _csv("Zeit;Wert", f"{_iso(0)};1"))
    assert len(hass.data[import_api._DATA]) == import_api.MAX_UPLOADS

    monkeypatch.setattr(import_api, "UPLOAD_TTL", -1)
    response = await _ws(ws, type="stats_porter/import/analyze", token=result["token"])
    assert response["error"]["code"] == "expired"


async def test_undo_problems(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing backups and old Home Assistant versions are explained."""
    await _setup(hass)
    ws = await hass_ws_client(hass)
    response = await _ws(ws, type="stats_porter/import/backups")
    assert response["result"] == []
    response = await _ws(ws, type="stats_porter/import/undo", name="../nope.json")
    assert response["error"]["code"] == "not_found"

    folder = import_api._backup_folder(hass)
    folder.mkdir(parents=True)
    (folder / "broken.json").write_text("{")
    (folder / "ok.json").write_text(json.dumps({"entries": []}))
    response = await _ws(ws, type="stats_porter/import/backups")
    assert [item["name"] for item in response["result"]] == ["ok.json"]

    monkeypatch.setattr(import_api, "supports_range_clear", lambda hass: False)
    response = await _ws(ws, type="stats_porter/import/undo", name="ok.json")
    assert response["error"]["code"] == "needs_2026_11"


async def test_backups_are_limited(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the newest backups are kept."""
    await _setup(hass)
    monkeypatch.setattr(import_api, "KEEP_BACKUPS", 2)
    folder = import_api._backup_folder(hass)
    folder.mkdir(parents=True)
    for name in ("2020-01-01_a.json", "2020-01-02_b.json"):
        (folder / name).write_text("{}")
    name = await hass.async_add_executor_job(import_api._write_backup, hass, [], "x y.csv")
    assert name.endswith("_x_y.json")
    assert sorted(p.name for p in folder.iterdir()) == ["2020-01-02_b.json", name]


async def test_range_clear_detection(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    """The time range is passed on when Home Assistant supports it."""
    await _setup(hass)
    calls: list[dict] = []

    def clear(ids, *, start_time=None, end_time=None, on_done=None) -> None:
        calls.append({"ids": ids, "start": start_time, "end": end_time})

    instance = get_instance(hass)
    monkeypatch.setattr(instance, "async_clear_statistics", clear)
    assert import_api.supports_range_clear(hass)
    end = START + timedelta(hours=1)
    await import_api.async_clear_range(hass, ["sensor.energy"], START, end)
    assert calls == [{"ids": ["sensor.energy"], "start": START, "end": end}]


def test_metadata_for_new_measurement() -> None:
    """New measurements get an average; unknown units no unit class."""
    plan = import_api.Plan("sensor.new", "mean", False, [], [], None, None, 0)
    meta = import_api._metadata_for(plan, None, "Neu", "Bananen")
    assert meta["source"] == "recorder"
    assert meta["unit_class"] is None
    assert meta["name"] == "Neu"
    assert isinstance(datetime.now(), datetime)
