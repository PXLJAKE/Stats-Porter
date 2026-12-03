"""Correct single hours: replace a value, fill a gap, delete a time range.

Every change goes the same way as an import: the hours that change are saved
into a backup first (so "Undo" in the list of backups works), then written.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import get_metadata, statistics_during_period
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util
import voluptuous as vol

from . import import_api
from .const import DOMAIN
from .websocket_api import _aware

HOUR = timedelta(hours=1)
MAX_HOURS = 31 * 24
ACTIONS = ("replace", "fill", "delete")
_KEYS = {"sum", "state", "mean", "min", "max"}


class FixError(Exception):
    """A correction that can not be done, with a code for the page."""

    def __init__(self, code: str) -> None:
        """Remember the code."""
        super().__init__(code)
        self.code = code


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_hours)
    websocket_api.async_register_command(hass, ws_fix)


def _hour(value: datetime) -> datetime:
    return _aware(value).astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def _iso(timestamp: float) -> str:
    return dt_util.as_local(datetime.fromtimestamp(timestamp, UTC)).isoformat()


def _read(
    hass: HomeAssistant, statistic_id: str, start: datetime, end: datetime
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Metadata and hourly rows in [start, end) (recorder thread pool)."""
    found = get_metadata(hass, statistic_ids={statistic_id}).get(statistic_id)
    if found is None:
        raise FixError("unknown_statistic")
    rows = statistics_during_period(hass, start, end, {statistic_id}, "hour", None, _KEYS).get(
        statistic_id, []
    )
    return dict(found[1]), [dict(row) for row in rows]


def _hours(hass: HomeAssistant, statistic_id: str, start: datetime, end: datetime) -> dict:
    """Every hour in the range, with a marker for missing hours."""
    meta, rows = _read(hass, statistic_id, start - HOUR, end)
    by_start = {row["start"]: row for row in rows}
    previous = by_start.pop((start - HOUR).timestamp(), None)
    result = []
    moment = start
    while moment < end:
        row = by_start.get(moment.timestamp())
        item: dict[str, Any] = {"start": _iso(moment.timestamp()), "missing": row is None}
        if row is not None:
            item |= {key: row.get(key) for key in _KEYS}
            if meta.get("has_sum") and previous is not None and row.get("sum") is not None:
                item["change"] = row["sum"] - (previous.get("sum") or 0.0)
            previous = row
        else:
            previous = None
        result.append(item)
        moment += HOUR
    return {
        "statistic_id": statistic_id,
        "name": meta.get("name"),
        "unit": meta.get("unit_of_measurement"),
        "has_sum": bool(meta.get("has_sum")),
        "hours": result,
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/fix/hours",
        vol.Required("statistic_id"): str,
        vol.Required("start"): cv.datetime,
        vol.Required("end"): cv.datetime,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_hours(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """The hours of a statistic in a range, for the table on the page."""
    start, end = _hour(msg["start"]), _hour(msg["end"])
    if not start < end <= start + MAX_HOURS * HOUR:
        connection.send_error(msg["id"], "invalid_range", "Choose at most 31 days")
        return
    try:
        result = await get_instance(hass).async_add_executor_job(
            _hours, hass, msg["statistic_id"], start, end
        )
    except FixError as err:
        connection.send_error(msg["id"], err.code, err.code)
        return
    connection.send_result(msg["id"], result)


# --- planning ------------------------------------------------------------------


def _plan(hass: HomeAssistant, msg: dict[str, Any]) -> dict[str, Any]:
    """Work out what a correction writes (recorder thread pool)."""
    statistic_id = msg["statistic_id"]
    action = msg["action"]
    start = _hour(msg["start"])
    end = _hour(msg["end"]) if msg.get("end") else start + HOUR
    if not start < end <= start + MAX_HOURS * HOUR:
        raise FixError("invalid_range")
    if action == "delete":
        meta, rows = _read(hass, statistic_id, start, end)
        if not rows:
            raise FixError("nothing_to_do")
        return {
            "metadata": meta,
            "first": start,
            "last": end - HOUR,
            "rows": [],
            "removed": len(rows),
        }
    if action == "replace":
        return _plan_replace(hass, statistic_id, start, msg.get("value"))
    return _plan_fill(hass, statistic_id, start, end)


def _plan_replace(
    hass: HomeAssistant, statistic_id: str, hour: datetime, value: float | None
) -> dict[str, Any]:
    if value is None:
        raise FixError("no_value")
    meta, rows = _read(hass, statistic_id, hour - HOUR, hour + HOUR)
    by_start = {row["start"]: row for row in rows}
    row = by_start.get(hour.timestamp())
    if row is None:
        raise FixError("missing_hour")
    if not meta.get("has_sum"):
        new = {"start": hour, "mean": value, "min": value, "max": value}
        return {"metadata": meta, "first": hour, "last": hour, "rows": [new], "adjustment": None}
    previous = by_start.get((hour - HOUR).timestamp())
    if previous is None or previous.get("sum") is None or row.get("sum") is None:
        raise FixError("no_previous_hour")
    delta = value - (row["sum"] - previous["sum"])
    new = {
        "start": hour,
        "sum": row["sum"] + delta,
        "state": (row.get("state") or 0.0) + delta,
    }
    return {"metadata": meta, "first": hour, "last": hour, "rows": [new], "adjustment": delta}


def _plan_fill(
    hass: HomeAssistant, statistic_id: str, start: datetime, end: datetime
) -> dict[str, Any]:
    """Spread the jump after a gap evenly over the missing hours (meters) or draw a line."""
    meta, rows = _read(hass, statistic_id, start - 7 * 24 * HOUR, end + 7 * 24 * HOUR)
    before = [row for row in rows if row["start"] < start.timestamp()]
    after = [row for row in rows if row["start"] >= end.timestamp()]
    inside = {row["start"] for row in rows if start.timestamp() <= row["start"] < end.timestamp()}
    if not before or not after:
        raise FixError("no_neighbours")
    prev, nxt = before[-1], after[0]
    first = datetime.fromtimestamp(prev["start"], UTC) + HOUR
    last_missing = datetime.fromtimestamp(nxt["start"], UTC) - HOUR
    missing = [
        first + i * HOUR
        for i in range(int((last_missing - first) / HOUR) + 1)
        if (first + i * HOUR).timestamp() not in inside
    ]
    if not missing or inside:
        raise FixError("nothing_to_do")
    steps = len(missing) + 1
    new_rows = []
    for index, moment in enumerate(missing, start=1):
        share = index / steps
        if meta.get("has_sum"):
            new_rows.append(
                {
                    "start": moment,
                    "sum": _between(prev.get("sum"), nxt.get("sum"), share),
                    "state": _between(prev.get("state"), nxt.get("state"), share),
                }
            )
        else:
            mean = _between(prev.get("mean"), nxt.get("mean"), share)
            new_rows.append({"start": moment, "mean": mean, "min": mean, "max": mean})
    return {
        "metadata": meta,
        "first": missing[0],
        "last": missing[-1],
        "rows": new_rows,
        "adjustment": None,
    }


def _between(a: float | None, b: float | None, share: float) -> float:
    a = a or 0.0
    b = a if b is None else b
    return a + (b - a) * share


def _summary(plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "first": dt_util.as_local(plan["first"]).isoformat(),
        "last": dt_util.as_local(plan["last"]).isoformat(),
        "rows": [
            {**row, "start": dt_util.as_local(row["start"]).isoformat()} for row in plan["rows"]
        ],
        "removed": plan.get("removed", 0),
        "adjustment": plan.get("adjustment"),
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/fix/apply",
        vol.Required("statistic_id"): str,
        vol.Required("action"): vol.In(ACTIONS),
        vol.Required("start"): cv.datetime,
        vol.Optional("end"): vol.Any(None, cv.datetime),
        vol.Optional("value"): vol.Any(None, vol.Coerce(float)),
        vol.Optional("dry_run", default=False): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_fix(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Show (dry_run) or do a correction, with a backup first."""
    instance = get_instance(hass)
    try:
        plan = await instance.async_add_executor_job(_plan, hass, msg)
    except FixError as err:
        connection.send_error(msg["id"], err.code, err.code)
        return
    if msg["dry_run"]:
        connection.send_result(msg["id"], _summary(plan))
        return
    if msg["action"] == "delete" and not import_api.supports_range_clear(hass):
        connection.send_error(msg["id"], "needs_2026_11", "Needs Home Assistant 2026.11")
        return

    statistic_id = msg["statistic_id"]
    meta = plan["metadata"]
    first, last = plan["first"], plan["last"]
    _, old_rows = await instance.async_add_executor_job(
        import_api.backup_rows, hass, statistic_id, first, last
    )
    entry = {
        "statistic_id": statistic_id,
        "existed": True,
        "metadata": meta,
        "first": first.isoformat(),
        "last": last.isoformat(),
        "adjustment": plan.get("adjustment"),
        "rows": old_rows,
    }
    label = f"{msg['action']} {meta.get('name') or statistic_id}"
    backup = await hass.async_add_executor_job(import_api.write_backup, hass, [entry], label)

    if msg["action"] == "delete":
        await import_api.async_clear_range(hass, [statistic_id], first, last + HOUR)
    else:
        clean = dict(meta)
        clean.pop("has_mean", None)
        import_api.write_rows(hass, clean, plan["rows"])
        if plan.get("adjustment"):
            instance.async_adjust_statistics(
                statistic_id, last + HOUR, plan["adjustment"], meta.get("unit_of_measurement")
            )
        await instance.async_block_till_done()
    connection.send_result(msg["id"], {"backup": backup, **_summary(plan)})
