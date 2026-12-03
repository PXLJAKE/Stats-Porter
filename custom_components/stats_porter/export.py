"""Turn long-term statistics into a CSV or XLSX file.

Everything here except the two fetch helpers is plain Python without Home
Assistant objects, so it is easy to test. The file is built in memory and
handed to the browser; nothing is written to the disk unless the export
action asks for it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import csv
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo
import io
import re
from typing import Any, Literal
from xml.sax.saxutils import escape
import zipfile

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    get_metadata,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

type Period = Literal["5minute", "hour", "day", "week", "month"]
type Layout = Literal["wide", "long"]
type FileFormat = Literal["csv", "xlsx"]

PERIODS: tuple[Period, ...] = ("5minute", "hour", "day", "week", "month")
LAYOUTS: tuple[Layout, ...] = ("wide", "long")
FORMATS: tuple[FileFormat, ...] = ("csv", "xlsx")
PRESETS = (
    "today",
    "yesterday",
    "last_7_days",
    "this_month",
    "last_month",
    "this_year",
    "last_year",
)

# A Raspberry Pi has little memory. 200 000 rows are e.g. 20 sensors with
# hourly values for more than a year; anything bigger should use days.
MAX_ROWS = 200_000

LONG_HEADERS = (
    "statistic_id",
    "name",
    "unit",
    "start",
    "end",
    "mean",
    "min",
    "max",
    "change",
    "state",
    "sum",
)
_TYPES = {"change", "max", "mean", "min", "state", "sum"}


class ExportTooLarge(ValueError):
    """The export would have more rows than a small machine should handle."""

    def __init__(self, rows: int) -> None:
        super().__init__(f"{rows} rows")
        self.rows = rows


@dataclass(slots=True)
class Statistic:
    """What the export needs to know about one statistic."""

    statistic_id: str
    name: str
    unit: str | None
    has_sum: bool


@dataclass(slots=True)
class Table:
    """A finished table: column titles and rows of plain values."""

    headers: list[str]
    rows: list[list[Any]]


def preset_range(preset: str, now: datetime) -> tuple[datetime, datetime]:
    """Return start and end of a named time range in the time zone of ``now``."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = today.replace(day=1)
    year = month.replace(month=1)
    match preset:
        case "today":
            return today, today + timedelta(days=1)
        case "yesterday":
            return today - timedelta(days=1), today
        case "last_7_days":
            return today - timedelta(days=7), today
        case "this_month":
            return month, _add_months(month, 1)
        case "last_month":
            return _add_months(month, -1), month
        case "this_year":
            return year, year.replace(year=year.year + 1)
        case "last_year":
            return year.replace(year=year.year - 1), year
    raise ValueError(f"Unknown preset {preset}")


def _add_months(day: datetime, months: int) -> datetime:
    """Move the first day of a month by whole months.

    ``replace`` keeps the zoneinfo time zone, which picks the right summer or
    winter offset for the new date by itself.
    """
    index = day.year * 12 + day.month - 1 + months
    return day.replace(year=index // 12, month=index % 12 + 1, day=1)


def statistics_from_metadata(
    statistic_ids: Sequence[str],
    metadata: Mapping[str, tuple[int, Mapping[str, Any]]],
    names: Mapping[str, str] | None = None,
) -> list[Statistic]:
    """Keep the chosen order and skip ids the database does not know.

    Statistics of entities have no name of their own in the database; their
    name is the entity's current name (``names``), which wins.
    """
    result = []
    for statistic_id in statistic_ids:
        if statistic_id not in metadata:
            continue
        meta = metadata[statistic_id][1]
        result.append(
            Statistic(
                statistic_id=statistic_id,
                name=(names or {}).get(statistic_id) or meta.get("name") or statistic_id,
                unit=meta.get("unit_of_measurement"),
                has_sum=bool(meta.get("has_sum")),
            )
        )
    return result


def build_table(
    statistics: Sequence[Statistic],
    data: Mapping[str, Sequence[Mapping[str, Any]]],
    layout: Layout,
    time_zone: tzinfo,
) -> Table:
    """Build the table.

    ``wide``: one row per point in time, one column per statistic. Meters
    (energy, gas, water ...) show the consumption in that period, everything
    else the average. Easy to chart in Excel.

    ``long``: one row per statistic and point in time with all values. This is
    the exact copy that Stats Porter can import again.
    """
    if layout == "long":
        return _long_table(statistics, data, time_zone)
    return _wide_table(statistics, data, time_zone)


_LONG_VALUES = ("mean", "min", "max", "change", "state", "sum")


def _clean(value: Any) -> Any:
    """Drop float noise such as 172.7999999999738 (sums are added up in floats)."""
    return round(value, 9) if isinstance(value, float) else value


def _local(timestamp: float, time_zone: tzinfo) -> datetime:
    return datetime.fromtimestamp(timestamp, UTC).astimezone(time_zone)


def _long_table(
    statistics: Sequence[Statistic],
    data: Mapping[str, Sequence[Mapping[str, Any]]],
    time_zone: tzinfo,
) -> Table:
    rows: list[list[Any]] = []
    for stat in statistics:
        for row in data.get(stat.statistic_id, ()):
            values = [_clean(row.get(key)) for key in _LONG_VALUES]
            rows.append(
                [
                    stat.statistic_id,
                    stat.name,
                    stat.unit or "",
                    _local(row["start"], time_zone),
                    _local(row["end"], time_zone),
                    *values,
                ]
            )
            if len(rows) > MAX_ROWS:
                raise ExportTooLarge(_count_long(data))
    return Table(list(LONG_HEADERS), rows)


def _count_long(data: Mapping[str, Sequence[Any]]) -> int:
    return sum(len(rows) for rows in data.values())


def column_title(stat: Statistic) -> str:
    """Column title in the wide layout, e.g. ``Pellets (kg)``."""
    return f"{stat.name} ({stat.unit})" if stat.unit else stat.name


def _wide_table(
    statistics: Sequence[Statistic],
    data: Mapping[str, Sequence[Mapping[str, Any]]],
    time_zone: tzinfo,
) -> Table:
    by_start: dict[float, list[Any]] = {}
    ends: dict[float, float] = {}
    for index, stat in enumerate(statistics):
        key = "change" if stat.has_sum else "mean"
        for row in data.get(stat.statistic_id, ()):
            start = row["start"]
            line = by_start.get(start)
            if line is None:
                if len(by_start) >= MAX_ROWS:
                    raise ExportTooLarge(len(by_start) + 1)
                line = by_start[start] = [None] * len(statistics)
                ends[start] = row["end"]
            line[index] = _clean(row.get(key))
    headers = ["start", "end", *(column_title(stat) for stat in statistics)]
    rows = [
        [_local(start, time_zone), _local(ends[start], time_zone), *by_start[start]]
        for start in sorted(by_start)
    ]
    return Table(headers, rows)


def _number(value: float, decimal: str) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    if text in ("-0", ""):
        text = "0"
    return text.replace(".", decimal) if decimal != "." else text


def to_csv(table: Table, *, delimiter: str = ";", decimal: str = ",", exact: bool) -> bytes:
    """Write the table as CSV.

    The byte order mark makes Excel read umlauts right. ``exact`` writes times
    as ISO 8601 with the UTC offset, so the hour that exists twice when the
    clocks go back stays unambiguous; otherwise times look like
    ``2026-11-30 14:00``, which every spreadsheet understands.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
    writer.writerow(table.headers)
    for row in table.rows:
        writer.writerow([_csv_cell(cell, decimal, exact) for cell in row])
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def _csv_cell(cell: Any, decimal: str, exact: bool) -> str:
    if cell is None:
        return ""
    if isinstance(cell, datetime):
        return cell.isoformat() if exact else cell.strftime("%Y-%m-%d %H:%M")
    if isinstance(cell, bool):
        return str(cell)
    if isinstance(cell, int | float):
        return _number(float(cell), decimal)
    return str(cell)


# --- XLSX -----------------------------------------------------------------
# A spreadsheet is a ZIP file with a few XML files. Writing them directly
# keeps Stats Porter free of extra packages (openpyxl alone is ~4 MB and
# slow on a Pi).

_EXCEL_EPOCH = datetime(1899, 12, 30)
_INVALID_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _column_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def _xlsx_cell(ref: str, cell: Any) -> str:
    if cell is None:
        return ""
    if isinstance(cell, datetime):
        serial = (cell.replace(tzinfo=None) - _EXCEL_EPOCH) / timedelta(days=1)
        return f'<c r="{ref}" s="1"><v>{serial:.10f}</v></c>'
    if isinstance(cell, int | float) and not isinstance(cell, bool):
        return f'<c r="{ref}"><v>{float(cell)!r}</v></c>'
    text = escape(_INVALID_XML.sub("", str(cell)))
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'


def _sheet_xml(table: Table) -> Iterable[str]:
    yield (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
        'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
        '<cols><col min="1" max="64" width="18" customWidth="1"/></cols><sheetData>'
    )
    letters = [_column_letter(i) for i in range(len(table.headers))]
    for number, row in enumerate([table.headers, *table.rows], start=1):
        cells = "".join(_xlsx_cell(f"{letters[i]}{number}", cell) for i, cell in enumerate(row))
        yield f'<row r="{number}">{cells}</row>'
    yield "</sheetData></worksheet>"


_SHEET_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
_PKG = "http://schemas.openxmlformats.org/package/2006"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'

_CONTENT_TYPES = (
    f'{_XML_HEAD}<Types xmlns="{_PKG}/content-types">'
    '<Default Extension="rels" '
    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    f'<Override PartName="/xl/workbook.xml" ContentType="{_SHEET_TYPE}.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" '
    f'ContentType="{_SHEET_TYPE}.worksheet+xml"/>'
    f'<Override PartName="/xl/styles.xml" ContentType="{_SHEET_TYPE}.styles+xml"/>'
    "</Types>"
)
_ROOT_RELS = (
    f'{_XML_HEAD}<Relationships xmlns="{_PKG}/relationships">'
    f'<Relationship Id="rId1" Type="{_REL}/officeDocument" Target="xl/workbook.xml"/>'
    "</Relationships>"
)
_WORKBOOK_RELS = (
    f'{_XML_HEAD}<Relationships xmlns="{_PKG}/relationships">'
    f'<Relationship Id="rId1" Type="{_REL}/worksheet" Target="worksheets/sheet1.xml"/>'
    f'<Relationship Id="rId2" Type="{_REL}/styles" Target="styles.xml"/>'
    "</Relationships>"
)
_STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-mm-dd hh:mm"/></numFmts>'
    '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
    '<fills count="2"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill></fills>'
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
    "</cellXfs>"
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    "</styleSheet>"
)


def to_xlsx(table: Table, sheet_name: str = "Statistics") -> bytes:
    """Write the table as an Excel workbook with one sheet.

    Times are real Excel dates in local time, so charts and filters work.
    """
    sheet = escape(re.sub(r"[\[\]:*?/\\]", "", sheet_name)[:31] or "Statistics")
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        f'xmlns:r="{_REL}">'
        f'<sheets><sheet name="{sheet}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _CONTENT_TYPES)
        archive.writestr("_rels/.rels", _ROOT_RELS)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", _WORKBOOK_RELS)
        archive.writestr("xl/styles.xml", _STYLES)
        with archive.open("xl/worksheets/sheet1.xml", "w") as handle:
            for part in _sheet_xml(table):
                handle.write(part.encode("utf-8"))
    return buffer.getvalue()


@dataclass(slots=True)
class ExportRequest:
    """Everything that describes one export."""

    statistic_ids: list[str]
    start: datetime
    end: datetime
    period: Period
    layout: Layout
    file_format: FileFormat
    delimiter: str = ";"
    decimal: str = ","


@dataclass(slots=True)
class ExportFile:
    """The finished file."""

    filename: str
    content_type: str
    body: bytes
    rows: int


def entity_names(hass: HomeAssistant, statistic_ids: Iterable[str]) -> dict[str, str]:
    """The names Home Assistant shows for the entities behind the statistics."""
    return {
        statistic_id: state.name
        for statistic_id in statistic_ids
        if (state := hass.states.get(statistic_id)) is not None
    }


def _fetch_and_build(
    hass: HomeAssistant, request: ExportRequest, names: Mapping[str, str]
) -> Table:
    """Read the database and build the table (runs in the recorder's thread pool)."""
    metadata = get_metadata(hass, statistic_ids=set(request.statistic_ids))
    statistics = statistics_from_metadata(request.statistic_ids, metadata, names)
    end = dt_util.as_utc(request.end).timestamp()
    data = statistics_during_period(
        hass,
        dt_util.as_utc(request.start),
        dt_util.as_utc(request.end),
        {stat.statistic_id for stat in statistics},
        request.period,
        None,
        _TYPES,  # type: ignore[arg-type]
    )
    # For days, weeks and months the database also returns the period that
    # starts exactly at the end. It is not part of the chosen range.
    data = {key: [row for row in rows if row["start"] < end] for key, rows in data.items()}
    return build_table(statistics, data, request.layout, dt_util.get_default_time_zone())


def file_name(request: ExportRequest) -> str:
    """A readable name such as ``statistics_2026-11-01_2026-12-01_hour.csv``."""
    start = dt_util.as_local(request.start).strftime("%Y-%m-%d")
    end = dt_util.as_local(request.end).strftime("%Y-%m-%d")
    return f"statistics_{start}_{end}_{request.period}.{request.file_format}"


def _render(request: ExportRequest, table: Table) -> ExportFile:
    if request.file_format == "xlsx":
        body = to_xlsx(table)
        content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        body = to_csv(
            table,
            delimiter=request.delimiter,
            decimal=request.decimal,
            exact=request.layout == "long",
        )
        content_type = "text/csv; charset=utf-8"
    return ExportFile(file_name(request), content_type, body, len(table.rows))


async def async_table(hass: HomeAssistant, request: ExportRequest) -> Table:
    """Read the statistics without blocking Home Assistant."""
    names = entity_names(hass, request.statistic_ids)
    return await get_instance(hass).async_add_executor_job(_fetch_and_build, hass, request, names)


async def async_export(hass: HomeAssistant, request: ExportRequest) -> ExportFile:
    """Read the statistics and build the file without blocking Home Assistant."""

    names = entity_names(hass, request.statistic_ids)

    def _job() -> ExportFile:
        return _render(request, _fetch_and_build(hass, request, names))

    return await get_instance(hass).async_add_executor_job(_job)
