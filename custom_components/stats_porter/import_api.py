"""Import: upload, check, write, undo.

The flow on the page:

1. The file is uploaded once (``POST /api/stats_porter/import``). Stats Porter
   keeps it in memory for 30 minutes and answers with what it found.
2. Every change of a choice (target statistic, column, meaning of the values)
   is checked again with ``stats_porter/import/analyze`` without uploading again.
3. ``stats_porter/import/apply`` first saves the hours that will be replaced
   into a backup file, then writes the new hours.
4. ``stats_porter/import/undo`` puts a backup back.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
import inspect
import json
from pathlib import Path
import re
import secrets
import time
from typing import Any
from urllib.parse import unquote

from aiohttp import web
from homeassistant.components import websocket_api
from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import (
    STATISTIC_UNIT_TO_UNIT_CONVERTER,
    async_add_external_statistics,
    async_import_statistics,
    get_last_statistics,
    get_metadata,
    statistics_during_period,
    valid_statistic_id,
)
from homeassistant.core import HomeAssistant, callback, valid_entity_id
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .const import DOMAIN, EXPORT_FOLDER
from .importer import (
    KINDS,
    MAX_FILE_BYTES,
    Existing,
    ImportFileError,
    Issue,
    Kind,
    Layout,
    Plan,
    RawTable,
    build_plan,
    chart,
    detect_layout,
    guess_kind,
    read_file,
    series_from_table,
)

UPLOAD_PATH = f"/api/{DOMAIN}/import"
BACKUP_FOLDER = "backups"
KEEP_BACKUPS = 30
UPLOAD_TTL = 30 * 60
MAX_UPLOADS = 3
# How far before the first imported hour we look for the last known meter
# total. A meter that was offline longer than this starts again from zero.
LOOK_BACK = timedelta(days=60)
_DATA = f"{DOMAIN}_uploads"


@dataclass(slots=True)
class Upload:
    """A file that was uploaded and is waiting to be imported."""

    name: str
    table: RawTable
    layout: Layout
    created: float = field(default_factory=time.monotonic)
    plans: list[Plan] = field(default_factory=list)


def _uploads(hass: HomeAssistant) -> dict[str, Upload]:
    uploads: dict[str, Upload] = hass.data.setdefault(_DATA, {})
    now = time.monotonic()
    for token in [t for t, u in uploads.items() if now - u.created > UPLOAD_TTL]:
        del uploads[token]
    return uploads


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands and the upload address."""
    websocket_api.async_register_command(hass, ws_analyze)
    websocket_api.async_register_command(hass, ws_apply)
    websocket_api.async_register_command(hass, ws_backups)
    websocket_api.async_register_command(hass, ws_undo)
    hass.http.register_view(UploadView())


# --- reading what is there ---------------------------------------------------


def _existing(hass: HomeAssistant, statistic_id: str, first: datetime, last: datetime) -> Existing:
    """Read metadata and the hours around the import (recorder thread pool)."""
    metadata = get_metadata(hass, statistic_ids={statistic_id}).get(statistic_id)
    if metadata is None:
        return Existing(None)
    rows = statistics_during_period(
        hass,
        first - LOOK_BACK,
        last + timedelta(hours=1),
        {statistic_id},
        "hour",
        None,
        {"sum", "state", "mean", "min", "max"},
    ).get(statistic_id, [])
    latest = get_last_statistics(hass, 1, statistic_id, False, {"sum"}).get(statistic_id, [])
    return Existing(
        metadata[1],
        rows=[dict(row) for row in rows],
        latest_start=latest[0]["start"] if latest else None,
    )


def _plan_all(
    hass: HomeAssistant, upload: Upload, options: dict[str, Any]
) -> list[tuple[Plan, Existing]]:
    """Check every statistic in the file (recorder thread pool)."""
    time_zone = dt_util.get_default_time_zone()
    all_series = series_from_table(
        upload.table,
        upload.layout,
        time_zone,
        target=options.get("target"),
        value_column=options.get("value_column"),
    )
    now = dt_util.utcnow()
    result = []
    for series in all_series:
        moments = [point.start for point in series.points]
        if moments:
            existing = _existing(hass, series.statistic_id, min(moments), max(moments))
        else:
            found = get_metadata(hass, statistic_ids={series.statistic_id})
            existing = Existing(found[series.statistic_id][1] if found else None)
        has_sum = bool(existing.metadata.get("has_sum")) if existing.metadata else None
        kind: Kind = options.get("kind") or guess_kind(series, has_sum)
        plan = build_plan(series, kind, existing, now, file_unit=options.get("unit"))
        if not (valid_entity_id(series.statistic_id) or valid_statistic_id(series.statistic_id)):
            plan.issues.insert(0, Issue("invalid_statistic_id", "error", {}))
        result.append((plan, existing))
    return result


def _describe(upload: Upload, token: str, planned: list[tuple[Plan, Existing]]) -> dict[str, Any]:
    layout = upload.layout
    return {
        "token": token,
        "file": upload.name,
        "mode": layout.mode,
        "headers": upload.table.headers,
        "value_columns": layout.value_columns,
        "rows_in_file": len(upload.table.rows),
        "sample": [
            [cell.isoformat() if isinstance(cell, datetime) else cell for cell in row]
            for row in upload.table.rows[:5]
        ],
        "plans": [
            {
                "statistic_id": plan.statistic_id,
                "name": (existing.metadata or {}).get("name"),
                "unit": (existing.metadata or {}).get("unit_of_measurement"),
                "exists": existing.metadata is not None,
                "kind": plan.kind,
                "has_sum": plan.has_sum,
                "rows": len(plan.rows),
                "first": plan.first.isoformat() if plan.first else None,
                "last": plan.last.isoformat() if plan.last else None,
                "overwritten": plan.overwritten,
                "adjustment": plan.adjustment,
                "can_apply": plan.can_apply,
                "issues": [issue.as_dict() for issue in plan.issues],
                "chart": chart(plan, existing),
            }
            for plan, existing in planned
        ],
        "can_apply": bool(planned) and all(plan.can_apply for plan, _ in planned),
    }


async def _async_analyze(
    hass: HomeAssistant, token: str, upload: Upload, options: dict[str, Any]
) -> dict[str, Any]:
    planned = await get_instance(hass).async_add_executor_job(_plan_all, hass, upload, options)
    upload.plans = [plan for plan, _ in planned]
    return _describe(upload, token, planned)


ANALYZE_OPTIONS = {
    vol.Optional("target"): vol.Any(None, str),
    vol.Optional("value_column"): vol.Any(None, vol.Coerce(int)),
    vol.Optional("kind"): vol.Any(None, vol.In(KINDS)),
    vol.Optional("unit"): vol.Any(None, str),
}


class UploadView(HomeAssistantView):
    """Receive the file."""

    url = UPLOAD_PATH
    name = f"api:{DOMAIN}:import"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Read the uploaded file and check it with the default choices."""
        if not request[KEY_HASS_USER].is_admin:
            return web.Response(status=HTTPStatus.FORBIDDEN)
        hass: HomeAssistant = request.app[KEY_HASS]
        try:
            reader = await request.multipart()
            part = await reader.next()
            if part is None or getattr(part, "name", None) != "file":
                raise ImportFileError("no_file")
            raw_name = unquote(part.filename or "upload")  # type: ignore[union-attr]
            name = Path(raw_name.replace("\\", "/")).name or "upload"
            data = bytearray()
            while chunk := await part.read_chunk():  # type: ignore[union-attr]
                data.extend(chunk)
                if len(data) > MAX_FILE_BYTES:
                    raise ImportFileError("too_big")
            table = await hass.async_add_executor_job(read_file, bytes(data))
            layout = detect_layout(table)
        except ImportFileError as err:
            return self.json({"error": err.code}, HTTPStatus.BAD_REQUEST)
        except (ValueError, AssertionError):
            return self.json({"error": "no_file"}, HTTPStatus.BAD_REQUEST)

        uploads = _uploads(hass)
        while len(uploads) >= MAX_UPLOADS:
            uploads.pop(next(iter(uploads)))
        token = secrets.token_urlsafe(16)
        uploads[token] = upload = Upload(name, table, layout)
        return self.json(await _async_analyze(hass, token, upload, {}))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/import/analyze",
        vol.Required("token"): str,
        **ANALYZE_OPTIONS,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_analyze(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Check the uploaded file again with other choices."""
    upload = _uploads(hass).get(msg["token"])
    if upload is None:
        connection.send_error(msg["id"], "expired", "Upload the file again")
        return
    options = {key: msg.get(key) for key in ("target", "value_column", "kind", "unit")}
    connection.send_result(msg["id"], await _async_analyze(hass, msg["token"], upload, options))


# --- writing -----------------------------------------------------------------


def _metadata_for(
    plan: Plan, existing_meta: dict[str, Any] | None, name: str | None, unit: str | None
) -> dict[str, Any]:
    """Metadata for the import: the existing one, or a new one for new statistics."""
    if existing_meta is not None:
        meta = dict(existing_meta)
        meta.pop("has_mean", None)
        return meta
    statistic_id = plan.statistic_id
    converter = STATISTIC_UNIT_TO_UNIT_CONVERTER.get(unit)
    return {
        "has_sum": plan.has_sum,
        "mean_type": StatisticMeanType.NONE if plan.has_sum else StatisticMeanType.ARITHMETIC,
        "name": name,
        "source": "recorder" if valid_entity_id(statistic_id) else statistic_id.split(":")[0],
        "statistic_id": statistic_id,
        "unit_class": converter.UNIT_CLASS if converter else None,
        "unit_of_measurement": unit,
    }


def backup_rows(
    hass: HomeAssistant, statistic_id: str, first: datetime, last: datetime
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Metadata and the hours [first, last] as they are now (recorder thread pool)."""
    metadata = get_metadata(hass, statistic_ids={statistic_id}).get(statistic_id)
    rows = statistics_during_period(
        hass,
        first,
        last + timedelta(hours=1),
        {statistic_id},
        "hour",
        None,
        {"sum", "state", "mean", "min", "max"},
    ).get(statistic_id, [])
    keep = ("sum", "state", "mean", "min", "max")
    return (
        dict(metadata[1]) if metadata else None,
        [
            {"start": datetime.fromtimestamp(row["start"], UTC).isoformat()}
            | {key: row[key] for key in keep if row.get(key) is not None}
            for row in rows
        ],
    )


def _backup_folder(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(EXPORT_FOLDER, BACKUP_FOLDER))


def write_backup(hass: HomeAssistant, entries: list[dict[str, Any]], file_name: str) -> str:
    """Save the hours before a change; keep only the newest backups."""
    folder = _backup_folder(hass)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = dt_util.now().strftime("%Y-%m-%d_%H-%M-%S")
    name = f"{stamp}_{re.sub(r'[^A-Za-z0-9._-]', '_', Path(file_name).stem)[:40]}.json"
    (folder / name).write_text(
        json.dumps(
            {
                "version": 1,
                "file": file_name,
                "created": dt_util.utcnow().isoformat(),
                "entries": entries,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    backups = sorted(folder.glob("*.json"))
    for old in backups[:-KEEP_BACKUPS]:
        old.unlink()
    return name


def write_rows(hass: HomeAssistant, metadata: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    """Queue rows for writing; entity statistics and external ones use different calls."""
    if valid_entity_id(metadata["statistic_id"]):
        async_import_statistics(hass, metadata, rows)  # type: ignore[arg-type]
    else:
        async_add_external_statistics(hass, metadata, rows)  # type: ignore[arg-type]


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/import/apply", vol.Required("token"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_apply(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Save a backup, then write the checked rows."""
    uploads = _uploads(hass)
    upload = uploads.get(msg["token"])
    if upload is None:
        connection.send_error(msg["id"], "expired", "Upload the file again")
        return
    plans = upload.plans
    if not plans or not all(plan.can_apply for plan in plans):
        connection.send_error(msg["id"], "not_ready", "The file still has errors")
        return

    instance = get_instance(hass)
    entries = []
    for plan in plans:
        assert plan.first is not None and plan.last is not None
        meta, old_rows = await instance.async_add_executor_job(
            backup_rows, hass, plan.statistic_id, plan.first, plan.last
        )
        entries.append(
            {
                "statistic_id": plan.statistic_id,
                "existed": meta is not None,
                "metadata": meta,
                "first": plan.first.isoformat() if plan.first else None,
                "last": plan.last.isoformat() if plan.last else None,
                "adjustment": plan.adjustment,
                "rows": old_rows,
            }
        )
    backup = await hass.async_add_executor_job(write_backup, hass, entries, upload.name)

    written = 0
    for plan, entry in zip(plans, entries, strict=True):
        meta = entry["metadata"]
        metadata = _metadata_for(plan, meta, plan.name or plan.statistic_id, plan.unit)
        write_rows(hass, metadata, [dict(row) for row in plan.rows])
        if plan.adjustment and plan.last is not None:
            instance.async_adjust_statistics(
                plan.statistic_id,
                plan.last + timedelta(hours=1),
                plan.adjustment,
                metadata["unit_of_measurement"],
            )
        written += len(plan.rows)
    await instance.async_block_till_done()
    uploads.pop(msg["token"], None)
    connection.send_result(msg["id"], {"backup": backup, "rows": written})


# --- backups and undo ----------------------------------------------------------


def _list_backups(hass: HomeAssistant) -> list[dict[str, Any]]:
    folder = _backup_folder(hass)
    if not folder.is_dir():
        return []
    result = []
    for path in sorted(folder.glob("*.json"), reverse=True):
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        result.append(
            {
                "name": path.name,
                "file": content.get("file"),
                "created": content.get("created"),
                "undone": bool(content.get("undone")),
                "statistics": [entry["statistic_id"] for entry in content.get("entries", [])],
            }
        )
    return result


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/import/backups"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_backups(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """List the backups made before imports, newest first."""
    connection.send_result(msg["id"], await hass.async_add_executor_job(_list_backups, hass))


def supports_range_clear(hass: HomeAssistant) -> bool:
    """Deleting a time range exists since Home Assistant 2026.11."""
    parameters = inspect.signature(get_instance(hass).async_clear_statistics).parameters
    return "start_time" in parameters


async def async_clear_range(
    hass: HomeAssistant, statistic_ids: list[str], start: datetime, end: datetime
) -> None:
    """Delete the hours [start, end) of the given statistics and wait until done."""
    instance = get_instance(hass)
    instance.async_clear_statistics(  # type: ignore[call-arg]
        statistic_ids, start_time=start, end_time=end
    )
    await instance.async_block_till_done()


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/import/undo", vol.Required("name"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_undo(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Put the hours from a backup back."""
    name = Path(msg["name"]).name
    path = _backup_folder(hass) / name
    try:
        content = await hass.async_add_executor_job(
            lambda: json.loads(path.read_text(encoding="utf-8"))
        )
    except (OSError, ValueError):
        connection.send_error(msg["id"], "not_found", "Backup not found")
        return
    if content.get("undone"):
        connection.send_error(msg["id"], "already_undone", "Already undone")
        return
    if not supports_range_clear(hass):
        connection.send_error(msg["id"], "needs_2026_11", "Needs Home Assistant 2026.11")
        return

    instance = get_instance(hass)
    for entry in content["entries"]:
        first = datetime.fromisoformat(entry["first"])
        last = datetime.fromisoformat(entry["last"])
        statistic_id = entry["statistic_id"]
        # Remove what the import wrote, so hours that did not exist before
        # disappear again.
        await async_clear_range(hass, [statistic_id], first, last + timedelta(hours=1))
        if entry["existed"] and entry["rows"]:
            rows = [{**row, "start": datetime.fromisoformat(row["start"])} for row in entry["rows"]]
            meta = dict(entry["metadata"])
            meta.pop("has_mean", None)
            write_rows(hass, meta, rows)
        if entry.get("adjustment"):
            meta = entry["metadata"] or {}
            instance.async_adjust_statistics(
                statistic_id,
                last + timedelta(hours=1),
                -entry["adjustment"],
                meta.get("unit_of_measurement"),
            )
    await instance.async_block_till_done()
    content["undone"] = True
    await hass.async_add_executor_job(
        lambda: path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    )
    connection.send_result(msg["id"], {"name": name})
