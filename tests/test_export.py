"""Tests for building the export table and files (no database needed)."""

from __future__ import annotations

from datetime import UTC, datetime
import io
from xml.etree import ElementTree
import zipfile
from zoneinfo import ZoneInfo

import pytest

from custom_components.stats_porter import export
from custom_components.stats_porter.export import (
    ExportTooLarge,
    Statistic,
    build_table,
    column_title,
    preset_range,
    statistics_from_metadata,
    to_csv,
    to_xlsx,
)

BERLIN = ZoneInfo("Europe/Berlin")
ENERGY = Statistic("sensor.energy", "Energie", "kWh", has_sum=True)
TEMP = Statistic("sensor.temp", "Temperatur", "°C", has_sum=False)


def _ts(text: str) -> float:
    return datetime.fromisoformat(text).timestamp()


DATA = {
    "sensor.energy": [
        {
            "start": _ts("2026-11-30T23:00:00+00:00"),
            "end": _ts("2026-12-01T00:00:00+00:00"),
            "change": 1.25,
            "state": 101.25,
            "sum": 11.25,
        },
        {
            "start": _ts("2026-12-01T00:00:00+00:00"),
            "end": _ts("2026-12-01T01:00:00+00:00"),
            "change": 0.5,
            "state": 101.75,
            "sum": 11.75,
        },
    ],
    "sensor.temp": [
        {
            "start": _ts("2026-12-01T00:00:00+00:00"),
            "end": _ts("2026-12-01T01:00:00+00:00"),
            "mean": 21.5,
            "min": 21.0,
            "max": 22.0,
        }
    ],
}


@pytest.mark.parametrize(
    ("preset", "start", "end"),
    [
        ("today", "2026-03-29T00:00:00+01:00", "2026-03-30T00:00:00+02:00"),
        ("yesterday", "2026-03-28T00:00:00+01:00", "2026-03-29T00:00:00+01:00"),
        ("last_7_days", "2026-03-22T00:00:00+01:00", "2026-03-29T00:00:00+01:00"),
        ("this_month", "2026-03-01T00:00:00+01:00", "2026-04-01T00:00:00+02:00"),
        ("last_month", "2026-02-01T00:00:00+01:00", "2026-03-01T00:00:00+01:00"),
        ("this_year", "2026-01-01T00:00:00+01:00", "2027-01-01T00:00:00+01:00"),
        ("last_year", "2025-01-01T00:00:00+01:00", "2026-01-01T00:00:00+01:00"),
    ],
)
def test_presets_follow_local_time(preset: str, start: str, end: str) -> None:
    """Ranges start at local midnight, also across the switch to summer time."""
    now = datetime(2026, 3, 29, 15, 30, tzinfo=BERLIN)
    got = preset_range(preset, now)
    assert got == (datetime.fromisoformat(start), datetime.fromisoformat(end))
    assert got[0].utcoffset() == datetime.fromisoformat(start).utcoffset()


def test_last_month_in_january() -> None:
    """Going back a month from January lands in December of the year before."""
    now = datetime(2027, 1, 15, tzinfo=BERLIN)
    start, end = preset_range("last_month", now)
    assert (start.year, start.month, end.year, end.month) == (2026, 12, 2027, 1)


def test_unknown_preset() -> None:
    """Unknown names are refused."""
    with pytest.raises(ValueError):
        preset_range("someday", datetime(2026, 1, 1, tzinfo=BERLIN))


def test_statistics_from_metadata_keeps_order_and_skips_unknown() -> None:
    """The chosen order is kept, unknown ids are left out, missing names fall back."""
    metadata = {
        "sensor.b": (2, {"name": None, "unit_of_measurement": None, "has_sum": False}),
        "sensor.a": (1, {"name": "A", "unit_of_measurement": "kWh", "has_sum": True}),
    }
    result = statistics_from_metadata(["sensor.b", "sensor.x", "sensor.a"], metadata)
    assert [s.statistic_id for s in result] == ["sensor.b", "sensor.a"]
    assert result[0].name == "sensor.b"
    assert result[1].has_sum
    assert column_title(result[0]) == "sensor.b"
    assert column_title(result[1]) == "A (kWh)"


def test_wide_table() -> None:
    """One row per time, meters show the consumption, others the average."""
    table = build_table([ENERGY, TEMP], DATA, "wide", BERLIN)
    assert table.headers == ["start", "end", "Energie (kWh)", "Temperatur (°C)"]
    assert len(table.rows) == 2
    first, second = table.rows
    assert first[0] == datetime(2026, 12, 1, 0, 0, tzinfo=BERLIN)
    assert first[2:] == [1.25, None]
    assert second[2:] == [0.5, 21.5]


def test_long_table() -> None:
    """One row per statistic and time, with every value."""
    table = build_table([ENERGY, TEMP], DATA, "long", BERLIN)
    assert table.headers[:5] == ["statistic_id", "name", "unit", "start", "end"]
    assert len(table.rows) == 3
    assert table.rows[0][:3] == ["sensor.energy", "Energie", "kWh"]
    assert table.rows[0][5:] == [None, None, None, 1.25, 101.25, 11.25]
    assert table.rows[2][5:8] == [21.5, 21.0, 22.0]


def test_too_many_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    """Huge exports are refused before they eat the memory of a small machine."""
    monkeypatch.setattr(export, "MAX_ROWS", 1)
    with pytest.raises(ExportTooLarge) as err:
        build_table([ENERGY, TEMP], DATA, "wide", BERLIN)
    assert err.value.rows == 2
    with pytest.raises(ExportTooLarge) as err:
        build_table([ENERGY, TEMP], DATA, "long", BERLIN)
    assert err.value.rows == 3


def test_csv_german_excel() -> None:
    """Semicolon, decimal comma, byte order mark and readable times."""
    table = build_table([ENERGY, TEMP], DATA, "wide", BERLIN)
    text = to_csv(table, exact=False).decode("utf-8")
    assert text.startswith("﻿start;end;Energie (kWh);Temperatur (°C)\r\n")
    assert "2026-12-01 00:00;2026-12-01 01:00;1,25;\r\n" in text
    assert "2026-12-01 01:00;2026-12-01 02:00;0,5;21,5\r\n" in text


def test_csv_exact_and_english() -> None:
    """The exact variant keeps the UTC offset; English Excel uses comma and dot."""
    table = build_table([ENERGY], DATA, "long", BERLIN)
    text = to_csv(table, delimiter=",", decimal=".", exact=True).decode("utf-8")
    assert "sensor.energy,Energie,kWh,2026-12-01T00:00:00+01:00," in text
    assert ",1.25,101.25,11.25\r\n" in text


def test_csv_cells() -> None:
    """Zero, negative zero, booleans and long decimals are written cleanly."""
    table = export.Table(["a", "b", "c", "d"], [[0.0, -0.0000001, True, 1 / 3]])
    text = to_csv(table, exact=False).decode("utf-8")
    assert text.endswith("0;0;True;0,333333\r\n")


def test_xlsx_is_a_valid_workbook() -> None:
    """The workbook opens as ZIP with well-formed XML, real dates and numbers."""
    table = build_table([ENERGY, TEMP], DATA, "wide", BERLIN)
    table.rows.append(["Text <&> \x01", None, 1, 2.5])
    body = to_xlsx(table, "Stat:ist/ik")
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        names = set(archive.namelist())
        assert {"[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"} <= names
        for name in names:
            ElementTree.fromstring(archive.read(name))
        workbook = archive.read("xl/workbook.xml").decode()
        sheet = archive.read("xl/worksheets/sheet1.xml").decode()
    assert 'name="Statistik"' in workbook
    # 2026-12-01 00:00 is day 46357 in Excel.
    assert '<c r="A2" s="1"><v>46357.0000000000</v></c>' in sheet
    assert '<c r="C2"><v>1.25</v></c>' in sheet
    assert "Text &lt;&amp;&gt; </t>" in sheet
    assert '<row r="1">' in sheet and '<row r="4">' in sheet


def test_column_letters() -> None:
    """Columns after Z continue with AA, AB ..."""
    assert [export._column_letter(i) for i in (0, 25, 26, 27, 701, 702)] == [
        "A",
        "Z",
        "AA",
        "AB",
        "ZZ",
        "AAA",
    ]


def test_local_time_conversion() -> None:
    """Timestamps are shown in the Home Assistant time zone."""
    assert export._local(0, UTC) == datetime(1970, 1, 1, tzinfo=UTC)


def test_float_noise_is_removed() -> None:
    """Sums added up in floats are shown as people expect."""
    stat = export.Statistic("sensor.e", "E", "kWh", has_sum=True)
    start = datetime(2026, 12, 1, tzinfo=UTC).timestamp()
    data = {"sensor.e": [{"start": start, "end": start + 3600, "change": 172.7999999999738}]}
    table = export.build_table([stat], data, "wide", UTC)
    assert table.rows[0][2] == 172.8
