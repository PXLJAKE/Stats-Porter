"""Read a CSV or Excel file and plan an import of long-term statistics.

Everything in this module is plain Python without Home Assistant objects, so
every rule can be tested on its own. Home Assistant only comes in when the
plan is written (see ``import_api.py``).

The words used throughout:

- *meter* (``has_sum``): something that counts up, such as kWh, m³ or kg of
  pellets. Home Assistant stores a running total ("sum") per hour. The energy
  dashboard shows the difference between two hours.
- *measurement*: a temperature, a power, a humidity. Home Assistant stores
  mean, minimum and maximum per hour.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import csv
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, tzinfo
import io
from itertools import pairwise
import math
import re
from typing import Any, Literal
from xml.etree import ElementTree
import zipfile

type Kind = Literal["mean", "state", "delta", "sum"]
KINDS: tuple[Kind, ...] = ("mean", "state", "delta", "sum")

HOUR = timedelta(hours=1)
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_IMPORT_ROWS = 200_000
CHART_POINTS = 400
# The current and the previous hour are still being written by Home Assistant
# itself. Changing them would be overwritten or cause a jump.
RECENT_LIMIT = timedelta(hours=2)

TIME_HEADERS = (
    "start",
    "time",
    "zeit",
    "datum",
    "date",
    "timestamp",
    "zeitpunkt",
    "last_changed",
    "datetime",
    "uhrzeit",
)


class ImportFileError(ValueError):
    """The file cannot be read at all. ``code`` names the reason."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# --- reading files -----------------------------------------------------------


@dataclass(slots=True)
class RawTable:
    """The file as a table: column titles and rows of cells."""

    headers: list[str]
    rows: list[list[Any]]


def read_file(data: bytes) -> RawTable:
    """Read CSV, TSV or XLSX (detected by the content, not the file name)."""
    if len(data) > MAX_FILE_BYTES:
        raise ImportFileError("too_big")
    if not data.strip():
        raise ImportFileError("empty")
    table = _read_xlsx(data) if data[:2] == b"PK" else _read_csv(data)
    table.rows = [row for row in table.rows if any(_filled(cell) for cell in row)]
    if not table.headers or not table.rows:
        raise ImportFileError("empty")
    if len(table.rows) > MAX_IMPORT_ROWS:
        raise ImportFileError("too_many_rows")
    return table


def _filled(cell: Any) -> bool:
    return cell is not None and str(cell).strip() != ""


def _read_csv(data: bytes) -> RawTable:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - cp1252 decodes almost anything
        raise ImportFileError("unreadable")
    if "\x00" in text:
        raise ImportFileError("unreadable")
    first_line = text.split("\n", 1)[0]
    delimiter = max((";", "\t", ","), key=first_line.count)
    if first_line.count(delimiter) == 0:
        raise ImportFileError("one_column")
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    headers = [cell.strip() for cell in rows[0]]
    return RawTable(headers, [[cell.strip() for cell in row] for row in rows[1:]])


_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_BUILTIN_DATE_FORMATS = {*range(14, 23), *range(45, 48)}


def _read_xlsx(data: bytes) -> RawTable:
    """Read the first sheet of a workbook with the standard library only."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        names = set(archive.namelist())
        shared = _shared_strings(archive) if "xl/sharedStrings.xml" in names else []
        date_styles = _date_styles(archive) if "xl/styles.xml" in names else set()
        sheet_path = _first_sheet(archive)
        root = ElementTree.fromstring(archive.read(sheet_path))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as err:
        raise ImportFileError("unreadable") from err

    rows: list[list[Any]] = []
    for row in root.iterfind(".//m:sheetData/m:row", _NS):
        values: dict[int, Any] = {}
        for cell in row.iterfind("m:c", _NS):
            column = _column_index(cell.get("r", ""))
            if column is None:
                column = len(values)
            values[column] = _xlsx_value(cell, shared, date_styles)
        width = max(values, default=-1) + 1
        rows.append([values.get(i) for i in range(width)])
    if not rows:
        raise ImportFileError("empty")
    headers = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    body = [row + [None] * (len(headers) - len(row)) for row in rows[1:]]
    return RawTable(headers, body)


def _first_sheet(archive: zipfile.ZipFile) -> str:
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    sheet = workbook.find(".//m:sheets/m:sheet", _NS)
    rel_id = sheet.get(_REL_NS) if sheet is not None else None
    rels = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    for rel in rels:
        if rel.get("Id") == rel_id:
            target = rel.get("Target", "").lstrip("/")
            return target if target.startswith("xl/") else f"xl/{target}"
    return "xl/worksheets/sheet1.xml"


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in item.iterfind(".//m:t", _NS)) for item in root]


def _date_styles(archive: zipfile.ZipFile) -> set[int]:
    """Indexes of cell styles that show a date."""
    root = ElementTree.fromstring(archive.read("xl/styles.xml"))
    custom = {
        int(fmt.get("numFmtId", "0"))
        for fmt in root.iterfind(".//m:numFmts/m:numFmt", _NS)
        if re.search(r"[dmyhs]", re.sub(r'"[^"]*"|\[[^\]]*\]', "", fmt.get("formatCode", "")))
    }
    result = set()
    cell_xfs = root.find("m:cellXfs", _NS)
    if cell_xfs is not None:
        for index, xf in enumerate(cell_xfs.iterfind("m:xf", _NS)):
            fmt = int(xf.get("numFmtId", "0"))
            if fmt in _BUILTIN_DATE_FORMATS or fmt in custom:
                result.add(index)
    return result


def _column_index(ref: str) -> int | None:
    letters = re.match(r"[A-Z]+", ref)
    if not letters:
        return None
    index = 0
    for char in letters.group():
        index = index * 26 + ord(char) - 64
    return index - 1


_EXCEL_EPOCH = datetime(1899, 12, 30)


def _xlsx_value(cell: ElementTree.Element, shared: list[str], date_styles: set[int]) -> Any:
    kind = cell.get("t")
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iterfind(".//m:t", _NS))
    value = cell.findtext("m:v", default=None, namespaces=_NS)
    if value is None:
        return None
    if kind == "s":
        return shared[int(value)]
    if kind in ("str", "e"):
        return value
    if kind == "b":
        return value == "1"
    number = float(value)
    if int(cell.get("s", "0")) in date_styles:
        # Excel dates are days since 1899-12-30. Rounding to whole seconds
        # removes the floating point dust Excel leaves behind.
        return _EXCEL_EPOCH + timedelta(seconds=round(number * 86400))
    return number


# --- understanding cells -----------------------------------------------------

_TIME_FORMATS = (
    "%d.%m.%Y %H:%M:%S",
    "%d.%m.%Y %H:%M",
    "%d.%m.%Y",
    "%d.%m.%y %H:%M",
    "%d.%m.%y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%Y/%m/%d %H:%M",
)


def parse_time(value: Any, time_zone: tzinfo) -> datetime | None:
    """Read a point in time. Times without a zone are local Home Assistant time."""
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, date):
        moment = datetime(value.year, value.month, value.day)
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        moment = _iso(text)
        if moment is None:
            for fmt in _TIME_FORMATS:
                try:
                    moment = datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
        if moment is None:
            return None
    else:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=time_zone)
    return moment


def _iso(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


_NUMBER = re.compile(r"^[+-]?[\d.,']+$")


def parse_number(value: Any) -> float | None:
    """Read a number written the German or the English way.

    ``1,5`` and ``1.5`` are both one and a half. With both marks, the last one
    is the decimal mark: ``1.234,5`` and ``1,234.5`` are the same.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value) if math.isfinite(value) else None
    if not isinstance(value, str):
        return None
    text = value.strip().replace(" ", "").replace("\N{NO-BREAK SPACE}", "").replace("'", "")
    if not text or not _NUMBER.match(text):
        return None
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".") if text.count(",") == 1 else text.replace(",", "")
    elif text.count(".") > 1:
        text = text.replace(".", "")
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


# --- what the file contains --------------------------------------------------


@dataclass(slots=True)
class Layout:
    """How the columns of the file are used."""

    mode: Literal["multi", "single"]
    time_column: int
    # multi: column index per field name; single: candidate value columns
    columns: dict[str, int] = field(default_factory=dict)
    value_columns: list[int] = field(default_factory=list)


def detect_layout(table: RawTable) -> Layout:
    """Recognise the file.

    *multi*: a column ``statistic_id`` says where each row belongs (the
    "one row per value" export of Stats Porter, or the format of the
    import_statistics integration). *single*: a time column and one or more
    value columns; you choose which statistic they go into.
    """
    lower = [header.strip().lower() for header in table.headers]
    time_column = next((lower.index(name) for name in TIME_HEADERS if name in lower), None)
    if "statistic_id" in lower:
        if time_column is None:
            raise ImportFileError("no_time_column")
        columns = {name: lower.index(name) for name in lower if name}
        if "delta" in columns and "change" not in columns:
            columns["change"] = columns["delta"]
        return Layout("multi", time_column, columns=columns)

    if time_column is None:
        time_column = 0
    sample = table.rows[:50]
    value_columns = [
        index
        for index in range(len(table.headers))
        if index != time_column
        and any(parse_number(row[index]) is not None for row in sample if index < len(row))
    ]
    if not value_columns:
        raise ImportFileError("no_value_column")
    return Layout("single", time_column, value_columns=value_columns)


@dataclass(slots=True)
class Point:
    """One row of the file that belongs to one statistic."""

    line: int
    start: datetime
    values: dict[str, float]


@dataclass(slots=True)
class Series:
    """All rows for one statistic, as found in the file."""

    statistic_id: str
    name: str | None = None
    unit: str | None = None
    points: list[Point] = field(default_factory=list)
    bad_times: list[int] = field(default_factory=list)
    bad_numbers: list[int] = field(default_factory=list)


_VALUE_FIELDS = ("mean", "min", "max", "state", "sum", "change")


def series_from_table(
    table: RawTable,
    layout: Layout,
    time_zone: tzinfo,
    *,
    target: str | None = None,
    value_column: int | None = None,
) -> list[Series]:
    """Split the file into one series per statistic.

    Line numbers count like a spreadsheet: the title row is line 1.
    """
    result: dict[str, Series] = {}
    if layout.mode == "single":
        if not target:
            return []
        column = value_column if value_column is not None else layout.value_columns[0]
        series = result[target] = Series(target)
        for number, row in enumerate(table.rows, start=2):
            moment = parse_time(_cell(row, layout.time_column), time_zone)
            raw = _cell(row, column)
            value = parse_number(raw)
            if moment is None:
                series.bad_times.append(number)
            elif value is None:
                if _filled(raw):
                    series.bad_numbers.append(number)
            else:
                series.points.append(Point(number, moment, {"value": value}))
        return list(result.values())

    columns = layout.columns
    for number, row in enumerate(table.rows, start=2):
        statistic_id = str(_cell(row, columns["statistic_id"]) or "").strip()
        if not statistic_id:
            continue
        series = result.get(statistic_id)
        if series is None:
            series = result[statistic_id] = Series(statistic_id)
            if "name" in columns:
                series.name = str(_cell(row, columns["name"]) or "").strip() or None
            if "unit" in columns:
                series.unit = str(_cell(row, columns["unit"]) or "").strip() or None
        moment = parse_time(_cell(row, layout.time_column), time_zone)
        if moment is None:
            series.bad_times.append(number)
            continue
        values: dict[str, float] = {}
        bad = False
        for name in _VALUE_FIELDS:
            if name not in columns:
                continue
            raw = _cell(row, columns[name])
            if not _filled(raw):
                continue
            number_value = parse_number(raw)
            if number_value is None:
                bad = True
            else:
                values[name] = number_value
        if bad:
            series.bad_numbers.append(number)
        elif values:
            series.points.append(Point(number, moment, values))
    return list(result.values())


def _cell(row: Sequence[Any], index: int) -> Any:
    return row[index] if index < len(row) else None


def guess_kind(series: Series, existing_has_sum: bool | None) -> Kind:
    """Pick the most likely meaning of the values."""
    fields = {name for point in series.points for name in point.values}
    if "sum" in fields:
        return "sum"
    if "change" in fields:
        return "delta"
    if "state" in fields:
        return "state"
    if fields & {"mean", "min", "max"}:
        return "mean"
    return "state" if existing_has_sum else "mean"


# --- the plan ----------------------------------------------------------------


@dataclass(slots=True)
class Existing:
    """What the database already has for one statistic."""

    metadata: Mapping[str, Any] | None
    # Hourly rows around the import, oldest first: start (UTC timestamp),
    # sum, state, mean, min, max.
    rows: list[Mapping[str, Any]] = field(default_factory=list)
    # Start of the newest hourly row of this statistic (UTC timestamp).
    latest_start: float | None = None


@dataclass(slots=True)
class Issue:
    """Something the person should know before importing."""

    code: str
    level: Literal["error", "warning", "info"]
    params: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """For the page."""
        return {"code": self.code, "level": self.level, "params": self.params}


@dataclass(slots=True)
class Plan:
    """Exactly what an import would write, and why."""

    statistic_id: str
    kind: Kind
    has_sum: bool
    rows: list[dict[str, Any]]
    issues: list[Issue]
    first: datetime | None = None
    last: datetime | None = None
    overwritten: int = 0
    name: str | None = None
    unit: str | None = None
    # Shift every later sum by this much so the energy dashboard shows no
    # spike or dip right after the imported hours.
    adjustment: float | None = None

    @property
    def can_apply(self) -> bool:
        """Only plans without errors may be written."""
        return bool(self.rows) and not any(issue.level == "error" for issue in self.issues)


def _lines(lines: Sequence[int]) -> dict[str, Any]:
    return {"count": len(lines), "lines": list(lines[:5])}


def _to_hours(
    points: Sequence[Point], kind: Kind, issues: list[Issue]
) -> list[tuple[datetime, dict[str, float]]]:
    """Put every value on a full hour.

    Values that are not on a full hour (a pellet reading at 07:23) move to the
    start of their hour. Several values in the same hour are combined: counts
    per period are added, meter readings keep the last one, measurements are
    averaged.
    """
    hours: dict[datetime, list[Point]] = {}
    moved = 0
    for point in sorted(points, key=lambda p: p.start):
        utc = point.start.astimezone(UTC)
        hour = utc.replace(minute=0, second=0, microsecond=0)
        if hour != utc:
            moved += 1
        hours.setdefault(hour, []).append(point)
    if moved:
        issues.append(Issue("moved_to_hour", "info", {"count": moved}))

    result = []
    merged = 0
    for hour, group in hours.items():
        if len(group) > 1:
            merged += len(group) - 1
        result.append((hour, _combine(group, kind)))
    if merged:
        level: Literal["error", "warning", "info"] = "error" if kind == "sum" else "info"
        issues.append(
            Issue("same_hour", level, {"count": merged, "lines": [p.line for p in _dupes(hours)]})
        )
    return result


def _dupes(hours: Mapping[datetime, list[Point]]) -> list[Point]:
    return [p for group in hours.values() if len(group) > 1 for p in group][:5]


def _combine(group: Sequence[Point], kind: Kind) -> dict[str, float]:
    if len(group) == 1:
        return dict(group[0].values)
    if kind == "delta":
        keys = {key for p in group for key in p.values}
        return {key: sum(p.values.get(key, 0.0) for p in group) for key in keys}
    if kind == "mean":
        values = [_mean_of(p.values) for p in group]
        return {
            "mean": sum(values) / len(values),
            "min": min(p.values.get("min", _mean_of(p.values)) for p in group),
            "max": max(p.values.get("max", _mean_of(p.values)) for p in group),
        }
    return dict(group[-1].values)


def _mean_of(values: Mapping[str, float]) -> float:
    for key in ("mean", "value", "state", "max", "min"):
        if key in values:
            return values[key]
    return next(iter(values.values()))


def _value(values: Mapping[str, float], *keys: str) -> float | None:
    for key in keys:
        if key in values:
            return values[key]
    return None


def build_plan(
    series: Series,
    kind: Kind,
    existing: Existing,
    now: datetime,
    *,
    file_unit: str | None = None,
) -> Plan:
    """Check the rows and work out exactly what would be written."""
    issues: list[Issue] = []
    meta = existing.metadata
    has_sum = kind != "mean"
    if series.bad_times:
        issues.append(Issue("bad_time", "error", _lines(series.bad_times)))
    if series.bad_numbers:
        issues.append(Issue("bad_number", "error", _lines(series.bad_numbers)))

    if meta is None:
        issues.append(Issue("new_statistic", "warning", {}))
    else:
        if bool(meta.get("has_sum")) != has_sum:
            issues.append(Issue("kind_mismatch", "error", {"meter": bool(meta.get("has_sum"))}))
        unit = file_unit or series.unit
        known = meta.get("unit_of_measurement")
        if unit and known is not None and unit != known:
            issues.append(Issue("unit_mismatch", "error", {"file": unit, "statistic": known}))

    hours = _to_hours(series.points, kind, issues)
    if not hours:
        issues.append(Issue("no_rows", "error", {}))
        return Plan(series.statistic_id, kind, has_sum, [], issues, name=series.name)

    first, last = hours[0][0], hours[-1][0]
    if last + HOUR > now - RECENT_LIMIT + HOUR:
        issues.append(Issue("too_recent", "error", {"hours": int(RECENT_LIMIT / HOUR)}))

    old = {row["start"]: row for row in existing.rows}
    before = [row for row in existing.rows if row["start"] < first.timestamp()]
    base = before[-1] if before else None

    if kind == "mean":
        rows = [_mean_row(hour, values) for hour, values in hours]
    else:
        rows = _meter_rows(hours, kind, base, issues)

    overwritten = sum(1 for row in rows if row["start"].timestamp() in old)
    if overwritten:
        issues.append(Issue("overwrite", "warning", {"count": overwritten}))
    missing = int((last - first) / HOUR) + 1 - len(rows)
    if missing > 0:
        issues.append(Issue("gaps", "info", {"count": missing}))

    adjustment = None
    if has_sum and existing.latest_start is not None and existing.latest_start > last.timestamp():
        at_last = [row for row in existing.rows if row["start"] <= last.timestamp()]
        old_sum = at_last[-1].get("sum") if at_last else None
        new_sum = rows[-1]["sum"]
        if old_sum is not None and not math.isclose(new_sum, old_sum, abs_tol=1e-9):
            adjustment = new_sum - old_sum
            issues.append(Issue("shift_later", "info", {"amount": round(adjustment, 6)}))

    return Plan(
        series.statistic_id,
        kind,
        has_sum,
        rows,
        issues,
        first=first,
        last=last,
        overwritten=overwritten,
        name=series.name,
        unit=file_unit or series.unit,
        adjustment=adjustment,
    )


def _mean_row(hour: datetime, values: Mapping[str, float]) -> dict[str, Any]:
    mean = _mean_of(values)
    return {
        "start": hour,
        "mean": mean,
        "min": values.get("min", mean),
        "max": values.get("max", mean),
    }


def _meter_rows(
    hours: Sequence[tuple[datetime, Mapping[str, float]]],
    kind: Kind,
    base: Mapping[str, Any] | None,
    issues: list[Issue],
) -> list[dict[str, Any]]:
    """Work out the running total for meters.

    Home Assistant keeps a running total ("sum") that only grows. The energy
    dashboard shows the difference between two hours, so the total has to
    continue exactly where the hour before the import ended.
    """
    base_sum = base.get("sum") if base else None
    base_state = base.get("state") if base else None
    rows: list[dict[str, Any]] = []

    if kind == "sum":
        for hour, values in hours:
            row: dict[str, Any] = {"start": hour, "sum": values["sum"]} if "sum" in values else {}
            if not row:
                continue
            if "state" in values:
                row["state"] = values["state"]
            rows.append(row)
        if base_sum is not None and rows and rows[0]["sum"] < base_sum - 1e-9:
            issues.append(Issue("sum_below_before", "warning", {}))
        return rows

    total = base_sum or 0.0
    resets: list[int] = []
    if kind == "delta":
        state = base_state
        for hour, values in hours:
            delta = _value(values, "change", "value", "state") or 0.0
            if delta < 0:
                resets.append(len(rows))
            total += delta
            state = (state + delta) if state is not None else None
            rows.append(
                {"start": hour, "sum": total, "state": state if state is not None else total}
            )
        if resets:
            issues.append(Issue("negative_consumption", "warning", {"count": len(resets)}))
        return rows

    # kind == "state": meter readings
    previous = base_state
    for hour, values in hours:
        reading = _value(values, "state", "value", "sum")
        if reading is None:
            continue
        if previous is None:
            delta = 0.0
        elif reading >= previous:
            delta = reading - previous
        else:
            # The meter started again from zero (new meter, battery change).
            delta = reading
            resets.append(len(rows))
        total += delta
        previous = reading
        rows.append({"start": hour, "sum": total, "state": reading})
    if resets:
        issues.append(Issue("meter_reset", "warning", {"count": len(resets)}))
    return rows


# --- chart ------------------------------------------------------------------


def chart(plan: Plan, existing: Existing) -> dict[str, list[list[float | None]]]:
    """Before and after, as [timestamp in ms, value] pairs.

    Meters show the consumption per hour (that is what the energy dashboard
    shows), measurements the mean. Long ranges are thinned out.
    """
    if not plan.rows or plan.first is None or plan.last is None:
        return {"before": [], "after": []}
    start, end = plan.first.timestamp() - 3600, plan.last.timestamp()
    old_rows = [row for row in existing.rows if start <= row["start"] <= end]
    new_rows = [{**row, "start": row["start"].timestamp()} for row in plan.rows]
    if plan.has_sum:
        before = _consumption(old_rows)
        previous = [r for r in existing.rows if r["start"] < plan.first.timestamp()]
        after = _consumption(previous[-1:] + new_rows)
    else:
        before = [[row["start"] * 1000, row.get("mean")] for row in old_rows]
        after = [[row["start"] * 1000, row.get("mean")] for row in new_rows]
    first_ms = plan.first.timestamp() * 1000
    before = [point for point in before if point[0] >= first_ms]
    after = [point for point in after if point[0] >= first_ms]
    return {"before": _thin(before), "after": _thin(after)}


def _consumption(rows: Sequence[Mapping[str, Any]]) -> list[list[float | None]]:
    result: list[list[float | None]] = []
    for previous, row in pairwise(rows):
        if row.get("sum") is None or previous.get("sum") is None:
            continue
        result.append([row["start"] * 1000, row["sum"] - previous["sum"]])
    return result


def _thin(points: list[list[float | None]]) -> list[list[float | None]]:
    if len(points) <= CHART_POINTS:
        return points
    step = math.ceil(len(points) / CHART_POINTS)
    return points[::step]


def statistic_rows(plan: Plan) -> Iterable[dict[str, Any]]:
    """The rows in the shape Home Assistant expects."""
    return [dict(row) for row in plan.rows]
