"""Fork-specific status freshness, cached replies and telemetry presentation."""

from datetime import timedelta
from time import monotonic
from typing import Any

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .client.model import MachineState, WashingMachineStatus
from .model_profiles import WasherModelProfile

COMMAND_STATUS_MAX_AGE = 90
STATUS_CACHE_MAX_AGE = 360


class TransientStatusWindow:
    """Bound the reuse of cached status while firmware returns NO GET."""

    def __init__(self) -> None:
        self._first_no_get: float | None = None

    def reset(self) -> None:
        """Reset the cache window after a genuine read."""
        self._first_no_get = None

    def can_reuse(self, age: float | None) -> bool:
        """Check the existing cache window without extending it on NO GET."""
        now = monotonic()
        if self._first_no_get is None:
            self._first_no_get = now
        if age is None:
            # A restored offline status has no confirmed read timestamp.
            age = now - self._first_no_get
        return age < STATUS_CACHE_MAX_AGE


def active_poll_interval(
    profile: WasherModelProfile, status: object, default: timedelta
) -> timedelta:
    """Apply faster polling only to an active washer with a verified profile."""
    if (
        profile.active_poll_interval is not None
        and isinstance(status, WashingMachineStatus)
        and status.machine_state
        in {
            MachineState.RUNNING,
            MachineState.PAUSED,
            MachineState.DELAYED_START_SELECTION,
            MachineState.DELAYED_START_PROGRAMMED,
        }
    ):
        return profile.active_poll_interval
    return default


def confirmed_telemetry_attributes(
    coordinator: DataUpdateCoordinator, command_pending: bool
) -> dict[str, Any]:
    """Expose actual read time and distinguish statistics from pending commands."""
    last_read = getattr(coordinator, "last_successful_read", None)
    statistics_pending = getattr(coordinator, "statistics_pending", False)
    return {
        "last_successful_read": last_read.isoformat() if last_read else None,
        "telemetry_confirmed": getattr(coordinator, "status_fresh", False),
        "statistics_pending": statistics_pending,
        "command_pending": command_pending and not statistics_pending,
    }


def washer_phase_attributes(
    profile: WasherModelProfile, status: WashingMachineStatus | None
) -> dict[str, Any]:
    """Distinguish reported phases from physically verified phases on the CBDO."""
    if not profile.flag_unverified_phase:
        return {}
    if status is None:
        return {"physical_phase_reliable": False}
    # The firmware reported Wash (PrPh=2) during confirmed physical centrifugation.
    return {
        "firmware_phase_code": status.program_state.code,
        "physical_phase_reliable": False,
    }
