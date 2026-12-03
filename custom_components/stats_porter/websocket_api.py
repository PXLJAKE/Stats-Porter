"""Commands for the Stats Porter page and the download address."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus
from typing import Any
from urllib.parse import urlencode

from aiohttp import web
from homeassistant.components import websocket_api
from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.recorder.statistics import async_list_statistic_ids
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .const import DOMAIN
from .export import (
    FORMATS,
    LAYOUTS,
    PERIODS,
    PRESETS,
    ExportRequest,
    ExportTooLarge,
    async_export,
    async_table,
    entity_names,
    preset_range,
)

DOWNLOAD_PATH = f"/api/{DOMAIN}/export"
PREVIEW_ROWS = 25

EXPORT_FIELDS: dict[Any, Any] = {
    vol.Required("statistic_ids"): vol.All([str], vol.Length(min=1)),
    vol.Optional("preset"): vol.In(PRESETS),
    vol.Optional("start"): cv.datetime,
    vol.Optional("end"): cv.datetime,
    vol.Optional("period", default="hour"): vol.In(PERIODS),
    vol.Optional("layout", default="wide"): vol.In(LAYOUTS),
    vol.Optional("format", default="csv"): vol.In(FORMATS),
    vol.Optional("delimiter", default=";"): vol.In([";", ",", "\t"]),
    vol.Optional("decimal", default=","): vol.In([",", "."]),
}


class InvalidRange(ValueError):
    """Start and end are missing or in the wrong order."""


def request_from(data: dict[str, Any]) -> ExportRequest:
    """Turn validated fields into an export request.

    Times without a time zone are read in the Home Assistant time zone.
    """
    if preset := data.get("preset"):
        start, end = preset_range(preset, dt_util.now())
    else:
        if data.get("start") is None or data.get("end") is None:
            raise InvalidRange
        start, end = (_aware(data["start"]), _aware(data["end"]))
    if start >= end:
        raise InvalidRange
    return ExportRequest(
        statistic_ids=list(dict.fromkeys(data["statistic_ids"])),
        start=start,
        end=end,
        period=data["period"],
        layout=data["layout"],
        file_format=data["format"],
        delimiter=data["delimiter"],
        decimal=data["decimal"],
    )


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=dt_util.get_default_time_zone())
    return value


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands and the download address."""
    websocket_api.async_register_command(hass, ws_statistics)
    websocket_api.async_register_command(hass, ws_preview)
    websocket_api.async_register_command(hass, ws_download_url)
    hass.http.register_view(ExportView())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/statistics"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_statistics(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """List every statistic with name, unit and kind (meter or measurement)."""
    items = await async_list_statistic_ids(hass)
    names = entity_names(hass, (item["statistic_id"] for item in items))
    result = [
        {
            "statistic_id": item["statistic_id"],
            "name": names.get(item["statistic_id"]) or item.get("name"),
            "unit": item.get("statistics_unit_of_measurement"),
            "has_sum": bool(item.get("has_sum")),
            "source": item.get("source"),
        }
        for item in items
    ]
    result.sort(key=lambda item: (item["name"] or item["statistic_id"]).casefold())
    connection.send_result(msg["id"], result)


def _send_request_error(
    connection: websocket_api.ActiveConnection, msg_id: int, err: Exception
) -> None:
    if isinstance(err, ExportTooLarge):
        connection.send_error(msg_id, "too_large", str(err.rows))
    else:
        connection.send_error(msg_id, "invalid_range", "start must be before end")


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/preview", **EXPORT_FIELDS})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_preview(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Show the first rows and the number of rows before downloading."""
    try:
        table = await async_table(hass, request_from(msg))
    except (InvalidRange, ExportTooLarge) as err:
        _send_request_error(connection, msg["id"], err)
        return
    rows = [
        [cell.isoformat() if isinstance(cell, datetime) else cell for cell in row]
        for row in table.rows[:PREVIEW_ROWS]
    ]
    connection.send_result(
        msg["id"], {"headers": table.headers, "rows": rows, "total": len(table.rows)}
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/download_url", **EXPORT_FIELDS})
@websocket_api.require_admin
@callback
def ws_download_url(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return a short-lived download address.

    The browser (and the phone app) can open it like a normal link. It is
    signed for the person who asked and only works for two minutes.
    """
    try:
        request = request_from(msg)
    except InvalidRange as err:
        _send_request_error(connection, msg["id"], err)
        return
    query = urlencode(
        {
            "ids": ",".join(request.statistic_ids),
            "start": request.start.isoformat(),
            "end": request.end.isoformat(),
            "period": request.period,
            "layout": request.layout,
            "format": request.file_format,
            "delimiter": request.delimiter,
            "decimal": request.decimal,
        }
    )
    path = async_sign_path(
        hass,
        f"{DOWNLOAD_PATH}?{query}",
        timedelta(minutes=2),
        refresh_token_id=connection.refresh_token_id,
    )
    connection.send_result(msg["id"], {"url": path})


_QUERY_SCHEMA = vol.Schema(
    {
        vol.Required("ids"): vol.All(
            cv.string, lambda value: [part for part in value.split(",") if part]
        ),
        vol.Required("start"): cv.datetime,
        vol.Required("end"): cv.datetime,
        vol.Required("period"): vol.In(PERIODS),
        vol.Required("layout"): vol.In(LAYOUTS),
        vol.Required("format"): vol.In(FORMATS),
        vol.Required("delimiter"): vol.In([";", ",", "\t"]),
        vol.Required("decimal"): vol.In([",", "."]),
    },
    extra=vol.REMOVE_EXTRA,
)


class ExportView(HomeAssistantView):
    """Deliver the export file."""

    url = DOWNLOAD_PATH
    name = f"api:{DOMAIN}:export"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        """Build the file and send it as a download."""
        user = request[KEY_HASS_USER]
        if not user.is_admin:
            return web.Response(status=HTTPStatus.FORBIDDEN)
        try:
            query = _QUERY_SCHEMA(dict(request.query))
            export_request = request_from(
                {**query, "statistic_ids": query["ids"]} if query["ids"] else {}
            )
        except (vol.Invalid, InvalidRange, KeyError):
            return web.Response(status=HTTPStatus.BAD_REQUEST, text="Invalid export request")
        hass: HomeAssistant = request.app[KEY_HASS]
        try:
            result = await async_export(hass, export_request)
        except ExportTooLarge as err:
            return web.Response(
                status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                text=f"Too many rows ({err.rows}). Choose a coarser resolution.",
            )
        return web.Response(
            body=result.body,
            content_type=result.content_type.split(";")[0],
            charset="utf-8" if result.content_type.startswith("text/") else None,
            headers={
                "Content-Disposition": f'attachment; filename="{result.filename}"',
                "Cache-Control": "no-store",
            },
        )
