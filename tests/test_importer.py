"""Tests for reading files and planning imports (no database needed)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import io
import zipfile
from zoneinfo import ZoneInfo

import pytest

from custom_components.stats_porter import importer
from custom_components.stats_porter.export import Statistic, build_table, to_csv, to_xlsx
from custom_components.stats_porter.importer import (
    Existing,
    ImportFileError,
    Point,
    Series,
    build_plan,
    chart,
    detect_layout,
    guess_kind,
    parse_number,
    parse_time,
    read_file,
    series_from_table,
)

BERLIN = ZoneInfo("Europe/Berlin")
NOW = datetime(2026, 12, 3, 20, 0, tzinfo=UTC)


def _codes(plan) -> dict[str, str]:
    return {issue.code: issue.level for issue in plan.issues}


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1,5", 1.5),
        ("1.5", 1.5),
        ("1.234,5", 1234.5),
        ("1,234.5", 1234.5),
        ("1.234.567", 1234567),
        ("1,234,567", 1234567),
        (" -3 ", -3.0),
        ("1\u00a0234,5", 1234.5),
        (2, 2.0),
        ("", None),
        ("abc", None),
        ("1e5", None),
        (True, None),
        (None, None),
        (float("nan"), None),
    ],
)
def test_parse_number(text, value) -> None:
    """German and English numbers are both understood."""
    assert parse_number(text) == value


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-01T05:00:00+01:00", datetime(2026, 12, 1, 4, tzinfo=UTC)),
        ("2026-12-01T04:00:00Z", datetime(2026, 12, 1, 4, tzinfo=UTC)),
        ("2026-12-01 05:00", datetime(2026, 12, 1, 5, tzinfo=BERLIN)),
        ("01.12.2026 05:00", datetime(2026, 12, 1, 5, tzinfo=BERLIN)),
        ("01.12.2026", datetime(2026, 12, 1, tzinfo=BERLIN)),
        ("01.12.26", datetime(2026, 12, 1, tzinfo=BERLIN)),
        (datetime(2026, 12, 1, 5), datetime(2026, 12, 1, 5, tzinfo=BERLIN)),
        (datetime(2026, 12, 1).date(), datetime(2026, 12, 1, tzinfo=BERLIN)),
        ("gestern", None),
        (5, None),
    ],
)
def test_parse_time(text, expected) -> None:
    """Common spellings work; times without a zone are local time."""
    assert parse_time(text, BERLIN) == expected


def test_read_csv_german() -> None:
    """Semicolons, Windows encoding and empty lines are handled."""
    data = "Datum;Zählerstand\r\n01.12.2026 00:00;100,5\r\n\r\n02.12.2026 00:00;110\r\n".encode(
        "cp1252"
    )
    table = read_file(data)
    assert table.headers == ["Datum", "Zählerstand"]
    assert table.rows == [["01.12.2026 00:00", "100,5"], ["02.12.2026 00:00", "110"]]


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "empty"),
        (b"just one column\n1\n", "one_column"),
        (b"a;b\n", "empty"),
        (b"PK\x03\x04broken", "unreadable"),
        (b"a\x00;b\n1;2\n", "unreadable"),
    ],
)
def test_read_errors(data: bytes, code: str) -> None:
    """Broken files get a clear reason."""
    with pytest.raises(ImportFileError) as err:
        read_file(data)
    assert err.value.code == code


def test_read_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Too big files and too many rows are refused."""
    monkeypatch.setattr(importer, "MAX_FILE_BYTES", 10)
    with pytest.raises(ImportFileError, match="too_big"):
        read_file(b"a;b\n1;2\n3;4\n")
    monkeypatch.setattr(importer, "MAX_FILE_BYTES", 1000)
    monkeypatch.setattr(importer, "MAX_IMPORT_ROWS", 1)
    with pytest.raises(ImportFileError, match="too_many_rows"):
        read_file(b"a;b\n1;2\n3;4\n")


def test_round_trip_own_xlsx_and_csv() -> None:
    """What Stats Porter exports in the long layout, it can read again."""
    stat = Statistic("sensor.gas", "Gas", "m³", has_sum=True)
    start = datetime(2026, 12, 1, tzinfo=UTC).timestamp()
    data = {"sensor.gas": [{"start": start, "end": start + 3600, "sum": 5.5, "state": 105.5}]}
    table = build_table([stat], data, "long", BERLIN)
    for blob in (to_xlsx(table), to_csv(table, exact=True)):
        raw = read_file(blob)
        layout = detect_layout(raw)
        assert layout.mode == "multi"
        [series] = series_from_table(raw, layout, BERLIN)
        assert series.statistic_id == "sensor.gas"
        assert series.unit == "m³"
        assert series.name == "Gas"
        [point] = series.points
        assert point.start.astimezone(UTC) == datetime(2026, 12, 1, tzinfo=UTC)
        assert point.values == {"sum": 5.5, "state": 105.5}
        assert guess_kind(series, None) == "sum"


def _xlsx(sheet: str, shared: str | None = None, styles: str | None = None) -> bytes:
    buffer = io.BytesIO()
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="A" sheetId="1" r:id="rId9"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId9" Target="/xl/worksheets/data.xml"/></Relationships>',
        )
        archive.writestr(
            "xl/worksheets/data.xml", f"<worksheet {ns}><sheetData>{sheet}</sheetData></worksheet>"
        )
        if shared:
            archive.writestr("xl/sharedStrings.xml", f"<sst {ns}>{shared}</sst>")
        if styles:
            archive.writestr("xl/styles.xml", f"<styleSheet {ns}>{styles}</styleSheet>")
    return buffer.getvalue()


def test_read_excel_made_by_excel() -> None:
    """Shared strings, date styles, booleans and gaps as Excel writes them."""
    blob = _xlsx(
        '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row>'
        '<row r="2"><c r="A2" s="1"><v>46357.25</v></c><c r="C2"><v>12.5</v></c><c r="D2" t="b"><v>1</v></c></row>'
        '<row r="3"><c r="A3" s="2"><v>46358</v></c><c t="str"><v>x</v></c><c r="C3"><v>13</v></c></row>'
        '<row r="4"><c r="A4" t="e"><v>#N/A</v></c><c r="B4"/></row>',
        shared="<si><t>Zeit</t></si><si><r><t>Wert</t></r><r><t> kg</t></r></si>",
        styles='<numFmts><numFmt numFmtId="170" formatCode="[$-407]dd.mm.yyyy;@"/></numFmts>'
        '<cellXfs><xf numFmtId="0"/><xf numFmtId="22"/><xf numFmtId="170"/></cellXfs>',
    )
    table = read_file(blob)
    assert table.headers == ["Zeit", "", "Wert kg"]
    assert table.rows[0][:3] == [datetime(2026, 12, 1, 6, 0), None, 12.5]
    assert table.rows[0][3] is True
    assert table.rows[1][:3] == [datetime(2026, 12, 2), "x", 13.0]
    layout = detect_layout(table)
    assert (layout.mode, layout.time_column, layout.value_columns) == ("single", 0, [2])


def test_read_excel_without_rows() -> None:
    """An empty sheet is empty."""
    with pytest.raises(ImportFileError, match="empty"):
        read_file(_xlsx(""))


def test_detect_layout_errors() -> None:
    """Without a time column or numbers there is nothing to import."""
    with pytest.raises(ImportFileError, match="no_time_column"):
        detect_layout(importer.RawTable(["statistic_id", "value"], [["a", "1"]]))
    with pytest.raises(ImportFileError, match="no_value_column"):
        detect_layout(importer.RawTable(["Zeit", "Notiz"], [["01.12.2026", "voll"]]))


def test_klausj1_format() -> None:
    """The format of the import_statistics integration is read, delta included."""
    raw = read_file(
        b"statistic_id\tunit\tstart\tdelta\n"
        b"sensor.gas\tm\xc2\xb3\t01.12.2026 00:00\t1,5\n"
        b"sensor.gas\tm\xc2\xb3\t01.12.2026 01:00\t\n"
        b"sensor.gas\tm\xc2\xb3\tkaputt\t2\n"
        b"sensor.gas\tm\xc2\xb3\t01.12.2026 02:00\tzwei\n"
        b"\tm\xc2\xb3\t01.12.2026 02:00\t1\n"
    )
    layout = detect_layout(raw)
    [series] = series_from_table(raw, layout, BERLIN)
    assert series.bad_times == [4]
    assert series.bad_numbers == [5]
    assert [p.values for p in series.points] == [{"change": 1.5}]
    assert guess_kind(series, True) == "delta"


def test_single_column_file_needs_target() -> None:
    """Without a chosen statistic nothing is planned yet."""
    raw = read_file(b"Zeit;A;B\n01.12.2026;1;x\nfoo;2;3\n02.12.2026;;\n03.12.2026;y;4\n")
    layout = detect_layout(raw)
    assert layout.value_columns == [1, 2]
    assert series_from_table(raw, layout, BERLIN) == []
    [series] = series_from_table(raw, layout, BERLIN, target="sensor.x", value_column=2)
    assert series.bad_times == [3]
    assert series.bad_numbers == [2]
    assert [p.values["value"] for p in series.points] == [4.0]


def _series(values: list[tuple[str, float]], key: str = "value") -> Series:
    return Series(
        "sensor.x",
        points=[
            Point(i + 2, datetime.fromisoformat(t), {key: v}) for i, (t, v) in enumerate(values)
        ],
    )


def _rows(*items: tuple[str, float, float]) -> list[dict]:
    return [
        {"start": datetime.fromisoformat(t).timestamp(), "sum": s, "state": st}
        for t, s, st in items
    ]


METER = {"has_sum": True, "unit_of_measurement": "kWh"}


def test_meter_readings_continue_the_total() -> None:
    """Meter readings become a running total that continues the hour before."""
    existing = Existing(
        METER,
        rows=_rows(("2026-11-30T23:00:00+00:00", 50.0, 1000.0)),
        latest_start=datetime(2026, 12, 2, tzinfo=UTC).timestamp(),
    )
    series = _series(
        [
            ("2026-12-01T00:00:00+00:00", 1002.0),
            ("2026-12-01T01:00:00+00:00", 1005.0),
            ("2026-12-01T02:00:00+00:00", 3.0),
        ]
    )
    plan = build_plan(series, "state", existing, NOW)
    assert [(r["sum"], r["state"]) for r in plan.rows] == [
        (52.0, 1002.0),
        (55.0, 1005.0),
        (58.0, 3.0),
    ]
    assert _codes(plan)["meter_reset"] == "warning"
    assert plan.can_apply
    # Later hours still have the old total (50); they move up by 8.
    assert plan.adjustment == 8.0
    assert _codes(plan)["shift_later"] == "info"
    assert chart(plan, existing)["after"] == [
        [datetime(2026, 12, 1, h, tzinfo=UTC).timestamp() * 1000, d]
        for h, d in ((0, 2.0), (1, 3.0), (2, 3.0))
    ]


def test_meter_without_history_and_overwrite() -> None:
    """Without an hour before, the first reading only sets the start."""
    existing = Existing(
        METER,
        rows=_rows(
            ("2026-12-01T00:00:00+00:00", 0.0, 7.0), ("2026-12-01T01:00:00+00:00", 1.0, 8.0)
        ),
        latest_start=datetime(2026, 12, 1, 1, tzinfo=UTC).timestamp(),
    )
    plan = build_plan(
        _series([("2026-12-01T00:00:00+00:00", 10.0), ("2026-12-01T01:00:00+00:00", 12.0)]),
        "state",
        existing,
        NOW,
    )
    assert [r["sum"] for r in plan.rows] == [0.0, 2.0]
    assert plan.overwritten == 2
    assert _codes(plan)["overwrite"] == "warning"
    assert plan.adjustment is None
    assert chart(plan, existing)["before"] == [
        [datetime(2026, 12, 1, 1, tzinfo=UTC).timestamp() * 1000, 1.0]
    ]


def test_consumption_per_period() -> None:
    """Consumption per row is added up; a reading time inside the hour moves to its start."""
    existing = Existing(METER, rows=_rows(("2026-11-30T23:00:00+00:00", 50.0, 1000.0)))
    plan = build_plan(
        _series(
            [
                ("2026-12-01T00:15:00+00:00", 1.0),
                ("2026-12-01T00:45:00+00:00", 2.0),
                ("2026-12-01T03:00:00+00:00", -1.0),
            ]
        ),
        "delta",
        existing,
        NOW,
    )
    assert [(r["start"].hour, r["sum"], r["state"]) for r in plan.rows] == [
        (0, 53.0, 1003.0),
        (3, 52.0, 1002.0),
    ]
    codes = _codes(plan)
    assert codes["moved_to_hour"] == "info"
    assert codes["same_hour"] == "info"
    assert codes["negative_consumption"] == "warning"
    assert codes["gaps"] == "info"


def test_consumption_new_statistic() -> None:
    """A statistic that does not exist yet starts at zero and is created."""
    plan = build_plan(
        _series([("2026-12-01T00:00:00+00:00", 2.0)], key="change"), "delta", Existing(None), NOW
    )
    assert plan.rows[0]["sum"] == 2.0 and plan.rows[0]["state"] == 2.0
    assert _codes(plan)["new_statistic"] == "warning"
    assert plan.can_apply


def test_exact_sums() -> None:
    """Exact rows are written as they are; a total below the hour before is suspicious."""
    existing = Existing(METER, rows=_rows(("2026-11-30T23:00:00+00:00", 50.0, 1000.0)))
    series = Series(
        "sensor.x",
        points=[
            Point(2, datetime(2026, 12, 1, tzinfo=UTC), {"sum": 10.0, "state": 5.0}),
            Point(3, datetime(2026, 12, 1, 1, tzinfo=UTC), {"state": 6.0}),
        ],
    )
    plan = build_plan(series, "sum", existing, NOW)
    assert plan.rows == [{"start": datetime(2026, 12, 1, tzinfo=UTC), "sum": 10.0, "state": 5.0}]
    assert _codes(plan)["sum_below_before"] == "warning"
    duplicate = Series("sensor.x", points=[series.points[0], series.points[0]])
    assert _codes(build_plan(duplicate, "sum", existing, NOW))["same_hour"] == "error"


def test_measurements() -> None:
    """Measurements: one value per hour, several are averaged."""
    meta = {"has_sum": False, "unit_of_measurement": "°C"}
    plan = build_plan(
        _series(
            [
                ("2026-12-01T00:00:00+00:00", 20.0),
                ("2026-12-01T00:30:00+00:00", 22.0),
                ("2026-12-01T05:00:00+00:00", 18.0),
            ]
        ),
        "mean",
        Existing(
            meta, rows=[{"start": datetime(2026, 12, 1, tzinfo=UTC).timestamp(), "mean": 19.0}]
        ),
        NOW,
    )
    assert plan.rows[0] == {
        "start": datetime(2026, 12, 1, tzinfo=UTC),
        "mean": 21.0,
        "min": 20.0,
        "max": 22.0,
    }
    assert plan.rows[1]["mean"] == 18.0
    after = chart(
        plan,
        Existing(
            meta, rows=[{"start": datetime(2026, 12, 1, tzinfo=UTC).timestamp(), "mean": 19.0}]
        ),
    )
    assert after["before"] == [[datetime(2026, 12, 1, tzinfo=UTC).timestamp() * 1000, 19.0]]
    assert len(after["after"]) == 2


def test_errors_block_the_import() -> None:
    """Wrong kind, wrong unit, too recent, bad lines and no rows are errors."""
    series = _series([("2026-12-03T19:00:00+00:00", 1.0)])
    series.bad_times = [7]
    series.bad_numbers = [8, 9]
    plan = build_plan(series, "mean", Existing(METER), NOW, file_unit="Wh")
    codes = _codes(plan)
    for code in ("bad_time", "bad_number", "kind_mismatch", "unit_mismatch", "too_recent"):
        assert codes[code] == "error", code
    assert not plan.can_apply
    empty = build_plan(Series("sensor.x"), "mean", Existing(None), NOW)
    assert _codes(empty)["no_rows"] == "error"
    assert chart(empty, Existing(None)) == {"before": [], "after": []}


def test_guess_kind_without_named_columns() -> None:
    """A plain value column is a reading for meters, a measurement otherwise."""
    series = _series([("2026-12-01T00:00:00+00:00", 1.0)])
    assert guess_kind(series, True) == "state"
    assert guess_kind(series, False) == "mean"
    assert guess_kind(_series([("2026-12-01T00:00:00+00:00", 1.0)], key="mean"), None) == "mean"
    assert guess_kind(_series([("2026-12-01T00:00:00+00:00", 1.0)], key="state"), None) == "state"


def test_chart_is_thinned(monkeypatch: pytest.MonkeyPatch) -> None:
    """Long imports send at most a few hundred points to the page."""
    monkeypatch.setattr(importer, "CHART_POINTS", 10)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    series = Series(
        "sensor.x",
        points=[Point(i, start + timedelta(hours=i), {"value": float(i)}) for i in range(100)],
    )
    plan = build_plan(series, "mean", Existing(None), NOW)
    assert len(chart(plan, Existing(None))["after"]) == 10
