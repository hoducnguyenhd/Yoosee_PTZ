from __future__ import annotations

import asyncio
import logging
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_DEFAULT_DURATION,
    CONF_DEFAULT_SPEED,
    CONF_INVERT_PAN,
    CONF_INVERT_TILT,
    CONF_PORT,
    CONF_PROFILE_TOKEN,
    DEFAULT_DURATION,
    DEFAULT_INVERT_PAN,
    DEFAULT_INVERT_TILT,
    DEFAULT_PORT,
    DEFAULT_PROFILE_TOKEN,
    DEFAULT_SPEED,
    DOMAIN,
    SERVICE_MOVE,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BUTTON]
SOAP_HEADERS = {"Content-Type": "application/soap+xml; charset=utf-8"}

SERVICE_MOVE_SCHEMA = vol.Schema(
    {
        vol.Optional("device_id"): vol.Any(cv.string, [cv.string]),
        vol.Optional("direction"): vol.In(["up", "down", "left", "right", "stop"]),
        vol.Optional("x"): vol.Coerce(float),
        vol.Optional("y"): vol.Coerce(float),
        vol.Optional("speed"): vol.Coerce(float),
        vol.Optional("duration"): vol.Coerce(float),
    },
    extra=vol.ALLOW_EXTRA,
)


def _build_move_xml(token: str, x: float, y: float) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
        "<s:Body>"
        '<ContinuousMove xmlns="http://www.onvif.org/ver20/ptz/wsdl">'
        f"<ProfileToken>{token}</ProfileToken>"
        f'<Velocity><PanTilt x="{x}" y="{y}" xmlns="http://www.onvif.org/ver10/schema"/></Velocity>'
        "</ContinuousMove>"
        "</s:Body>"
        "</s:Envelope>"
    )


def _build_stop_xml(token: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
        "<s:Body>"
        '<Stop xmlns="http://www.onvif.org/ver20/ptz/wsdl">'
        f"<ProfileToken>{token}</ProfileToken>"
        "<PanTilt>true</PanTilt><Zoom>true</Zoom>"
        "</Stop>"
        "</s:Body>"
        "</s:Envelope>"
    )


def _resolve_target_entries(hass: HomeAssistant, call: ServiceCall) -> list[ConfigEntry]:
    device_registry = dr.async_get(hass)
    device_ids: list[str] = []

    target = getattr(call, "target", None) or {}
    for source in (target, call.data):
        raw_device_id = source.get("device_id")
        if isinstance(raw_device_id, str):
            device_ids.append(raw_device_id)
        elif isinstance(raw_device_id, list):
            device_ids.extend(raw_device_id)

    matched_entry_ids: set[str] = set()
    for dev_id in device_ids:
        device = device_registry.async_get(dev_id)
        if device:
            matched_entry_ids.update(device.config_entries)

    return [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if not matched_entry_ids or entry.entry_id in matched_entry_ids
    ]


async def _post_soap(session, url: str, payload: str) -> None:
    try:
        async with session.post(
            url, data=payload.encode("utf-8"), headers=SOAP_HEADERS, timeout=3
        ) as resp:
            if resp.status >= 400:
                body = await resp.text()
                _LOGGER.warning(
                    "Yoosee PTZ SOAP error %s from %s: %s", resp.status, url, body[:200]
                )
    except Exception as err:
        _LOGGER.warning("Yoosee PTZ SOAP request failed for %s: %s", url, err)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    session = async_get_clientsession(hass)
    hass.data.setdefault(DOMAIN, {})
    active_tasks: dict[str, asyncio.Task] = hass.data[DOMAIN].setdefault("tasks", {})

    async def async_execute_ptz(
        entry: ConfigEntry,
        direction: str | None = None,
        x: float | None = None,
        y: float | None = None,
        speed: float | None = None,
        duration: float | None = None,
    ) -> None:
        opts = {**entry.data, **entry.options}
        host = entry.data[CONF_HOST]
        port = entry.data.get(CONF_PORT, DEFAULT_PORT)
        token = opts.get(CONF_PROFILE_TOKEN, DEFAULT_PROFILE_TOKEN)
        entry_speed = float(
            speed if speed is not None else opts.get(CONF_DEFAULT_SPEED, DEFAULT_SPEED)
        )
        entry_duration = float(
            duration
            if duration is not None
            else opts.get(CONF_DEFAULT_DURATION, DEFAULT_DURATION)
        )
        pan_factor = -1.0 if opts.get(CONF_INVERT_PAN, DEFAULT_INVERT_PAN) else 1.0
        tilt_factor = -1.0 if opts.get(CONF_INVERT_TILT, DEFAULT_INVERT_TILT) else 1.0
        url = f"http://{host}:{port}/onvif/ptz_service"

        prev_task = active_tasks.pop(entry.entry_id, None)
        if prev_task and not prev_task.done():
            prev_task.cancel()

        if direction == "stop":
            await _post_soap(session, url, _build_stop_xml(token))
            return

        if x is not None or y is not None:
            vx = float(x if x is not None else 0.0) * pan_factor
            vy = float(y if y is not None else 0.0) * tilt_factor
        else:
            mapping = {
                "up": (0.0, entry_speed),
                "down": (0.0, -entry_speed),
                "left": (-entry_speed, 0.0),
                "right": (entry_speed, 0.0),
            }
            raw_vx, raw_vy = mapping.get(direction or "", (0.0, 0.0))
            vx = raw_vx * pan_factor
            vy = raw_vy * tilt_factor

        async def _run_pulse() -> None:
            try:
                await _post_soap(session, url, _build_move_xml(token, vx, vy))
                if entry_duration > 0:
                    await asyncio.sleep(entry_duration)
                    await _post_soap(session, url, _build_stop_xml(token))
            except asyncio.CancelledError:
                pass

        active_tasks[entry.entry_id] = hass.async_create_task(_run_pulse())

    hass.data[DOMAIN]["execute_ptz"] = async_execute_ptz

    async def handle_move(call: ServiceCall) -> None:
        entries = _resolve_target_entries(hass, call)
        if not entries:
            _LOGGER.warning("No yoosee_onvif_ptz config entries matched target")
            return

        await asyncio.gather(
            *(
                async_execute_ptz(
                    entry=entry,
                    direction=call.data.get("direction"),
                    x=call.data.get("x"),
                    y=call.data.get("y"),
                    speed=call.data.get("speed"),
                    duration=call.data.get("duration"),
                )
                for entry in entries
            )
        )

    hass.services.async_register(
        DOMAIN, SERVICE_MOVE, handle_move, schema=SERVICE_MOVE_SCHEMA
    )
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Yoosee / ONVIF",
        model="gSOAP PTZ",
        configuration_url=(
            f"http://{entry.data[CONF_HOST]}:{entry.data.get(CONF_PORT, DEFAULT_PORT)}"
        ),
    )
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    active_tasks: dict[str, asyncio.Task] = hass.data.get(DOMAIN, {}).get("tasks", {})
    prev_task = active_tasks.pop(entry.entry_id, None)
    if prev_task and not prev_task.done():
        prev_task.cancel()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
