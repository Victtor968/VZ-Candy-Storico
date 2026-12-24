"""DataUpdateCoordinator for Candy integration."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .client import CandyClient
from .client.model import (
    DishwasherStatistics,
    MachineState,
    WashingMachineStatistics,
    WashingMachineStatus,
)
from .helpers import remote_control_enabled

COMMAND_STATUS_MAX_AGE = 90
STATUS_CACHE_MAX_AGE = 360


class CandyDataUpdateCoordinator(DataUpdateCoordinator[Any]):
    """Data update coordinator for Candy devices with compound state handling."""

    def __init__(
        self,
        hass: HomeAssistant,
        logger: logging.Logger,
        name: str,
        update_interval: timedelta,
        update_method: Callable[[], Any],
        client: CandyClient,
    ) -> None:
        super().__init__(
            hass,
            logger,
            name=name,
            update_interval=update_interval,
            update_method=update_method,
        )
        self.client = client
        # Only a successful read confirms reachability for remote commands.
        self.status_confirmed = False
        self.last_successful_read: datetime | None = None
        self._last_successful_read_monotonic: float | None = None
        self.wash_scheduled_start: datetime | None = None
        self.statistics_pending = False
        self._autodose_lock = asyncio.Lock()
        self._desired_detergent: bool | None = None
        self._desired_softener: bool | None = None

    def confirm_status_read(self, status: object) -> None:
        """Record a real, successfully decoded appliance status, never cache."""
        self.last_successful_read = datetime.now(UTC)
        self._last_successful_read_monotonic = time.monotonic()
        self.status_confirmed = True
        if self.client.delay_in_hours and isinstance(status, WashingMachineStatus):
            delay = status.delay_value or 0
            if status.machine_state != MachineState.DELAYED_START_PROGRAMMED:
                self.wash_scheduled_start = None
            elif self.wash_scheduled_start is None and delay > 0:
                # Whole-hour countdown values cannot refine the original start time.
                self.wash_scheduled_start = self.last_successful_read + timedelta(
                    minutes=delay
                )

    @property
    def status_age(self) -> float | None:
        """Return the elapsed seconds since the last confirmed device response."""
        if self._last_successful_read_monotonic is None:
            return None
        return time.monotonic() - self._last_successful_read_monotonic

    @property
    def status_fresh(self) -> bool:
        """Reject remote commands if an otherwise confirmed read has aged out."""
        age = self.status_age
        return (
            self.status_confirmed
            and not self.statistics_pending
            and age is not None
            and age <= COMMAND_STATUS_MAX_AGE
        )

    @property
    def autodose_available(self) -> bool:
        """Autodose changes require currently confirmed remote control."""
        return (
            self.last_update_success
            and self.status_fresh
            and remote_control_enabled(self.data)
        )

    def sync_autodose_state(self, status: Any) -> None:
        """Sync desired autodose state from fresh telemetry when no command is in flight."""
        if not self._autodose_lock.locked() and isinstance(
            status, WashingMachineStatus
        ):
            if status.detergent_on is not None:
                self._desired_detergent = bool(status.detergent_on)
            if status.softener_on is not None:
                self._desired_softener = bool(status.softener_on)

    def _resolve_target_detergent(self) -> bool:
        if self._desired_detergent is not None:
            return self._desired_detergent
        if (
            isinstance(self.data, WashingMachineStatus)
            and self.data.detergent_on is not None
        ):
            return bool(self.data.detergent_on)
        return False

    def _resolve_target_softener(self) -> bool:
        if self._desired_softener is not None:
            return self._desired_softener
        if (
            isinstance(self.data, WashingMachineStatus)
            and self.data.softener_on is not None
        ):
            return bool(self.data.softener_on)
        return False

    async def async_set_detergent_autodose(self, detergent_on: bool) -> None:
        """Set detergent autodose state."""
        await self._apply_autodose(detergent_on, None)

    async def async_set_softener_autodose(self, softener_on: bool) -> None:
        """Set softener autodose state."""
        await self._apply_autodose(None, softener_on)

    async def _apply_autodose(
        self, target_det: bool | None, target_soft: bool | None
    ) -> None:
        """Apply compound autodose state to hardware with concurrency locking."""
        async with self._autodose_lock:
            status = self.data
            if status is not None and not isinstance(status, WashingMachineStatus):
                raise ValueError("Autodose is only supported for washing machines.")
            if status is None or not self.autodose_available:
                raise HomeAssistantError(
                    "Autodose is unavailable: refresh appliance status and try again"
                )

            actual_det = (
                self._resolve_target_detergent() if target_det is None else target_det
            )
            actual_soft = (
                self._resolve_target_softener() if target_soft is None else target_soft
            )
            prior_det, prior_soft = status.detergent_on, status.softener_on
            self._desired_detergent, self._desired_softener = actual_det, actual_soft
            status.detergent_on, status.softener_on = actual_det, actual_soft
            self.async_update_listeners()

            try:
                await self.client.set_autodose(actual_det, actual_soft)
                await self.async_request_refresh()
            except Exception:
                status.detergent_on, status.softener_on = prior_det, prior_soft
                self.async_update_listeners()
                self._desired_detergent = (
                    bool(prior_det) if prior_det is not None else None
                )
                self._desired_softener = (
                    bool(prior_soft) if prior_soft is not None else None
                )
                raise


class CandyStatisticsCoordinator[StatisticsT](DataUpdateCoordinator[StatisticsT]):
    """Distinguish a fresh read from cached data, including concurrent refreshes."""

    def __init__(
        self,
        hass: HomeAssistant,
        logger: logging.Logger,
        name: str,
        update_interval: timedelta,
        update_method: Callable[[], Any],
    ) -> None:
        super().__init__(
            hass,
            logger,
            name=name,
            update_interval=update_interval,
            update_method=update_method,
        )
        self._confirmed_read: ContextVar[list[StatisticsT] | None] = ContextVar(
            "candy_confirmed_statistics", default=None
        )

    def confirm_statistics_read(self, statistics: StatisticsT) -> None:
        """Associate validated counters with the refresh that requested them."""
        if (confirmed := self._confirmed_read.get()) is not None:
            confirmed.append(statistics)

    async def async_refresh_confirmed(self) -> StatisticsT | None:
        """Return counters confirmed within this refresh, even if another poll overlaps."""
        confirmed: list[StatisticsT] = []
        token = self._confirmed_read.set(confirmed)
        try:
            await self.async_refresh()
        finally:
            self._confirmed_read.reset(token)
        return confirmed[-1] if confirmed and self.last_update_success else None


class CandyWashingStatisticsCoordinator(
    CandyStatisticsCoordinator[WashingMachineStatistics | None]
):
    """Coalesce concurrent explicit statistics requests and await the fresh read."""

    def __init__(
        self,
        hass: HomeAssistant,
        logger: logging.Logger,
        name: str,
        update_interval: timedelta,
        update_method: Callable[[], Any],
    ) -> None:
        super().__init__(hass, logger, name, update_interval, update_method)
        self._request_lock = asyncio.Lock()
        self._refresh_generation = 0
        self.statistics_prepare_rejected = False

    async def async_request_refresh(self) -> None:
        """Wait for a refresh instead of reading stale data after debouncing."""
        generation = self._refresh_generation
        async with self._request_lock:
            if generation == self._refresh_generation:
                await self.async_refresh()
                self._refresh_generation += 1

    async def async_refresh_confirmed(self) -> WashingMachineStatistics | None:
        """Start a new read after any previous explicit statistics request."""
        async with self._request_lock:
            confirmed = await super().async_refresh_confirmed()
            self._refresh_generation += 1
            return confirmed


class CandyDishwasherStatisticsCoordinator(
    CandyStatisticsCoordinator[DishwasherStatistics]
):
    """Statistics for a dishwasher, including confirmation of live reads."""
