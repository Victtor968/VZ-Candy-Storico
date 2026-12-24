"""Verify remote command guards for tumble dryers and dishwashers."""

import asyncio
from datetime import timedelta
import json
from unittest.mock import patch

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import load_fixture

from custom_components.candy.client import CandyCommandRejected
from custom_components.candy.const import (
    CONF_KEY_MODE,
    DATA_KEY_CLIENT,
    DATA_KEY_COORDINATOR,
    DATA_KEY_STATS_COORDINATOR,
    DATA_KEY_WRITE_PENDING,
    DOMAIN,
    MODE_FULL_CONTROL,
    UNIQUE_ID_DISHWASHER_START_BUTTON,
    UNIQUE_ID_DISHWASHER_STOP_BUTTON,
    UNIQUE_ID_TUMBLE_START_BUTTON,
    UNIQUE_ID_TUMBLE_STOP_BUTTON,
)

from .common import TEST_IP, init_integration
from .test_button_dishwasher import _READY, _RUNNING
from .test_write_entities_tumble_dryer import (
    _IDLE_JSON,
    _RUNNING_JSON,
    _init_dryer_full_control,
)

_STATUS_URL = f"http://{TEST_IP}/http-read.json?encrypted=0"
_WRITE_URL = f"http://{TEST_IP}/http-write.json"


async def _init_remote_button(hass, aioclient_mock, appliance, *, running=False):
    if appliance == "dryer":
        status = _RUNNING_JSON if running else _IDLE_JSON
        entry = await _init_dryer_full_control(hass, aioclient_mock, status)
        unique_id = (
            UNIQUE_ID_TUMBLE_STOP_BUTTON if running else UNIQUE_ID_TUMBLE_START_BUTTON
        )
    else:
        status = load_fixture(_RUNNING if running else _READY)
        entry = await init_integration(
            hass,
            aioclient_mock,
            status,
            statistics_response='{"statusCounters":{"s1":"51"}}',
            extra_config_data={CONF_KEY_MODE: MODE_FULL_CONTROL},
        )
        unique_id = (
            UNIQUE_ID_DISHWASHER_STOP_BUTTON
            if running
            else UNIQUE_ID_DISHWASHER_START_BUTTON
        )

    entity_id = er.async_get(hass).async_get_entity_id(
        "button", DOMAIN, unique_id.format(entry.entry_id)
    )
    assert entity_id is not None
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
    entry_data = hass.data[DOMAIN][entry.entry_id]
    assert entry_data[DATA_KEY_COORDINATOR].status_fresh
    aioclient_mock.clear_requests()
    aioclient_mock.get(_STATUS_URL, text=status)
    return entry_data, entity_id


def _writes(aioclient_mock):
    return [
        call for call in aioclient_mock.mock_calls if call[1].path == "/http-write.json"
    ]


@pytest.mark.parametrize("appliance", ["dryer", "dishwasher"])
@pytest.mark.parametrize("stale_by", ["age", "no_get"])
async def test_remote_start_blocks_old_telemetry(
    hass, aioclient_mock, freezer, appliance, stale_by
):
    entry_data, entity_id = await _init_remote_button(hass, aioclient_mock, appliance)
    coordinator = entry_data[DATA_KEY_COORDINATOR]
    if stale_by == "age":
        freezer.tick(timedelta(seconds=90, milliseconds=1))
        assert coordinator.status_confirmed
        # HA still displays the prior availability until listeners refresh.
        assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
    else:
        aioclient_mock.clear_requests()
        aioclient_mock.get(_STATUS_URL, json={"response": "NO GET"})
        await coordinator.async_refresh()
        assert not coordinator.status_confirmed

    assert coordinator.last_update_success
    assert not coordinator.status_fresh
    aioclient_mock.get(_WRITE_URL, status=200, json={"response": "SUCCESS"})

    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )

    assert not _writes(aioclient_mock)
    assert entry_data.get(DATA_KEY_WRITE_PENDING, 0) == 0
    coordinator.async_update_listeners()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    # A new successful poll restores the real command path.
    aioclient_mock.clear_requests()
    status = _IDLE_JSON if appliance == "dryer" else load_fixture(_READY)
    aioclient_mock.get(_STATUS_URL, text=status)
    aioclient_mock.get(_WRITE_URL, status=200, json={"response": "SUCCESS"})
    await coordinator.async_refresh()
    assert coordinator.status_fresh
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE

    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )
    assert len(_writes(aioclient_mock)) == 1
    assert entry_data[DATA_KEY_WRITE_PENDING] == 0


@pytest.mark.parametrize("appliance", ["dryer", "dishwasher"])
async def test_remote_start_accepts_confirmed_status_at_age_limit(
    hass, aioclient_mock, freezer, appliance
):
    entry_data, entity_id = await _init_remote_button(hass, aioclient_mock, appliance)
    coordinator = entry_data[DATA_KEY_COORDINATOR]
    freezer.tick(timedelta(seconds=90))
    assert coordinator.status_age == 90
    assert coordinator.status_fresh
    aioclient_mock.get(_WRITE_URL, status=200, json={"response": "SUCCESS"})

    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )
    assert len(_writes(aioclient_mock)) == 1
    assert entry_data[DATA_KEY_WRITE_PENDING] == 0


@pytest.mark.parametrize("appliance", ["dryer", "dishwasher"])
@pytest.mark.parametrize("rejection", ["ERROR", "NO GET"])
async def test_remote_start_reports_firmware_rejection(
    hass, aioclient_mock, appliance, rejection
):
    entry_data, entity_id = await _init_remote_button(hass, aioclient_mock, appliance)
    aioclient_mock.get(_WRITE_URL, status=200, json={"response": rejection})

    with pytest.raises(
        HomeAssistantError, match=f"rejected the write command: {rejection}"
    ) as error:
        await hass.services.async_call(
            "button", "press", {"entity_id": entity_id}, blocking=True
        )

    assert isinstance(error.value.__cause__, CandyCommandRejected)
    assert error.value.__cause__.response == rejection
    assert len(_writes(aioclient_mock)) == 1
    assert entry_data[DATA_KEY_WRITE_PENDING] == 0


@pytest.mark.parametrize("appliance", ["dryer", "dishwasher"])
@pytest.mark.parametrize("age", [91, 360], ids=["known-cache", "expired"])
async def test_remote_stop_accepts_only_recent_cached_status(
    hass, aioclient_mock, freezer, appliance, age
):
    entry_data, entity_id = await _init_remote_button(
        hass, aioclient_mock, appliance, running=True
    )
    coordinator = entry_data[DATA_KEY_COORDINATOR]
    freezer.tick(timedelta(seconds=age))
    assert not coordinator.status_fresh
    aioclient_mock.get(_WRITE_URL, status=200, json={"response": "SUCCESS"})

    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )
    assert len(_writes(aioclient_mock)) == (0 if age == 360 else 1)
    assert entry_data.get(DATA_KEY_WRITE_PENDING, 0) == 0


async def test_dishwasher_stop_waits_for_statistics(hass, aioclient_mock):
    statistics = '{"statusCounters":{"Program1":"51"}}'
    statistics_url = f"http://{TEST_IP}/http-getStatistics.json?encrypted=0"
    entry = await init_integration(
        hass,
        aioclient_mock,
        load_fixture(_RUNNING),
        statistics,
        {CONF_KEY_MODE: MODE_FULL_CONTROL},
    )
    aioclient_mock.get(_WRITE_URL, json={"response": "SUCCESS"})
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data[DATA_KEY_COORDINATOR]
    client = data[DATA_KEY_CLIENT]
    entity_id = er.async_get(hass).async_get_entity_id(
        "button", DOMAIN, UNIQUE_ID_DISHWASHER_STOP_BUTTON.format(entry.entry_id)
    )
    assert entity_id is not None
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
    assert coordinator.status_fresh
    reading = asyncio.Event()
    release = asyncio.Event()
    queued = asyncio.Event()
    fetch = client._fetch_and_decode_endpoint_unlocked
    send = client.send_command

    async def hold_statistics(url):
        if url != statistics_url:
            return await fetch(url)
        assert client._lock.locked()
        reading.set()
        await release.wait()
        return json.loads(statistics)

    async def observe_stop(command):
        queued.set()
        await send(command)

    with (
        patch.object(
            client, "_fetch_and_decode_endpoint_unlocked", side_effect=hold_statistics
        ),
        patch.object(client, "send_command", side_effect=observe_stop),
    ):
        stop_task = None
        statistics_task = asyncio.create_task(
            data[DATA_KEY_STATS_COORDINATOR].async_refresh()
        )
        try:
            await asyncio.wait_for(reading.wait(), timeout=5)
            assert data[DATA_KEY_WRITE_PENDING] == 1
            assert coordinator.statistics_pending
            assert not coordinator.status_fresh
            assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
            stop_task = asyncio.create_task(
                hass.services.async_call(
                    "button", "press", {"entity_id": entity_id}, blocking=True
                )
            )
            await asyncio.wait_for(queued.wait(), timeout=5)
            assert data[DATA_KEY_WRITE_PENDING] == 2
            assert not _writes(aioclient_mock)
        finally:
            release.set()
            await asyncio.wait_for(statistics_task, timeout=5)
            if stop_task is not None:
                await asyncio.wait_for(stop_task, timeout=5)

    writes = _writes(aioclient_mock)
    assert len(writes) == 1
    assert writes[0][1].query["Reset"] == "1"
    assert not coordinator.statistics_pending
    assert data[DATA_KEY_WRITE_PENDING] == 0
