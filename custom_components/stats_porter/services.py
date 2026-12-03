"""The export action for automations."""

from __future__ import annotations

from pathlib import Path
import re

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
import voluptuous as vol

from .const import DOMAIN, EXPORT_FOLDER
from .export import ExportTooLarge, async_export
from .websocket_api import EXPORT_FIELDS, InvalidRange, request_from

SERVICE_EXPORT = "export"
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]")

EXPORT_SCHEMA = vol.Schema({**EXPORT_FIELDS, vol.Optional("filename"): str})


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the export action."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_EXPORT,
        _async_export,
        schema=EXPORT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )


@callback
def async_unregister(hass: HomeAssistant) -> None:
    """Remove the export action."""
    hass.services.async_remove(DOMAIN, SERVICE_EXPORT)


def safe_file_name(name: str, extension: str) -> str:
    """Keep only harmless characters and no folders, add the right extension."""
    cleaned = _SAFE_NAME.sub("_", Path(name).name).strip(" .") or "statistics"
    if not cleaned.lower().endswith(f".{extension}"):
        cleaned = f"{cleaned}.{extension}"
    return cleaned


async def _async_export(call: ServiceCall) -> ServiceResponse:
    """Write the export to /config/stats_porter/ and say where it is."""
    hass = call.hass
    try:
        request = request_from(dict(call.data))
    except InvalidRange as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="invalid_range"
        ) from err
    try:
        result = await async_export(hass, request)
    except ExportTooLarge as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="too_large",
            translation_placeholders={"rows": str(err.rows)},
        ) from err

    name = safe_file_name(call.data.get("filename") or result.filename, request.file_format)
    folder = Path(hass.config.path(EXPORT_FOLDER))
    target = folder / name

    def _write() -> None:
        folder.mkdir(exist_ok=True)
        target.write_bytes(result.body)

    await hass.async_add_executor_job(_write)
    return {"path": str(target), "rows": result.rows}
