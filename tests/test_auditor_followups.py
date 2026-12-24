"""Additional regressions for the defects reproduced by HA Code Auditor."""

import asyncio
from datetime import timedelta
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant import config_entries, data_entry_flow
from homeassistant.const import CONF_IP_ADDRESS
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant.common import MockConfigEntry, load_fixture

from custom_components.candy.client import Encryption
from custom_components.candy.client.model import (
    DishwasherStatistics,
    WashingMachineStatus,
)
from custom_components.candy.const import (
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_MAINTENANCE_LAST_FULL_CHECKUP,
    CONF_KEY_MODE,
    DATA_KEY_CLIENT,
    DATA_KEY_COORDINATOR,
    DATA_KEY_STATS_COORDINATOR,
    DATA_KEY_WRITE_PENDING,
    DOMAIN,
    MODE_READ_ONLY,
)
from custom_components.candy.coordinator import CandyDishwasherStatisticsCoordinator
from custom_components.candy.diagnostics import async_get_config_entry_diagnostics

from .common import TEST_IP, init_integration
from .test_auditor_acceptance import CANARY, IP, client
from .test_full_checkup_lifecycle import _RUNNING_CHECKUP_JSON
from .test_remote_button_guards import _WRITE_URL, _init_remote_button, _writes


@pytest.mark.parametrize("condition", ["fresh", "remote_disabled", "open_door"])
async def test_transport_revalidates_current_state(hass, aioclient_mock, condition):
    data, entity_id = await _init_remote_button(hass, aioclient_mock, "dishwasher")
    client = data[DATA_KEY_CLIENT]
    coordinator = data[DATA_KEY_COORDINATOR]
    aioclient_mock.get(_WRITE_URL, status=200, json={"response": "SUCCESS"})
    entered = asyncio.Event()
    original_send = client.send_command

    async def observe_send(command):
        entered.set()
        await original_send(command)

    with patch.object(client, "send_command", side_effect=observe_send):
        async with client._lock:
            task = asyncio.create_task(
                hass.services.async_call(
                    "button", "press", {"entity_id": entity_id}, blocking=True
                )
            )
            await asyncio.wait_for(entered.wait(), timeout=2)
            assert not _writes(aioclient_mock)
            if condition == "remote_disabled":
                coordinator.data.remote_control = False
            elif condition == "open_door":
                coordinator.data.door_open = True
            assert coordinator.status_fresh
        if condition == "fresh":
            await task
        else:
            with pytest.raises(HomeAssistantError, match="command is unavailable"):
                await task
    assert len(_writes(aioclient_mock)) == (1 if condition == "fresh" else 0)
    assert data.get(DATA_KEY_WRITE_PENDING, 0) == 0


@pytest.mark.parametrize(
    "registers",
    [
        {"StatoDWash": "255"},
        {"OpenDoor": "invalid"},
        {"StatoDWash": "6", "r2": "5"},
        {"r2": "invalid"},
        {"CodiceErrore": "E3"},
    ],
)
async def test_dishwasher_invalid_ready_telemetry(hass, aioclient_mock, registers):
    data, entity_id = await _init_remote_button(hass, aioclient_mock, "dishwasher")
    payload = json.loads(load_fixture("dishwasher/remote_ready.json"))
    payload["statusDWash"].update(registers)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"http://{TEST_IP}/http-read.json?encrypted=0", json=payload)
    await data[DATA_KEY_COORDINATOR].async_refresh()
    assert hass.states.get(entity_id).state == "unavailable"
    # HA may skip unavailable entities at the service layer. The transport must
    # stay untouched even when a caller invokes the entity directly.
    button = hass.data["button"].get_entity(entity_id)
    assert button is not None
    with pytest.raises(HomeAssistantError, match="command is unavailable"):
        await button.async_press()
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )
    assert not _writes(aioclient_mock)


async def test_duplicate_in_progress_flow(hass):
    with (
        patch(
            "custom_components.candy.config_flow.detect_encryption",
            new_callable=AsyncMock,
            return_value=(Encryption.NO_ENCRYPTION, None),
        ),
        patch(
            "custom_components.candy.config_flow.CandyClient.status",
            new_callable=AsyncMock,
            return_value=WashingMachineStatus.from_json(
                json.loads(_RUNNING_CHECKUP_JSON)["statusLavatrice"]
            ),
        ),
        patch(
            "custom_components.candy.config_flow.CandyClient.statistics_with_retry",
            new_callable=AsyncMock,
        ),
    ):
        first = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_IP_ADDRESS: IP},
        )
        assert first["type"] == data_entry_flow.FlowResultType.FORM
        assert first["step_id"] == "mode"
        second = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_IP_ADDRESS: IP},
        )
        assert second["type"] == data_entry_flow.FlowResultType.ABORT
        assert second["reason"] == "already_configured"


@pytest.mark.parametrize("success", [True, False])
async def test_dishwasher_checkup_baseline_only_from_live_statistics(
    hass, aioclient_mock, success
):
    raw = json.loads(load_fixture("dishwasher/remote_ready.json"))
    raw["statusDWash"]["CheckUp"] = "1"
    key = CONF_KEY_MAINTENANCE_LAST_FULL_CHECKUP
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(raw),
        statistics_response='{"statusCounters":{"s1":"51"}}',
        extra_config_data={
            CONF_KEY_MODE: MODE_READ_ONLY,
            CONF_KEY_INTERFACE_TYPE: "DW_BRAVA",
            key: 40,
        },
    )
    data = hass.data[DOMAIN][entry.entry_id]
    statistics = data[DATA_KEY_STATS_COORDINATOR]
    assert statistics.data.total_cycles == 51
    raw["statusDWash"]["CheckUp"] = "2"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"http://{TEST_IP}/http-read.json?encrypted=0", json=raw)
    aioclient_mock.get(
        f"http://{TEST_IP}/http-prepareStatistics.json?encrypted=0",
        json={"response": "SUCCESS"},
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0",
        status=200 if success else 503,
        text='{"statusCounters":{"s1":"52"}}' if success else "",
    )
    await data[DATA_KEY_COORDINATOR].async_refresh()
    await hass.async_block_till_done()
    assert entry.data[key] == (52 if success else 40)
    assert statistics.data.total_cycles == (52 if success else 51)
    assert not _writes(aioclient_mock)


async def test_confirmed_statistics_are_scoped_to_the_request(hass):
    """An overlapping successful read cannot confirm another cached result."""
    first_entered = asyncio.Event()
    release_first = asyncio.Event()
    first_value = DishwasherStatistics(total_cycles=40)
    fresh_value = DishwasherStatistics(total_cycles=51)
    calls = 0

    async def update():
        nonlocal calls
        calls += 1
        if calls == 1:
            first_entered.set()
            await release_first.wait()
            return first_value
        coordinator.confirm_statistics_read(fresh_value)
        return fresh_value

    coordinator = CandyDishwasherStatisticsCoordinator(
        hass,
        logging.getLogger(__name__),
        "audit-scoped-statistics",
        timedelta(hours=1),
        update,
    )
    first = asyncio.create_task(coordinator.async_refresh_confirmed())
    try:
        await asyncio.wait_for(first_entered.wait(), timeout=2)
        # Exercise the read callback in a separate task, independently of HA's
        # version-specific coordinator serialization.
        assert await asyncio.create_task(update()) == fresh_value
    finally:
        release_first.set()
    assert await first is None
    assert await coordinator.async_refresh_confirmed() == fresh_value


@pytest.mark.parametrize("endpoint", ["http-read.json", "http-write.json"])
async def test_http_failure_does_not_expose_raw_response(
    hass, aioclient_mock, endpoint
):
    aioclient_mock.get(f"http://{IP}/{endpoint}", status=503, text=CANARY)
    c = client(hass)
    with pytest.raises(ValueError, match="HTTP 503") as failure:
        if endpoint == "http-read.json":
            await c.status()
        else:
            await c.send_command("Write=1")
    assert CANARY not in str(failure.value)
    assert IP not in str(failure.value)


async def test_diagnostics_nested_free_text_and_metadata_are_redacted(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_IP_ADDRESS: IP})
    entry.add_to_hass(hass)
    transport = MagicMock()
    transport.fetch_all_endpoints = AsyncMock(
        return_value={
            "http-read.json": {
                "statusLavatrice": {"MachMd": "1", "extra": [{"note": CANARY}, "3"]}
            },
            "http-getStatistics.json": {"error": CANARY},
        }
    )
    hass.data[DOMAIN] = {entry.entry_id: {DATA_KEY_CLIENT: transport}}
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert CANARY not in json.dumps(result, default=str)
    registers = result["endpoints"]["http-read.json"]["statusLavatrice"]
    assert registers["MachMd"] == "1"
    assert registers["extra"] == [{"note": "**REDACTED**"}, "3"]
    assert result["endpoints"]["http-getStatistics.json"]["error"] == "**REDACTED**"
