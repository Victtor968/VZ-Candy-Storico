"""Confirmed appliance counter reads and maintenance statistics refreshes."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextvars import ContextVar
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import restore_state
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .client.model import DishwasherStatistics, WashingMachineStatistics
from .const import CONF_KEY_MAINTENANCE_LAST_FULL_CHECKUP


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


async def async_update_checkup_baseline(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    stats_coordinator: CandyWashingStatisticsCoordinator
    | CandyDishwasherStatisticsCoordinator,
    logger: logging.Logger,
) -> None:
    """Advance a maintenance baseline only from a new, confirmed counter."""
    confirmed = await stats_coordinator.async_refresh_confirmed()
    total = confirmed.total_cycles if confirmed is not None else None
    current_baseline = config_entry.data.get(CONF_KEY_MAINTENANCE_LAST_FULL_CHECKUP, 0)
    if total is not None and total > 0 and total >= current_baseline:
        new_entry_data = dict(config_entry.data)
        new_entry_data[CONF_KEY_MAINTENANCE_LAST_FULL_CHECKUP] = total
        hass.config_entries.async_update_entry(config_entry, data=new_entry_data)
        stats_coordinator.async_update_listeners()
    elif total is not None and total < current_baseline:
        logger.warning(
            "Ignoring cycle count %s lower than current baseline %s",
            total,
            current_baseline,
        )


def last_counter_state(hass: HomeAssistant, entity_id: str) -> State | None:
    """Prefer a live counter, then use the RestoreSensor data saved by HA."""
    state = hass.states.get(entity_id)
    if state is not None and state.state.isdecimal():
        return state

    restore_data = restore_state.async_get(hass)
    if (
        get_stored_state := getattr(restore_data, "async_get_stored_state", None)
    ) is None:
        # Older Core versions indexed stored states directly by entity ID.
        stored = getattr(restore_data, "last_states", {}).get(entity_id)
    else:
        stored = get_stored_state(entity_id)
    if stored is not None and stored.state.state.isdecimal():
        return stored.state
    return None
