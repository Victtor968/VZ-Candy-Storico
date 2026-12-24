"""Regression tests for findings 2–5 and a characterization of the deferred point 6."""

import asyncio
from datetime import timedelta
import json
from unittest.mock import patch

from homeassistant import config_entries, data_entry_flow
from homeassistant.const import CONF_IP_ADDRESS, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.candy.button import WashStopButton
from custom_components.candy.client.model import MachineState, WashingMachineStatus
from custom_components.candy.config_flow import Encryption
from custom_components.candy.const import (
    CONF_KEY_CBDO485TWME_COMPATIBILITY,
    CONF_KEY_DEVICE_MODEL,
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_IS_WASHER_DRYER,
    CONF_KEY_MAINTENANCE_ENABLED,
    CONF_KEY_MODE,
    CONF_KEY_PROGRAMS,
    DATA_KEY_CLIENT,
    DATA_KEY_COORDINATOR,
    DATA_KEY_STATS_COORDINATOR,
    DATA_KEY_WRITE_PENDING,
    DOMAIN,
    MODE_FULL_CONTROL,
    MODE_READ_ONLY,
    UNIQUE_ID_WASH_DETERGENT_AUTODOSE,
    UNIQUE_ID_WASH_REMAINING_TIME,
    UNIQUE_ID_WASH_SOFTENER_AUTODOSE,
    UNIQUE_ID_WASH_STOP_BUTTON,
    UNIQUE_ID_WASH_TOTAL_CYCLES,
    UNIQUE_ID_WASHING_MACHINE,
)
from custom_components.candy.coordinator import STATUS_CACHE_MAX_AGE

from .common import TEST_IP, init_integration

_STATUS_URL = f"http://{TEST_IP}/http-read.json?encrypted=0"
_PREPARE_URL = f"http://{TEST_IP}/http-prepareStatistics.json?encrypted=0"
_STATISTICS_URL = f"http://{TEST_IP}/http-getStatistics.json?encrypted=0"
_WRITE_URL = f"http://{TEST_IP}/http-write.json"
_INITIAL_STATISTICS = '{"statusCounters":{"Temp0to30":"51"}}'
_CBDO = {
    CONF_KEY_DEVICE_MODEL: "CBDO485TWME/1-S",
    CONF_KEY_INTERFACE_TYPE: "3D_DUAL",
    CONF_KEY_IS_WASHER_DRYER: True,
}
_FULL_CONTROL = {CONF_KEY_MODE: MODE_FULL_CONTROL, CONF_KEY_PROGRAMS: []}


def _status(mode: int, *, remaining: int = 0) -> dict:
    return {
        "statusLavatrice": {
            "MachMd": str(mode),
            "WiFiStatus": "1",
            "Err": "0",
            "Pr": "1",
            "PrPh": "2" if mode == 2 else "0",
            "PrCode": "136",
            "Temp": "40",
            "SpinSp": "8",
            "RemTime": str(remaining),
            "Det": "0",
            "Soft": "1",
        }
    }


def _get_state(
    hass: HomeAssistant, platform: str, unique_id: str, entry_id: str
) -> State:
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, unique_id.format(entry_id)
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return state


@pytest.mark.parametrize(
    ("unique_id", "service", "starting_state", "detergent", "softener"),
    [
        (UNIQUE_ID_WASH_DETERGENT_AUTODOSE, "turn_on", "off", "1", "1"),
        (UNIQUE_ID_WASH_SOFTENER_AUTODOSE, "turn_off", "on", "0", "0"),
    ],
    ids=["detergent", "softener"],
)
@pytest.mark.parametrize("stale_by", ["age", "no_get", "remote_off"])
async def test_point_2_autodose_requires_fresh_remote_status(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer,
    stale_by: str,
    unique_id: str,
    service: str,
    starting_state: str,
    detergent: str,
    softener: str,
) -> None:
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(_status(1)),
        _INITIAL_STATISTICS,
        _FULL_CONTROL | {CONF_KEY_INTERFACE_TYPE: "red_devil_axi_ad"},
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    assert coordinator.status_fresh

    if stale_by == "age":
        freezer.tick(timedelta(seconds=91))
        assert coordinator.status_confirmed
    else:
        aioclient_mock.clear_requests()
        reply = {"response": "NO GET"}
        if stale_by == "remote_off":
            reply = _status(1)
            reply["statusLavatrice"]["WiFiStatus"] = "0"
        aioclient_mock.get(_STATUS_URL, json=reply)
        await coordinator.async_refresh()

    coordinator.async_update_listeners()
    assert coordinator.status_fresh == (stale_by == "remote_off")
    assert coordinator.last_update_success
    assert coordinator.data.remote_control == (stale_by != "remote_off")
    state = _get_state(hass, "switch", unique_id, entry.entry_id)
    assert state.state == STATE_UNAVAILABLE
    initial = (coordinator.data.detergent_on, coordinator.data.softener_on)
    change = (
        coordinator.async_set_detergent_autodose
        if unique_id == UNIQUE_ID_WASH_DETERGENT_AUTODOSE
        else coordinator.async_set_softener_autodose
    )
    with pytest.raises(HomeAssistantError, match="Autodose is unavailable"):
        await change(service == "turn_on")
    assert (coordinator.data.detergent_on, coordinator.data.softener_on) == initial
    assert all(
        url.path != "/http-write.json" for _, url, *_ in aioclient_mock.mock_calls
    )

    aioclient_mock.clear_requests()
    aioclient_mock.get(_STATUS_URL, json=_status(1))
    aioclient_mock.get(_WRITE_URL, json={"response": "SUCCESS"})
    await coordinator.async_refresh()
    fresh_state = _get_state(hass, "switch", unique_id, entry.entry_id)
    assert fresh_state.state == starting_state
    await hass.services.async_call(
        "switch", service, {"entity_id": fresh_state.entity_id}, blocking=True
    )

    writes = [
        url
        for _, url, *_ in aioclient_mock.mock_calls
        if url.path == "/http-write.json"
    ]
    assert len(writes) == 1
    assert writes[0].query["SetDet"] == detergent
    assert writes[0].query["SetSoft"] == softener


@pytest.mark.parametrize(
    ("missing", "entity_unique_id", "detergent", "softener"),
    [
        ("Soft", UNIQUE_ID_WASH_DETERGENT_AUTODOSE, "1", "0"),
        ("Det", UNIQUE_ID_WASH_SOFTENER_AUTODOSE, "0", "1"),
    ],
    ids=["unknown-softener", "unknown-detergent"],
)
async def test_point_2_autodose_does_not_enable_an_unreported_channel(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    missing: str,
    entity_unique_id: str,
    detergent: str,
    softener: str,
) -> None:
    raw_status = _status(1)
    raw_status["statusLavatrice"]["Soft"] = "0"
    del raw_status["statusLavatrice"][missing]
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(raw_status),
        _INITIAL_STATISTICS,
        _FULL_CONTROL | {CONF_KEY_INTERFACE_TYPE: "red_devil_axi_ad"},
    )
    state = _get_state(hass, "switch", entity_unique_id, entry.entry_id)
    assert state.state == "off"

    aioclient_mock.get(_WRITE_URL, json={"response": "SUCCESS"})
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": state.entity_id}, blocking=True
    )

    (write,) = (
        url
        for _, url, *_ in aioclient_mock.mock_calls
        if url.path == "/http-write.json"
    )
    assert write.query["SetDet"] == detergent
    assert write.query["SetSoft"] == softener


async def test_point_2_queued_autodose_rechecks_status_before_writing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, freezer
) -> None:
    entry = await init_integration(
        hass, aioclient_mock, json.dumps(_status(1)), _INITIAL_STATISTICS
    )
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    started = asyncio.Event()

    async def turn_on_detergent() -> None:
        started.set()
        await coordinator.async_set_detergent_autodose(True)

    assert coordinator.autodose_available
    async with coordinator._autodose_lock:
        task = asyncio.create_task(turn_on_detergent())
        await asyncio.wait_for(started.wait(), timeout=5)
        assert not task.done()
        freezer.tick(timedelta(seconds=91))

    with pytest.raises(HomeAssistantError, match="Autodose is unavailable"):
        await task
    assert not coordinator.data.detergent_on
    assert all(
        url.path != "/http-write.json" for _, url, *_ in aioclient_mock.mock_calls
    )


@pytest.mark.parametrize("stale_by", ["age", "no_get", "statistics"])
async def test_point_3_stop_accepts_recent_cached_status_and_waits_for_statistics(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer,
    stale_by: str,
) -> None:
    running = _status(2, remaining=49)
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(running),
        _INITIAL_STATISTICS,
        _FULL_CONTROL | _CBDO,
    )
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator, client = data[DATA_KEY_COORDINATOR], data[DATA_KEY_CLIENT]
    button = WashStopButton(coordinator, entry, client)
    button.hass = hass
    assert button.available

    started = asyncio.Event()
    queued = asyncio.Event()
    release = asyncio.Event()
    real_fetch = client._fetch_and_decode_endpoint_unlocked
    real_send = client.send_command

    async def hold_statistics(url):
        if url != _STATISTICS_URL:
            return await real_fetch(url)
        assert client._lock.locked()
        started.set()
        await release.wait()
        return json.loads(_INITIAL_STATISTICS)

    async def observe_stop(query):
        queued.set()
        await real_send(query)

    with (
        patch.object(
            client, "_fetch_and_decode_endpoint_unlocked", side_effect=hold_statistics
        ),
        patch.object(client, "send_command", side_effect=observe_stop),
    ):
        stats_task = None
        stop_task = None
        try:
            if stale_by == "age":
                freezer.tick(timedelta(seconds=91))
                coordinator.async_update_listeners()
            elif stale_by == "no_get":
                aioclient_mock.clear_requests()
                aioclient_mock.get(_STATUS_URL, json={"response": "NO GET"})
                await coordinator.async_refresh()
            else:
                stats_task = asyncio.create_task(
                    data[DATA_KEY_STATS_COORDINATOR].async_request_refresh()
                )
                await asyncio.wait_for(started.wait(), timeout=5)
                assert coordinator.statistics_pending
                assert data[DATA_KEY_WRITE_PENDING] == 1

            assert coordinator.data.machine_state == MachineState.RUNNING
            assert coordinator.data.remote_control
            assert not coordinator.status_fresh
            assert button.available
            state = _get_state(
                hass, "button", UNIQUE_ID_WASH_STOP_BUTTON, entry.entry_id
            )
            assert state.state != STATE_UNAVAILABLE
            aioclient_mock.get(_WRITE_URL, json={"response": "SUCCESS"})
            stop_task = asyncio.create_task(
                hass.services.async_call(
                    "button", "press", {"entity_id": state.entity_id}, blocking=True
                )
            )
            await asyncio.wait_for(queued.wait(), timeout=5)
            if stats_task is not None:
                assert data[DATA_KEY_WRITE_PENDING] == 2
                assert not button.available
                assert all(
                    url.path != "/http-write.json"
                    for _, url, *_ in aioclient_mock.mock_calls
                )
        finally:
            release.set()
            for task in (stats_task, stop_task):
                if task is not None:
                    await asyncio.wait_for(task, timeout=5)

    writes = [
        url
        for _, url, *_ in aioclient_mock.mock_calls
        if url.path == "/http-write.json"
    ]
    assert len(writes) == 1
    assert writes[0].query["StSt"] == "0"


@pytest.mark.parametrize(
    "blocked_by", ["remote_off", "expired_status", "another_write"]
)
async def test_point_3_stop_keeps_remote_and_other_write_guards(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer,
    blocked_by: str,
) -> None:
    status = _status(2, remaining=49)
    if blocked_by == "remote_off":
        status["statusLavatrice"]["WiFiStatus"] = "0"
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(status),
        _INITIAL_STATISTICS,
        _FULL_CONTROL | _CBDO,
    )
    data = hass.data[DOMAIN][entry.entry_id]
    button = WashStopButton(data[DATA_KEY_COORDINATOR], entry, data[DATA_KEY_CLIENT])
    button.hass = hass
    if blocked_by == "expired_status":
        freezer.tick(timedelta(seconds=STATUS_CACHE_MAX_AGE))
    if blocked_by == "another_write":
        data[DATA_KEY_WRITE_PENDING] = 1

    assert not button.available
    with pytest.raises(HomeAssistantError, match="Washer command is unavailable"):
        await button.async_press()
    assert all(
        url.path != "/http-write.json" for _, url, *_ in aioclient_mock.mock_calls
    )


@pytest.mark.parametrize("selected", [False, True])
async def test_point_4_read_only_cbdo_model_choice_applies_without_cloud(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, selected: bool
) -> None:
    aioclient_mock.get(_STATUS_URL, json=_status(2, remaining=49))
    aioclient_mock.get(_PREPARE_URL, json={"response": "SUCCESS"})
    aioclient_mock.get(_STATISTICS_URL, text=_INITIAL_STATISTICS)

    with (
        patch(
            "custom_components.candy.config_flow.async_get_source_ip", return_value=None
        ),
        patch(
            "custom_components.candy.config_flow.detect_encryption",
            return_value=(Encryption.NO_ENCRYPTION, None),
        ),
        patch("custom_components.candy.config_flow.fetch_appliance_data") as cloud,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        for step, inputs in (
            ("user", {CONF_IP_ADDRESS: TEST_IP}),
            ("mode", {CONF_KEY_MODE: MODE_READ_ONLY}),
            ("washer_dryer", {CONF_KEY_IS_WASHER_DRYER: True}),
        ):
            assert result["step_id"] == step
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], user_input=inputs
            )
        assert result["step_id"] == "maintenance"
        defaults = result["data_schema"]({CONF_KEY_MAINTENANCE_ENABLED: False})
        assert defaults[CONF_KEY_CBDO485TWME_COMPATIBILITY] is False

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=defaults | {CONF_KEY_CBDO485TWME_COMPATIBILITY: selected},
        )
        await hass.async_block_till_done()
        cloud.assert_not_called()

    assert result["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert CONF_KEY_DEVICE_MODEL not in entry.data
    assert CONF_KEY_INTERFACE_TYPE not in entry.data
    state = _get_state(hass, "sensor", UNIQUE_ID_WASH_REMAINING_TIME, entry.entry_id)
    assert state.state == ("49" if selected else "1")

    # Existing entries can use the option even without an explicit mode.
    if not selected:
        legacy_data = dict(entry.data)
        legacy_data.pop(CONF_KEY_MODE)
        hass.config_entries.async_update_entry(entry, data=legacy_data)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "maintenance"
    defaults = result["data_schema"]({CONF_KEY_MAINTENANCE_ENABLED: False})
    assert defaults[CONF_KEY_CBDO485TWME_COMPATIBILITY] is selected
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input=defaults | {CONF_KEY_CBDO485TWME_COMPATIBILITY: not selected},
    )
    assert result["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    updated = _get_state(hass, "sensor", UNIQUE_ID_WASH_REMAINING_TIME, entry.entry_id)
    assert updated.state == ("1" if selected else "49")
    assert updated.entity_id == state.entity_id
    assert (
        hass.config_entries.async_get_entry(entry.entry_id).data.get(
            CONF_KEY_MODE, MODE_READ_ONLY
        )
        == MODE_READ_ONLY
    )


async def test_point_5_no_get_expires_running_state_and_recovers(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, freezer
) -> None:
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(_status(2, remaining=2700)),
        _INITIAL_STATISTICS,
    )
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data[DATA_KEY_COORDINATOR]
    initial = _get_state(hass, "sensor", UNIQUE_ID_WASHING_MACHINE, entry.entry_id)
    assert initial.state == "Running"
    assert initial.attributes["remaining_minutes"] == 45
    assert initial.attributes["telemetry_confirmed"]
    original_read = coordinator.last_successful_read

    aioclient_mock.clear_requests()
    aioclient_mock.get(_STATUS_URL, json={"response": "NO GET"})
    for _ in range(60):
        freezer.tick(coordinator.update_interval + timedelta(seconds=1))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        state = _get_state(hass, "sensor", UNIQUE_ID_WASHING_MACHINE, entry.entry_id)
        if dt_util.utcnow() - original_read < timedelta(seconds=STATUS_CACHE_MAX_AGE):
            assert state.state == "Running"
            assert state.attributes["remaining_minutes"] == 45
            assert not state.attributes["telemetry_confirmed"]
            assert (
                state.attributes["last_successful_read"]
                == initial.attributes["last_successful_read"]
            )
        else:
            assert state.state == STATE_UNAVAILABLE
            assert not coordinator.last_update_success

    # Running status uses one initial HTTP request plus two NO GET retries per poll.
    attempts = len(aioclient_mock.mock_calls)
    assert attempts == 60 * 3
    assert all(str(url) == _STATUS_URL for _, url, *_ in aioclient_mock.mock_calls)
    assert dt_util.utcnow() - original_read >= timedelta(hours=1)
    assert (
        _get_state(hass, "sensor", UNIQUE_ID_WASH_REMAINING_TIME, entry.entry_id).state
        == STATE_UNAVAILABLE
    )

    aioclient_mock.clear_requests()
    aioclient_mock.get(_STATUS_URL, json=_status(1))
    reading = asyncio.Event()
    release = asyncio.Event()

    async def hold_statistics():
        reading.set()
        await release.wait()
        return json.loads(_INITIAL_STATISTICS)

    with patch.object(
        data[DATA_KEY_CLIENT], "fetch_raw_statistics", side_effect=hold_statistics
    ):
        task = asyncio.create_task(
            data[DATA_KEY_STATS_COORDINATOR].async_request_refresh()
        )
        try:
            await asyncio.wait_for(reading.wait(), timeout=5)
            assert coordinator.statistics_pending
            await coordinator.async_refresh()
            assert not coordinator.last_update_success
            state = _get_state(
                hass, "sensor", UNIQUE_ID_WASHING_MACHINE, entry.entry_id
            )
            assert state.state == STATE_UNAVAILABLE
            assert not aioclient_mock.mock_calls
        finally:
            release.set()
            await asyncio.wait_for(task, timeout=5)

    freezer.tick(coordinator.update_interval + timedelta(seconds=1))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    state = _get_state(hass, "sensor", UNIQUE_ID_WASHING_MACHINE, entry.entry_id)
    assert state.state == "Idle"
    assert state.attributes["telemetry_confirmed"]


@pytest.mark.parametrize(
    "inject_completion", [True, False], ids=["injected-finish", "normal-poll"]
)
async def test_point_6_statistics_refresh_overlapping_cycle_completion(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, inject_completion: bool
) -> None:
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(_status(2, remaining=2700)),
        _INITIAL_STATISTICS,
    )
    data = hass.data[DOMAIN][entry.entry_id]
    client = data[DATA_KEY_CLIENT]
    coordinator = data[DATA_KEY_COORDINATOR]
    statistics = data[DATA_KEY_STATS_COORDINATOR]
    assert statistics.data.total_cycles == 51

    reading = asyncio.Event()
    release = asyncio.Event()
    follow_up_entered = asyncio.Event()
    follow_up_done = asyncio.Event()
    count_on_device = 51
    samples = []
    real_fetch = client._fetch_and_decode_endpoint_unlocked
    real_refresh = statistics.async_request_refresh

    async def fetch(url):
        if url != _STATISTICS_URL:
            return await real_fetch(url)
        assert client._lock.locked()
        samples.append(count_on_device)
        snapshot = {"statusCounters": {"Temp0to30": str(count_on_device)}}
        if len(samples) == 1:
            reading.set()
            await release.wait()
        return snapshot

    async def observe_listener():
        follow_up_entered.set()
        await real_refresh()
        follow_up_done.set()

    with (
        patch.object(client, "_fetch_and_decode_endpoint_unlocked", side_effect=fetch),
        patch.object(
            statistics, "async_request_refresh", side_effect=observe_listener
        ) as follow_up,
    ):
        first = asyncio.create_task(real_refresh())
        try:
            await asyncio.wait_for(reading.wait(), timeout=5)
            assert coordinator.statistics_pending
            count_on_device = 52
            finished = _status(7)
            aioclient_mock.clear_requests()
            aioclient_mock.get(_STATUS_URL, json=finished)
            if inject_completion:
                # Deliver the transition directly to exercise the listener overlap.
                coordinator.async_set_updated_data(
                    WashingMachineStatus.from_json(finished["statusLavatrice"])
                )
                await asyncio.wait_for(follow_up_entered.wait(), timeout=5)
                assert not follow_up_done.is_set()
            else:
                await coordinator.async_refresh()
                assert coordinator.data.machine_state == MachineState.RUNNING
                assert not aioclient_mock.mock_calls
                follow_up.assert_not_awaited()
        finally:
            release.set()
            await asyncio.wait_for(first, timeout=5)

        if not inject_completion:
            await coordinator.async_refresh()
        await asyncio.wait_for(follow_up_done.wait(), timeout=5)
        follow_up.assert_awaited_once()

    assert coordinator.data.machine_state == MachineState.FINISHED1
    assert not coordinator.statistics_pending
    assert samples == ([51] if inject_completion else [51, 52])
    assert statistics.data.total_cycles == (51 if inject_completion else 52)
    visible = _get_state(hass, "sensor", UNIQUE_ID_WASH_TOTAL_CYCLES, entry.entry_id)
    assert visible.state == str(statistics.data.total_cycles)
