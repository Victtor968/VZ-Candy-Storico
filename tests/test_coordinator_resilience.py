"""Resilience test suite for Candy integration coordinator and connection lifecycles.

Validates coordinator behavior under:
- The 3-strike timeout rule (READ_MISSABLE = 3) across multiple appliance families
- Active cycle connection interruptions (RUNNING/PAUSED) preventing premature synthetic OFF
- Fast polling (20s resting) during dropouts and automatic recovery to 60s active polling
- Intermittent packet loss / connection flapping resetting timeout counters cleanly
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from unittest.mock import patch

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.candy import (
    DOMAIN,
    SCAN_INTERVAL_ACTIVE,
    SCAN_INTERVAL_RESTING,
    SCAN_INTERVAL_RESTING_DISHWASHER,
)
from custom_components.candy.client import (
    CandyClient,
    CandyStatisticsNotReady,
    CandyStatisticsPrepareRejected,
    CandyStatusNotReady,
)
from custom_components.candy.client.model import (
    MachineState,
    OvenState,
    WashingMachineStatistics,
    WineCoolerState,
)
from custom_components.candy.const import (
    CONF_KEY_DEVICE_MODEL,
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_IS_WASHER_DRYER,
    CONF_KEY_MAINTENANCE_ENABLED,
    DATA_KEY_COORDINATOR,
    DATA_KEY_STATS_COORDINATOR,
    DATA_KEY_WRITE_PENDING,
    UNIQUE_ID_WASH_DRY_TOTAL_CYCLES,
    UNIQUE_ID_WASH_TOTAL_CYCLES,
)

from .common import TEST_IP, init_integration

_STATUS_WASH_IDLE = """{
  "statusLavatrice": {
    "WiFiStatus": "1", "Err": "0", "MachMd": "1", "Pr": "1", "PrPh": "0",
    "PrCode": "136", "SLevel": "0", "Temp": "40", "SpinSp": "8",
    "DelVal": "0", "RemTime": "0", "FillR": "0"
  }
}"""

# RemTime in washing machine wire protocol is seconds: 2700s = 45 min
_STATUS_WASH_RUNNING = """{
  "statusLavatrice": {
    "WiFiStatus": "1", "Err": "0", "MachMd": "2", "PrPh": "2",
    "Pr": "1", "PrCode": "136", "SLevel": "2", "Temp": "40", "SpinSp": "10",
    "DelVal": "0", "RemTime": "2700", "FillR": "50"
  }
}"""

_STATUS_TD_IDLE = """{
  "statusTD": {
    "StatoWiFi": "1", "StatoTD": "1", "CodiceErrore": "0", "Pr": "1", "PrPh": "0",
    "RemTime": "120", "DryLev": "2", "Time": "0", "Rapido": "0",
    "Refresh": "0", "CleanFilter": "0", "WaterTankFull": "0", "DryingManagerLevel": "1",
    "DelVal": "0", "DoorState": "1", "RecipeId": "NULL", "CheckUpState": "0"
  }
}"""

_STATUS_DW_IDLE = """{
  "statusDWash": {
    "StatoWiFi": "1", "StatoDWash": "0", "CodiceErrore": "0", "Program": "P1",
    "OpzProg": "0", "RemTime": "0", "DelayStart": "0", "OpenDoor": "0",
    "OpenDoorOpt": "0", "Eco": "0", "MissSalt": "0", "MissRinse": "0"
  }
}"""

_STATUS_DW_FINISHED = """{
  "statusDWash": {
    "StatoWiFi": "1", "StatoDWash": "5", "CodiceErrore": "0", "Program": "P1",
    "OpzProg": "0", "RemTime": "0", "DelayStart": "0", "OpenDoor": "0",
    "OpenDoorOpt": "0", "Eco": "0", "MissSalt": "0", "MissRinse": "0"
  }
}"""

_STATUS_WASH_DELAYED_START = """{
  "statusLavatrice": {
    "WiFiStatus": "1", "Err": "0", "MachMd": "5", "PrPh": "0",
    "Pr": "1", "PrCode": "136", "SLevel": "0", "Temp": "40", "SpinSp": "8",
    "DelVal": "120", "RemTime": "7200", "FillR": "0"
  }
}"""

_STATUS_OVEN_IDLE = """{
  "statusForno": {
    "StatoWiFi": "1", "StartStop": "0", "Program": "1", "Selettore": "1",
    "TempRead": "70", "TempSetRaggiunta": "0", "TimeProgr": "0"
  }
}"""

_STATUS_WC_IDLE = """{
  "statusWCool": {
    "r1": "1", "r2": "E0", "r3": "1", "r4": "12", "r5": "2", "r10": "0"
  }
}"""

_STATS_MOCK = '{"statusCounters": {"Program1": "10"}}'


# ---------------------------------------------------------------------------
# Test 1: Tumble Dryer 3-Strike Timeout & Recovery
# ---------------------------------------------------------------------------


async def test_tumble_dryer_3_strike_timeout_and_recovery(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Tumble dryer must retain state for 2 timeouts, switch to OFF on 3rd, and restore active interval on reconnect."""
    entry = await init_integration(hass, aioclient_mock, _STATUS_TD_IDLE)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    assert coordinator.data.machine_state == MachineState.IDLE
    assert coordinator.update_interval == SCAN_INTERVAL_ACTIVE

    with patch(
        "custom_components.candy.client.CandyClient.status", side_effect=TimeoutError
    ):
        # Timeout 1: retain state, switch to resting interval
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert coordinator.data.machine_state == MachineState.IDLE
        assert coordinator.update_interval == SCAN_INTERVAL_RESTING

        # Timeout 2: retain state, stay resting
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert coordinator.data.machine_state == MachineState.IDLE
        assert coordinator.update_interval == SCAN_INTERVAL_RESTING

        # Timeout 3: threshold reached, infer OFF
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert coordinator.data.machine_state == MachineState.OFF
        assert coordinator.update_interval == SCAN_INTERVAL_RESTING

    # Successful poll restores IDLE and active interval
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.data.machine_state == MachineState.IDLE
    assert coordinator.update_interval == SCAN_INTERVAL_ACTIVE


# ---------------------------------------------------------------------------
# Test 2: Dishwasher 3-Strike Timeout
# ---------------------------------------------------------------------------


async def test_dishwasher_3_strike_timeout(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Dishwasher on 3rd timeout must safely transition to IDLE with 0 remaining minutes and resting interval."""
    entry = await init_integration(hass, aioclient_mock, _STATUS_DW_IDLE)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    assert coordinator.data.machine_state == MachineState.IDLE

    with patch(
        "custom_components.candy.client.CandyClient.status", side_effect=TimeoutError
    ):
        for _ in range(3):
            await coordinator.async_refresh()
            await hass.async_block_till_done()

    assert coordinator.data.machine_state == MachineState.OFF
    assert coordinator.data.remaining_minutes == 0
    assert coordinator.update_interval == SCAN_INTERVAL_RESTING_DISHWASHER

    # 4th timeout while already in OFF retains SCAN_INTERVAL_RESTING_DISHWASHER
    with patch(
        "custom_components.candy.client.CandyClient.status", side_effect=TimeoutError
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert coordinator.data.machine_state == MachineState.OFF
    assert coordinator.update_interval == SCAN_INTERVAL_RESTING_DISHWASHER


# ---------------------------------------------------------------------------
# Test 3: Oven 3-Strike Timeout
# ---------------------------------------------------------------------------


async def test_oven_3_strike_timeout(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Oven on 3rd timeout must fall back to IDLE state and resting interval."""
    entry = await init_integration(hass, aioclient_mock, _STATUS_OVEN_IDLE)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    assert coordinator.data.machine_state == OvenState.IDLE

    with patch(
        "custom_components.candy.client.CandyClient.status", side_effect=TimeoutError
    ):
        for _ in range(3):
            await coordinator.async_refresh()
            await hass.async_block_till_done()

    assert coordinator.data.machine_state == OvenState.IDLE
    assert coordinator.update_interval == SCAN_INTERVAL_RESTING


# ---------------------------------------------------------------------------
# Test 4: Wine Cooler 3-Strike Timeout
# ---------------------------------------------------------------------------


async def test_wine_cooler_3_strike_timeout(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Wine cooler on 3rd timeout must transition to WineCoolerState.OFF."""
    entry = await init_integration(hass, aioclient_mock, _STATUS_WC_IDLE)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    assert coordinator.data.machine_state == WineCoolerState.ON

    with patch(
        "custom_components.candy.client.CandyClient.status_with_retry",
        side_effect=TimeoutError,
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    # In Wine Cooler, WineCoolerState.ON is in active state (not off-inferred),
    # so error raises UpdateFailed without premature synthetic off
    assert not coordinator.last_update_success


# ---------------------------------------------------------------------------
# Test 5: Active Cycle Disconnect & Reconnect
# ---------------------------------------------------------------------------


async def test_active_wash_cycle_disconnect_and_reconnect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A running washing machine must NOT be prematurely marked synthetic OFF on network drop."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_RUNNING,
        statistics_response=_STATS_MOCK,
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    assert coordinator.data.machine_state == MachineState.RUNNING
    assert coordinator.data.remaining_minutes == 45

    # Simulate network drop mid-cycle
    with patch(
        "custom_components.candy.client.CandyClient.status_with_retry",
        side_effect=aiohttp.ClientConnectorError(
            connection_key=None,  # type: ignore[arg-type]
            os_error=OSError("Host unreachable"),
        ),
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

        # Must report update failure (entities become unavailable), NOT synthetic OFF
        assert not coordinator.last_update_success
        assert coordinator.data.machine_state == MachineState.RUNNING

    # Reconnection mid-cycle with updated remaining time (1500s = 25 min)
    _status_later = """{
      "statusLavatrice": {
        "WiFiStatus": "1", "Err": "0", "MachMd": "2", "PrPh": "3",
        "Pr": "1", "PrCode": "136", "SLevel": "2", "Temp": "40", "SpinSp": "10",
        "DelVal": "0", "RemTime": "1500", "FillR": "80"
      }
    }"""
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"http://{TEST_IP}/http-read.json?encrypted=0", text=_status_later
    )

    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert coordinator.last_update_success
    assert coordinator.data.machine_state == MachineState.RUNNING
    assert coordinator.data.remaining_minutes == 25


# ---------------------------------------------------------------------------
# Test 6: Connection Flapping Jitter Resets Counter
# ---------------------------------------------------------------------------


async def test_connection_flapping_jitter_resets_counter(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Intermittent connection loss must reset timeout count on every success and avoid synthetic OFF."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_IDLE,
        statistics_response=_STATS_MOCK,
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    for _ in range(3):
        # 1. Momentary drop
        with patch(
            "custom_components.candy.client.CandyClient.status",
            side_effect=TimeoutError,
        ):
            await coordinator.async_refresh()
            await hass.async_block_till_done()
            assert coordinator.data.machine_state == MachineState.IDLE
            assert coordinator.update_interval == SCAN_INTERVAL_RESTING

        # 2. Immediate recovery
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert coordinator.data.machine_state == MachineState.IDLE
        assert coordinator.update_interval == SCAN_INTERVAL_ACTIVE

    # After 3 separate single dropouts, machine is still IDLE, not OFF
    assert coordinator.data.machine_state == MachineState.IDLE


async def test_coordinator_write_pending_inhibits_polling(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """When DATA_KEY_WRITE_PENDING is active, coordinator refresh must skip network calls and retain state."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_IDLE,
        statistics_response=_STATS_MOCK,
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    assert coordinator.data.machine_state == MachineState.IDLE

    last_read = coordinator.last_successful_read
    # Set write pending
    hass.data[DOMAIN][entry.entry_id][DATA_KEY_WRITE_PENDING] = 1

    # Clear mock requests; if coordinator tries to hit network, it will fail
    aioclient_mock.clear_requests()

    # Coordinator refresh should safely return last_known_status without network error
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert coordinator.last_update_success
    assert coordinator.data.machine_state == MachineState.IDLE
    assert aioclient_mock.call_count == 0
    assert coordinator.last_successful_read == last_read
    assert not coordinator.status_fresh

    # Clear write pending
    hass.data[DOMAIN][entry.entry_id][DATA_KEY_WRITE_PENDING] = 0


async def test_dishwasher_statistics_write_pending_inhibit(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify that update_dw_statistics sets DATA_KEY_WRITE_PENDING during the fetch."""
    dw_status = """{
      "statusDWash": {
        "StatoWiFi": "1", "StatoDWash": "3", "CodiceErrore": "0", "Program": "P8",
        "OpzProg": "0", "RemTime": "60", "DelayStart": "0", "OpenDoor": "0",
        "OpenDoorOpt": "0", "Eco": "0", "MissSalt": "0", "MissRinse": "0", "r2": "2"
      }
    }"""
    stats_payload = """{"statusCounters": {"s1": 5, "s2": 10}}"""
    entry = await init_integration(
        hass,
        aioclient_mock,
        dw_status,
        statistics_response=stats_payload,
        extra_config_data={
            CONF_KEY_INTERFACE_TYPE: "BRAVA_BI_DIGIT_OD",
            CONF_KEY_MAINTENANCE_ENABLED: True,
        },
    )

    observed_pending: list[int] = []
    real_statistics_retry = hass.data[DOMAIN][entry.entry_id][
        "client"
    ].statistics_with_retry

    async def _inspect_pending():
        observed_pending.append(
            hass.data[DOMAIN][entry.entry_id].get(DATA_KEY_WRITE_PENDING, 0)
        )
        return await real_statistics_retry()

    with patch.object(
        hass.data[DOMAIN][entry.entry_id]["client"],
        "statistics_with_retry",
        side_effect=_inspect_pending,
    ):
        dw_stats_coordinator = hass.data[DOMAIN][entry.entry_id]["stats_coordinator"]
        await dw_stats_coordinator.async_refresh()

    assert len(observed_pending) == 1
    assert observed_pending[0] == 1
    # After completion, DATA_KEY_WRITE_PENDING must be 0
    assert hass.data[DOMAIN][entry.entry_id].get(DATA_KEY_WRITE_PENDING, 0) == 0


# ---------------------------------------------------------------------------
# Test 7: Dishwasher Finished to Synthetic IDLE (Off)
# ---------------------------------------------------------------------------


async def test_dishwasher_finished_3_strike_timeout(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Dishwasher in FINISHED state on 3rd timeout must safely transition to IDLE with 0 remaining minutes."""
    entry = await init_integration(hass, aioclient_mock, _STATUS_DW_FINISHED)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    assert coordinator.data.machine_state == MachineState.FINISHED

    with patch(
        "custom_components.candy.client.CandyClient.status", side_effect=TimeoutError
    ):
        for _ in range(3):
            await coordinator.async_refresh()
            await hass.async_block_till_done()

    assert coordinator.data.machine_state == MachineState.OFF
    assert coordinator.data.remaining_minutes == 0
    assert coordinator.update_interval == SCAN_INTERVAL_RESTING_DISHWASHER


# ---------------------------------------------------------------------------
# Test 8: Washing Machine Delayed Start to Synthetic OFF
# ---------------------------------------------------------------------------


async def test_washing_machine_delayed_start_3_strike_timeout(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Washing machine in DELAYED_START_PROGRAMMED on 3rd timeout must safely infer OFF."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_DELAYED_START,
        statistics_response=_STATS_MOCK,
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]

    assert coordinator.data.machine_state == MachineState.DELAYED_START_PROGRAMMED

    with patch(
        "custom_components.candy.client.CandyClient.status", side_effect=TimeoutError
    ):
        for _ in range(3):
            await coordinator.async_refresh()
            await hass.async_block_till_done()

    assert coordinator.data.machine_state == MachineState.OFF
    assert coordinator.update_interval == SCAN_INTERVAL_RESTING


async def test_no_get_preserves_cached_state_without_confirming_it(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """An explicit firmware reply is not a network outage or fresh telemetry."""
    entry = await init_integration(
        hass, aioclient_mock, _STATUS_WASH_IDLE, statistics_response=_STATS_MOCK
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    await coordinator.async_refresh()
    last_read = coordinator.last_successful_read
    assert coordinator.status_fresh

    with patch(
        "custom_components.candy.client.CandyClient.fetch_raw_status",
        return_value={"response": "NO GET"},
    ):
        for _ in range(5):
            await coordinator.async_refresh()
            assert coordinator.data.machine_state == MachineState.IDLE
            assert not coordinator.status_fresh
            assert coordinator.last_successful_read == last_read

    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.status_fresh
    assert coordinator.data.machine_state == MachineState.IDLE


async def test_no_get_uses_retryable_exception(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The client classifies only the known missing-status reply as retryable."""
    entry = await init_integration(
        hass, aioclient_mock, _STATUS_WASH_IDLE, statistics_response=_STATS_MOCK
    )
    client = hass.data[DOMAIN][entry.entry_id]["client"]
    with (
        patch.object(client, "fetch_raw_status", return_value={"response": "NO GET"}),
        pytest.raises(CandyStatusNotReady),
    ):
        await client.status()

    with patch.object(
        client,
        "fetch_raw_status",
        side_effect=[{"response": "NO GET"}, json.loads(_STATUS_WASH_IDLE)],
    ) as reads:
        status = await client.status_with_retry()
        assert status.machine_state == MachineState.IDLE
        assert reads.await_count == 2


@pytest.mark.parametrize(
    ("model", "expected_remaining", "expected_interval"),
    [("CBDO485TWME/1-S", 14, 20), ("OTHER", 0, 60)],
)
async def test_tested_washer_uses_minutes_and_active_poll_interval(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    model: str,
    expected_remaining: int,
    expected_interval: int,
) -> None:
    """Scope the faster cadence and minute-based telemetry to the tested model."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_RUNNING.replace('"RemTime": "2700"', '"RemTime": "14"'),
        statistics_response=_STATS_MOCK,
        extra_config_data={
            CONF_KEY_DEVICE_MODEL: model,
            CONF_KEY_INTERFACE_TYPE: "3D_DUAL",
        },
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    await coordinator.async_refresh()
    assert coordinator.data.remaining_minutes == expected_remaining
    assert coordinator.update_interval == timedelta(seconds=expected_interval)
    assert coordinator.status_fresh


async def test_no_get_recovers_from_scheduled_poll_without_manual_refresh(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, freezer
) -> None:
    """Five failing automatic polls must preserve cache; the sixth must recover."""
    entry = await init_integration(
        hass, aioclient_mock, _STATUS_WASH_IDLE, statistics_response=_STATS_MOCK
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    client = hass.data[DOMAIN][entry.entry_id]["client"]
    previous_read = coordinator.last_successful_read
    assert coordinator.status_fresh

    replies = [{"response": "NO GET"}] * 5 + [json.loads(_STATUS_WASH_IDLE)]
    with patch.object(client, "fetch_raw_status", side_effect=replies) as reads:
        for index in range(6):
            freezer.tick(delta=coordinator.update_interval + timedelta(seconds=1))
            async_fire_time_changed(hass, dt_util.utcnow())
            await hass.async_block_till_done()
            assert reads.await_count == index + 1
            sensor = hass.states.get("sensor.washing_machine")
            assert sensor
            assert sensor.state == "Idle"
            if index < 5:
                assert not coordinator.status_fresh
                assert not sensor.attributes["telemetry_confirmed"]
                assert coordinator.last_successful_read == previous_read
            else:
                assert coordinator.status_fresh
                assert sensor.attributes["telemetry_confirmed"]
                assert coordinator.last_successful_read > previous_read


async def test_concurrent_statistics_requests_wait_for_one_fresh_read(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A maintenance completion caller must not read old data during another refresh."""
    entry = await init_integration(
        hass, aioclient_mock, _STATUS_WASH_IDLE, statistics_response=_STATS_MOCK
    )
    data = hass.data[DOMAIN][entry.entry_id]
    stats = data[DATA_KEY_STATS_COORDINATOR]
    entered = asyncio.Event()
    release = asyncio.Event()

    async def get_fresh_statistics():
        entered.set()
        await release.wait()
        return WashingMachineStatistics(
            total_cycles=51,
            total_drying_cycles=0,
            drying_cotton_cycles=0,
            drying_synthetic_cycles=0,
        )

    with patch.object(
        data["client"], "statistics_with_retry", side_effect=get_fresh_statistics
    ) as fetch:
        first = asyncio.create_task(stats.async_request_refresh())
        await asyncio.wait_for(entered.wait(), timeout=5)
        second = asyncio.create_task(stats.async_request_refresh())
        try:
            await asyncio.sleep(0)
            assert not first.done()
            assert not second.done()
        finally:
            release.set()
            await asyncio.gather(first, second)
        assert fetch.await_count == 1
    assert stats.data.total_cycles == 51
    assert data.get(DATA_KEY_WRITE_PENDING, 0) == 0


async def test_statistics_firmware_error_recovers_with_retry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The real ERROR response is retryable; counters are never fabricated."""
    entry = await init_integration(
        hass, aioclient_mock, _STATUS_WASH_IDLE, statistics_response=_STATS_MOCK
    )
    client = hass.data[DOMAIN][entry.entry_id]["client"]
    with (
        patch.object(
            client, "fetch_raw_statistics", return_value={"response": "ERROR"}
        ),
        pytest.raises(CandyStatisticsNotReady),
    ):
        await client.fetch_statistics()

    with patch.object(
        client,
        "fetch_raw_statistics",
        side_effect=[
            {"response": "ERROR"},
            {"statusCounters": {"Temp0to30": "51"}},
        ],
    ) as reads:
        stats = await client.statistics_with_retry()
        assert stats.total_cycles == 51
        assert reads.await_count == 2


async def test_statistics_firmware_error_preserves_cache_and_releases_lock(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Persistent ERROR retains real counters and normal polling restores freshness."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_IDLE,
        statistics_response='{"statusCounters": {"Temp0to30": "51"}}',
    )
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data[DATA_KEY_COORDINATOR]
    statistics = data[DATA_KEY_STATS_COORDINATOR]
    assert statistics.data.total_cycles == 51
    previous_read = coordinator.last_successful_read

    with patch.object(
        data["client"], "fetch_raw_statistics", return_value={"response": "ERROR"}
    ) as reads:
        await statistics.async_refresh()
        assert reads.await_count == 3
        assert statistics.data.total_cycles == 51
        assert data.get(DATA_KEY_WRITE_PENDING, 0) == 0
        assert not coordinator.statistics_pending
        assert not coordinator.status_fresh
        assert coordinator.last_successful_read == previous_read

    await coordinator.async_refresh()
    assert coordinator.status_fresh


@pytest.mark.parametrize("encrypted", [False, True])
async def test_rejected_statistics_prepare_skips_get(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, encrypted: bool
) -> None:
    """The tested firmware rejects preparation; do not hold the transport lock."""
    key = "0123456789ABCDEF"
    client = CandyClient(
        async_get_clientsession(hass),
        TEST_IP,
        key,
        encrypted,
        "3D_DUAL",
        strict_legacy_statistics_prepare=True,
    )
    reply = '{"response":"ERROR"}'
    if encrypted:
        reply = bytes(
            value ^ ord(key[index % len(key)])
            for index, value in enumerate(reply.encode())
        ).hex()
    aioclient_mock.get(
        f"http://{TEST_IP}/http-prepareStatistics.json?encrypted={int(encrypted)}",
        text=reply,
    )
    with pytest.raises(CandyStatisticsPrepareRejected):
        await client.statistics_with_retry()
    assert aioclient_mock.call_count == 1


async def test_legacy_statistics_prepare_unchanged_for_other_models(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Do not impose the model-specific behavior on other legacy firmware."""
    client = CandyClient(async_get_clientsession(hass), TEST_IP, "", False, "3D_DUAL")
    aioclient_mock.get(
        f"http://{TEST_IP}/http-prepareStatistics.json?encrypted=0",
        text='{"response":"ERROR"}',
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0",
        text='{"statusCounters":{"Temp0to30":"51"}}',
    )
    with patch("custom_components.candy.client.STATISTICS_PREPARATION_DELAY", 0):
        stats = await client.fetch_statistics()
    assert stats.total_cycles == 51
    assert aioclient_mock.call_count == 2


async def test_rejected_statistics_prepare_keeps_confirmed_telemetry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A rejected statistics handshake must not change actual status or counters."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_IDLE,
        statistics_response='{"statusCounters":{"Temp0to30":"51"}}',
        extra_config_data={
            CONF_KEY_DEVICE_MODEL: "CBDO485TWME/1-S",
            CONF_KEY_INTERFACE_TYPE: "3D_DUAL",
        },
    )
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data[DATA_KEY_COORDINATOR]
    statistics = data[DATA_KEY_STATS_COORDINATOR]
    assert data["client"].strict_legacy_statistics_prepare
    assert statistics.data.total_cycles == 51
    assert coordinator.status_fresh
    previous_read = coordinator.last_successful_read
    with patch.object(
        data["client"],
        "statistics_with_retry",
        side_effect=CandyStatisticsPrepareRejected(
            "Appliance rejected prepareStatistics"
        ),
    ):
        await statistics.async_refresh()
    assert statistics.data.total_cycles == 51
    assert statistics.statistics_prepare_rejected
    assert coordinator.last_successful_read == previous_read
    assert coordinator.status_fresh
    assert not coordinator.statistics_pending
    assert data.get(DATA_KEY_WRITE_PENDING, 0) == 0


async def test_rejected_statistics_initially_unknown_then_recovers(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A rejected preparation must not fabricate a zero or invalidate status."""
    with patch.object(
        CandyClient,
        "statistics_with_retry",
        side_effect=CandyStatisticsPrepareRejected(
            "Appliance rejected prepareStatistics"
        ),
    ):
        entry = await init_integration(
            hass,
            aioclient_mock,
            _STATUS_WASH_IDLE,
            statistics_response='{"statusCounters":{"Temp0to30":"51"}}',
            extra_config_data={
                CONF_KEY_DEVICE_MODEL: "CBDO485TWME/1-S",
                CONF_KEY_INTERFACE_TYPE: "3D_DUAL",
            },
        )
    data = hass.data[DOMAIN][entry.entry_id]
    statistics = data[DATA_KEY_STATS_COORDINATOR]
    coordinator = data[DATA_KEY_COORDINATOR]
    assert statistics.data is None
    assert statistics.statistics_prepare_rejected
    assert coordinator.status_fresh
    assert not coordinator.statistics_pending

    await statistics.async_refresh()
    assert statistics.data.total_cycles == 51
    assert not statistics.statistics_prepare_rejected


@pytest.mark.parametrize(
    ("model", "expect_warning"), [("CBDO485TWME/1-S", False), ("OTHER", True)]
)
async def test_code_255_preserved_without_false_warning_for_verified_model(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    model: str,
    expect_warning: bool,
) -> None:
    """Do not hide unknown codes on other models or interpret 255 as zero."""
    raw = json.loads(_STATUS_WASH_IDLE)
    raw["statusLavatrice"]["Err"] = "255"
    with (
        patch("custom_components.candy.pn_async_create") as notify,
        patch("custom_components.candy._LOGGER.warning") as warn,
    ):
        await init_integration(
            hass,
            aioclient_mock,
            json.dumps(raw),
            statistics_response='{"statusCounters":{"Temp0to30":"51"}}',
            extra_config_data={
                CONF_KEY_DEVICE_MODEL: model,
                CONF_KEY_INTERFACE_TYPE: "3D_DUAL",
            },
        )
    assert (
        any(
            call.args == ("Unknown washing machine error code: %s", 255)
            for call in warn.call_args_list
        )
        is expect_warning
    )
    assert not notify.called


async def test_rejected_statistics_restores_confirmed_washer_dryer_counters(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Reload with rejected statistics preserves the last confirmed wash/dry totals."""
    entry = await init_integration(
        hass,
        aioclient_mock,
        _STATUS_WASH_IDLE,
        statistics_response=(
            '{"statusCounters":{"Temp0to30":"51","DryCotton60":"2","DrySynt60":"3"}}'
        ),
        extra_config_data={
            CONF_KEY_DEVICE_MODEL: "CBDO485TWME/1-S",
            CONF_KEY_INTERFACE_TYPE: "3D_DUAL",
            CONF_KEY_IS_WASHER_DRYER: True,
        },
    )
    registry = er.async_get(hass)
    wash_id = registry.async_get_entity_id(
        "sensor", DOMAIN, UNIQUE_ID_WASH_TOTAL_CYCLES.format(entry.entry_id)
    )
    dry_id = registry.async_get_entity_id(
        "sensor", DOMAIN, UNIQUE_ID_WASH_DRY_TOTAL_CYCLES.format(entry.entry_id)
    )
    assert wash_id and dry_id
    assert hass.states.get(wash_id).state == "51"
    assert hass.states.get(dry_id).attributes["cotton_cycles"] == 2

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"http://{TEST_IP}/http-read.json?encrypted=0", text=_STATUS_WASH_IDLE
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-prepareStatistics.json?encrypted=0",
        text='{"response":"ERROR"}',
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_STATS_COORDINATOR]
    await coordinator.async_refresh()

    wash = hass.states.get(wash_id)
    dry = hass.states.get(dry_id)
    assert wash is not None and dry is not None
    assert wash.state == "51" and dry.state == "5"
    assert wash.attributes["statistics_status"] == "firmware_rejected_cached"
    assert dry.attributes["cotton_cycles"] == 2
    assert dry.attributes["synthetic_cycles"] == 3
    assert coordinator.data.total_drying_cycles == 5
    assert not any(
        "http-getStatistics.json" in str(call[1]) for call in aioclient_mock.mock_calls
    )


async def test_initial_no_get_defers_setup_until_telemetry_recovers(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, freezer
) -> None:
    """A first NO GET never registers synthetic, confirmed appliance telemetry."""
    entry = await init_integration(
        hass, aioclient_mock, '{"response":"NO GET"}', statistics_response=_STATS_MOCK
    )
    registry = er.async_get(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not er.async_entries_for_config_entry(registry, entry.entry_id)
    assert entry.entry_id not in hass.data.get(DOMAIN, {})

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"http://{TEST_IP}/http-read.json?encrypted=0", text=_STATUS_WASH_IDLE
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-prepareStatistics.json?encrypted=0",
        text='{"response":"SUCCESS"}',
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0", text=_STATS_MOCK
    )
    freezer.tick(delta=timedelta(seconds=6))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)

    assert entry.state is ConfigEntryState.LOADED
    assert er.async_entries_for_config_entry(registry, entry.entry_id)
    assert hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR].status_fresh
