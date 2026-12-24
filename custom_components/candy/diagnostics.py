"""Diagnostics platform for candy."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import asdict, is_dataclass
import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_IP_ADDRESS, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .client import CandyClient
from .const import (
    CONF_KEY_MAC_ADDRESS,
    CONF_KEY_SERIAL_NUMBER,
    DATA_KEY_CLIENT,
    DATA_KEY_COORDINATOR,
    DATA_KEY_STATS_COORDINATOR,
    DOMAIN,
)
from .dissector import dissect_telemetry

TO_REDACT = {
    CONF_PASSWORD,
    CONF_IP_ADDRESS,
    CONF_KEY_MAC_ADDRESS,
    CONF_KEY_SERIAL_NUMBER,
    # Network and credential fields in raw endpoints
    "access_token",
    "authorization",
    "email",
    "refresh_token",
    "token",
    "username",
    "password",
    "passphrase",
    "pwd",
    "key",
    "encryption_key",
    "encrypt_key",
    "ssid",
    "bssid",
    "mac",
    "macaddr",
    "mac_address",
    "ip",
    "ipaddr",
    "ip_address",
    "gateway",
    "netmask",
    "dns",
    "serial",
    "serial_number",
    "sn",
}


def _sensitive_keys(data: Any) -> Iterator[str]:
    """Find the spelling used for private fields in registries and wire replies."""
    if isinstance(data, Mapping):
        for key, value in data.items():
            if isinstance(key, str) and key.casefold() in TO_REDACT:
                yield key
            else:
                yield from _sensitive_keys(value)
    elif isinstance(data, (list, tuple)):
        for value in data:
            yield from _sensitive_keys(value)


def _redact(data: dict[str, Any]) -> dict[str, Any]:
    return async_redact_data(data, set(_sensitive_keys(data)))


# Only locally generated, fixed diagnostic descriptions are kept verbatim.
_SAFE_ENDPOINT_MESSAGES = {
    "Skipped: device is unreachable",
    "Statistics counters not supported for legacy dishwashers",
    "Statistics counters not supported for this dishwasher interface",
    "Statistics counters not supported for this appliance family",
}


def _sanitize_wire_values(data: Any) -> Any:
    """Keep register structure and numeric/protocol values, redact free text."""
    if isinstance(data, dict):
        return {key: _sanitize_wire_values(value) for key, value in data.items()}
    if isinstance(data, list):
        return [_sanitize_wire_values(value) for value in data]
    if (
        isinstance(data, str)
        and data not in _SAFE_ENDPOINT_MESSAGES
        and not re.fullmatch(
            r"(?:-?\d+(?:\.\d+)?|P\d+[+-]?|E\d+|p|m|SUCCESS|ERROR|NO GET|true|false|on|off|\*\*REDACTED\*\*)",
            data,
            flags=re.IGNORECASE,
        )
    ):
        return "**REDACTED**"
    return data


def _serialize_data(data: Any) -> Any:
    """Safely serialize coordinator data or dataclasses to primitive types."""
    if data is None:
        return None
    if is_dataclass(data) and not isinstance(data, type):
        return asdict(data)
    if isinstance(data, dict):
        return data
    return {"type": type(data).__name__}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for the config entry."""
    data = hass.data[DOMAIN][entry.entry_id]

    coordinator = data.get(DATA_KEY_COORDINATOR)
    stats_coordinator = data.get(DATA_KEY_STATS_COORDINATOR)
    client: CandyClient | None = data.get(DATA_KEY_CLIENT)

    # 1. Fetch live machine endpoints if client is available
    endpoints: dict[str, Any]
    if client is not None:
        try:
            endpoints = await client.fetch_all_endpoints()
        except Exception as err:
            endpoints = {"error": f"Failed to fetch endpoints: {type(err).__name__}"}
    else:
        endpoints = {"status": "Client not initialized"}

    # 2. Perform deep telemetry dissection if read payload is present
    # Decoded registers also carry copies of values from the original payload.
    endpoints = _redact(endpoints)
    for endpoint, payload in endpoints.items():
        if isinstance(payload, (dict, list)):
            endpoints[endpoint] = _sanitize_wire_values(payload)
    read_payload = endpoints.get("http-read.json")
    if (
        isinstance(read_payload, dict)
        and "error" not in read_payload
        and "status" not in read_payload
    ):
        dissection = dissect_telemetry(read_payload)
    else:
        dissection = {"status": "Live telemetry unavailable for dissection"}

    # 3. Collect device registry entries
    device_registry = dr.async_get(hass)
    device_entries = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    devices = [
        {
            "id": dev.id,
            "name": dev.name,
            "model": dev.model,
            "manufacturer": dev.manufacturer,
            "sw_version": dev.sw_version,
            "hw_version": dev.hw_version,
            "identifiers": [list(ident) for ident in dev.identifiers],
            "connections": [
                [
                    c[0],
                    "**REDACTED**"
                    if c[0] in ("mac", dr.CONNECTION_NETWORK_MAC)
                    else c[1],
                ]
                for c in dev.connections
            ],
        }
        for dev in device_entries
    ]

    # 4. Collect entity registry entries and live states
    entity_registry = er.async_get(hass)
    entity_entries = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    entities = []
    for ent in entity_entries:
        state = hass.states.get(ent.entity_id)
        entities.append(
            {
                "entity_id": ent.entity_id,
                "unique_id": ent.unique_id,
                "platform": ent.platform,
                "disabled": ent.disabled,
                "state": state.state if state else None,
                "attributes": dict(state.attributes) if state else {},
            }
        )

    diag_data = {
        "config_entry": entry.data,
        "config_entry_options": entry.options,
        "coordinator_data": _serialize_data(coordinator.data) if coordinator else None,
        "stats_coordinator_data": (
            _serialize_data(stats_coordinator.data) if stats_coordinator else None
        ),
        "device_info": devices,
        "entities": entities,
        "endpoints": endpoints,
        "dissection": dissection,
    }

    return _redact(diag_data)
