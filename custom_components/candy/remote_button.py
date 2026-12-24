"""Shared remote command readiness and transport protection for Candy buttons."""

from __future__ import annotations

import asyncio

import aiohttp
from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from .client import CandyClient, CandyCommandRejected
from .const import CONF_KEY_INTERFACE_TYPE, DATA_KEY_WRITE_PENDING, DOMAIN
from .coordinator import STATUS_CACHE_MAX_AGE
from .helpers import command_settling_delay, remote_control_enabled


class CandyRemoteButton(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True
    _appliance_name = "appliance"
    _allow_cached_stop = False

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        config_entry: ConfigEntry,
        client: CandyClient,
    ) -> None:
        super().__init__(coordinator)
        self.config_entry = config_entry
        self.config_id = config_entry.entry_id
        self._client = client
        self._validating_transport = False

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.data is not None
            and remote_control_enabled(self.coordinator.data)
            and self._command_ready()
        )

    def _command_ready(self) -> bool:
        pending = self.hass.data[DOMAIN][self.config_id].get(DATA_KEY_WRITE_PENDING, 0)
        if self._validating_transport:
            pending -= 1  # The current command already owns one pending slot.
        if self._allow_cached_stop:
            # Stop can queue behind a statistics read, but not another write.
            age = getattr(self.coordinator, "status_age", None)
            statistics_pending = bool(
                getattr(self.coordinator, "statistics_pending", False)
            )
            return (
                age is not None
                and age < STATUS_CACHE_MAX_AGE
                and pending <= int(statistics_pending)
            )
        return pending == 0 and bool(getattr(self.coordinator, "status_fresh", False))

    def _require_available(self) -> None:
        if not self.available:
            raise HomeAssistantError(
                f"{self._appliance_name.capitalize()} command is unavailable: "
                "refresh appliance status and try again"
            )

    def _validate_queued_command(self) -> None:
        self._validating_transport = True
        try:
            self._require_available()
        finally:
            self._validating_transport = False

    async def _send_command_and_refresh(
        self, query_string: str, *, start: bool = False
    ) -> None:
        self._require_available()
        data = self.hass.data[DOMAIN][self.config_id]
        data[DATA_KEY_WRITE_PENDING] = data.get(DATA_KEY_WRITE_PENDING, 0) + 1
        self.coordinator.async_update_listeners()
        interface_type = self.config_entry.data.get(CONF_KEY_INTERFACE_TYPE, "")
        settling_delay = command_settling_delay(interface_type)
        try:
            with self._client.command_guard(self._validate_queued_command):
                if start:
                    await self._client.send_washer_start(query_string)
                else:
                    await self._client.send_command(query_string)
            await asyncio.sleep(settling_delay)
        except CandyCommandRejected as err:
            await asyncio.sleep(settling_delay)
            raise HomeAssistantError(str(err)) from err
        except aiohttp.ClientConnectorError as err:
            await asyncio.sleep(settling_delay)
            raise HomeAssistantError(
                f"Cannot connect to {self._appliance_name}. "
                "Refresh its status before trying again."
            ) from err
        except (TimeoutError, aiohttp.ClientError) as err:
            await asyncio.sleep(settling_delay)
            raise HomeAssistantError(
                f"{self._appliance_name.capitalize()} command not confirmed. "
                "Check its status before retrying."
            ) from err
        except Exception:
            await asyncio.sleep(settling_delay)
            raise
        finally:
            data[DATA_KEY_WRITE_PENDING] -= 1
            if data[DATA_KEY_WRITE_PENDING] == 0:
                await self.coordinator.async_request_refresh()
