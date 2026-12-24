"""Freshness must be checked after waiting in the actual client transport queue."""

import asyncio
from contextlib import suppress
from datetime import timedelta
from unittest.mock import patch

from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.candy.const import (
    DATA_KEY_CLIENT,
    DATA_KEY_COORDINATOR,
    DATA_KEY_WRITE_PENDING,
)

from .test_remote_button_guards import _WRITE_URL, _init_remote_button, _writes


async def test_queued_start_revalidates_status_before_transport(
    hass, aioclient_mock, freezer
):
    data, entity_id = await _init_remote_button(hass, aioclient_mock, "dishwasher")
    c = data[DATA_KEY_CLIENT]
    coordinator = data[DATA_KEY_COORDINATOR]
    aioclient_mock.get(_WRITE_URL, status=200, json={"response": "SUCCESS"})
    freezer.tick(timedelta(seconds=89))
    assert coordinator.status_fresh
    entered = asyncio.Event()
    real_send = c.send_command

    async def observed_send(command):
        entered.set()
        await real_send(command)

    with patch.object(c, "send_command", side_effect=observed_send):
        async with c._lock:
            task = asyncio.create_task(
                hass.services.async_call(
                    "button", "press", {"entity_id": entity_id}, blocking=True
                )
            )
            signal = asyncio.create_task(entered.wait())
            done, _ = await asyncio.wait(
                {task, signal}, timeout=2, return_when=asyncio.FIRST_COMPLETED
            )
            if signal not in done:
                signal.cancel()
                if task.done():
                    task.result()
                else:
                    task.cancel()
                pytest.fail("Fixture never entered send_command")
            assert data.get(DATA_KEY_WRITE_PENDING, 0) > 0
            assert not _writes(aioclient_mock)
            freezer.tick(timedelta(seconds=2))
            assert not coordinator.status_fresh
        with suppress(HomeAssistantError):
            await task
    assert not _writes(aioclient_mock), "Start transmitted after the freshness deadline"
