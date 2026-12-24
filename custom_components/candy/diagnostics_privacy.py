"""Privacy filtering for diagnostics and decoded firmware telemetry."""

from collections.abc import Iterator, Mapping
import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data

# Additional identity and authentication fields protected by the fork.
EXTRA_PRIVATE_KEYS = {
    "access_token",
    "authorization",
    "email",
    "refresh_token",
    "token",
    "username",
}


def _sensitive_keys(data: Any, sensitive_keys: set[str]) -> Iterator[str]:
    """Find the spelling used for private fields in registries and wire replies."""
    if isinstance(data, Mapping):
        for key, value in data.items():
            if isinstance(key, str) and key.casefold() in sensitive_keys:
                yield key
            else:
                yield from _sensitive_keys(value, sensitive_keys)
    elif isinstance(data, (list, tuple)):
        for value in data:
            yield from _sensitive_keys(value, sensitive_keys)


def redact_data(data: dict[str, Any], sensitive_keys: set[str]) -> dict[str, Any]:
    """Redact sensitive fields regardless of their capitalization."""
    normalized_keys = {key.casefold() for key in sensitive_keys}
    return async_redact_data(data, set(_sensitive_keys(data, normalized_keys)))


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


def sanitize_endpoints(
    endpoints: dict[str, Any], sensitive_keys: set[str]
) -> dict[str, Any]:
    """Remove sensitive fields and free text before dissection duplicates values."""
    endpoints = redact_data(endpoints, sensitive_keys)
    for endpoint, payload in endpoints.items():
        if isinstance(payload, (dict, list)):
            endpoints[endpoint] = _sanitize_wire_values(payload)
    return endpoints
