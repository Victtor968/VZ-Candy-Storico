"""Comparative regression tests: identical tests, real HA, synthetic HTTP only."""

from contextlib import suppress
import copy
import json
import logging
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
from homeassistant import config_entries, data_entry_flow
from homeassistant.const import CONF_IP_ADDRESS
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

try:
    from pytest_homeassistant.common import MockConfigEntry
except ImportError:
    from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.candy import _register_dishwasher_checkup_listener
from custom_components.candy.client import CandyClient, Encryption
from custom_components.candy.client.cloud import SimplyFiCloudError, _match_appliance
from custom_components.candy.client.model import (
    CheckUpResult,
    CheckUpState,
    DishwasherStatus,
    WineCoolerProgram,
    WineCoolerState,
    WineCoolerStatus,
)
from custom_components.candy.const import (
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_MAINTENANCE_LAST_FULL_CHECKUP,
    CONF_KEY_MODE,
    DATA_KEY_CLIENT,
    DATA_KEY_COORDINATOR,
    DATA_KEY_STATS_COORDINATOR,
    DOMAIN,
    MODE_FULL_CONTROL,
    MODE_READ_ONLY,
    UNIQUE_ID_DISHWASHER_START_BUTTON,
)
from custom_components.candy.diagnostics import async_get_config_entry_diagnostics

from .common import TEST_IP, init_integration
from .test_full_checkup_lifecycle import (
    _COMPLETED_CHECKUP_LOCAL_JSON,
    _RUNNING_CHECKUP_JSON,
    _STATS_51_CYCLES,
    _setup,
)

IP = "192.0.2.5"
CANARY = "FICTIONAL_AUDITOR_CANARY_20261224"
READY = Path(__file__).parent / "components/dishwasher/fixtures/remote_ready.json"


def client(hass):
    return CandyClient(async_get_clientsession(hass), IP, "", False, "")


def wine():
    return WineCoolerStatus(
        WineCoolerState.ON, WineCoolerProgram.RED_WINE, 16, False, None, True
    )


@pytest.mark.parametrize("reply", ["SUCCESS", "ERROR", "NO GET"])
@pytest.mark.parametrize("operation", ["general", "wine_light"])
async def test_firmware_acknowledgement(hass, aioclient_mock, operation, reply):
    aioclient_mock.get(f"http://{IP}/http-write.json", json={"response": reply})
    c = client(hass)
    rejected = False
    try:
        if operation == "general":
            await c.send_command("Write=1")
        else:
            await c.set_wine_cooler_light(True, wine())
    except (aiohttp.ClientError, ValueError):
        rejected = True
    assert len(aioclient_mock.mock_calls) == 1, "Expected exactly one mocked HTTP call"
    assert rejected == (reply != "SUCCESS"), (
        "Firmware acknowledgement interpreted incorrectly"
    )


async def test_no_raw_status_log(hass, caplog):
    c = client(hass)
    with (
        patch.object(
            c,
            "fetch_raw_status",
            new_callable=AsyncMock,
            return_value={"statusWCool": {"r3": "1", "r4": "16", "Note": CANARY}},
        ),
        caplog.at_level(logging.DEBUG, logger="custom_components.candy.client"),
    ):
        assert isinstance(await c.status(), WineCoolerStatus)
    if CANARY in caplog.text:
        pytest.fail("Synthetic sensitive value present in DEBUG log")


@pytest.mark.parametrize(
    "location", ["password", "mixed_case_key", "free_text", "exception"]
)
async def test_diagnostics_no_canary(hass, location):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="audit",
        data={
            CONF_IP_ADDRESS: IP,
            "password": CANARY if location == "password" else "",
        },
    )
    entry.add_to_hass(hass)
    c = MagicMock()
    payload = {"http-read.json": {"statusLavatrice": {"MachMd": "1", "PrPh": "0"}}}
    if location == "mixed_case_key":
        payload["http-read.json"]["statusLavatrice"]["sSiD"] = CANARY
    if location == "free_text":
        payload["http-read.json"]["statusLavatrice"]["Note"] = CANARY
    c.fetch_all_endpoints = AsyncMock(return_value=payload)
    if location == "exception":
        c.fetch_all_endpoints.side_effect = RuntimeError(CANARY)
    hass.data[DOMAIN] = {entry.entry_id: {DATA_KEY_CLIENT: c}}
    result = await async_get_config_entry_diagnostics(hass, entry)
    c.fetch_all_endpoints.assert_awaited_once()
    if CANARY in json.dumps(result, default=str):
        pytest.fail("Synthetic sensitive value present in diagnostics")


async def test_duplicate_ip_rejected(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="audit-existing",
        data={CONF_IP_ADDRESS: IP, CONF_KEY_MODE: MODE_READ_ONLY},
    )
    entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.candy.config_flow.detect_encryption",
            new_callable=AsyncMock,
            return_value=(Encryption.NO_ENCRYPTION, None),
        ),
        patch(
            "custom_components.candy.config_flow.CandyClient.status",
            new_callable=AsyncMock,
            return_value=wine(),
        ),
        patch(
            "custom_components.candy.async_setup_entry",
            new_callable=AsyncMock,
            return_value=True,
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_IP_ADDRESS: IP},
        )
    assert result["type"] == data_entry_flow.FlowResultType.ABORT, (
        "Duplicate address not rejected"
    )


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ("ready", 1),
        ("open_door", 0),
        ("unknown_state", 0),
        ("missing_door", 0),
        ("paused", 0),
        ("error", 0),
    ],
)
async def test_dishwasher_start_fail_closed(hass, aioclient_mock, condition, expected):
    payload = json.loads(READY.read_text())
    data = payload["statusDWash"]
    if condition == "open_door":
        data["OpenDoor"] = "1"
    elif condition == "unknown_state":
        data["StatoDWash"] = "invalid"
    elif condition == "missing_door":
        del data["OpenDoor"]
    elif condition == "paused":
        data["StatoDWash"] = "4"
    elif condition == "error":
        data["StatoDWash"] = "6"
    entry = await init_integration(
        hass,
        aioclient_mock,
        json.dumps(payload),
        statistics_response='{"statusCounters":{"s1":"51"}}',
        extra_config_data={CONF_KEY_MODE: MODE_FULL_CONTROL},
    )
    entity_id = er.async_get(hass).async_get_entity_id(
        "button", DOMAIN, UNIQUE_ID_DISHWASHER_START_BUTTON.format(entry.entry_id)
    )
    assert entity_id is not None, "Fixture must create start button"
    with (
        patch(
            "custom_components.candy.client.CandyClient.send_command",
            new_callable=AsyncMock,
        ) as send,
        patch("custom_components.candy.button.asyncio.sleep", new_callable=AsyncMock),
        suppress(HomeAssistantError),
    ):
        await hass.services.async_call(
            "button", "press", {"entity_id": entity_id}, blocking=True
        )
    assert send.await_count == expected, "Unexpected number of writes"


@pytest.mark.parametrize(
    ("mode", "expected"), [(MODE_READ_ONLY, 0), (MODE_FULL_CONTROL, 1)]
)
async def test_checkup_reset_respects_mode(hass, mode, expected):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="audit-checkup",
        data={CONF_KEY_MODE: mode, CONF_KEY_INTERFACE_TYPE: "DW_BRAVA"},
    )
    entry.add_to_hass(hass)
    initial = DishwasherStatus.from_json(json.loads(READY.read_text())["statusDWash"])
    initial.checkup_state = CheckUpState.RUNNING
    completed = copy.copy(initial)
    completed.checkup_state = CheckUpState.COMPLETED
    completed.checkup_result = CheckUpResult.OK
    completed.error_code = None
    completed.remote_control = True
    coordinator = MagicMock()
    coordinator.data = initial
    coordinator.async_request_refresh = AsyncMock()
    c = MagicMock()
    c.send_command = AsyncMock()
    _register_dishwasher_checkup_listener(
        hass, entry, coordinator, c, stats_coordinator=None
    )
    callback = coordinator.async_add_listener.call_args.args[0]
    coordinator.data = completed
    with patch("custom_components.candy.asyncio.sleep", new_callable=AsyncMock):
        callback()
        await hass.async_block_till_done()
    assert c.send_command.await_count == expected, (
        "Automatic write violates requested control mode"
    )


@pytest.mark.parametrize("match", [True, False])
def test_cloud_explicit_address_mismatch(match):
    # Synthetic cloud fixture deliberately declares a different IP when match=False.
    address = IP if match else "192.0.2.6"
    config = [
        {
            "appliance": {
                "current_status_parameters": {"ip_address": address},
                "programs": [{"name": "synthetic"}],
                "appliance_model": "synthetic-model",
            }
        }
    ]
    rejected = False
    try:
        selected = _match_appliance(config, IP, [], [])
        assert selected.appliance_model == "synthetic-model"
    except SimplyFiCloudError:
        rejected = True
    assert rejected == (not match), "Explicit address mismatch silently accepted"


@pytest.mark.parametrize("fresh", [True, False])
async def test_checkup_baseline_requires_confirmed_statistics(
    hass, aioclient_mock, fresh
):
    key = CONF_KEY_MAINTENANCE_LAST_FULL_CHECKUP
    entry = await _setup(
        hass,
        aioclient_mock,
        _RUNNING_CHECKUP_JSON,
        **{
            key: 40,
            CONF_KEY_MODE: MODE_READ_ONLY,
        },
    )
    entry_data = hass.data[DOMAIN][entry.entry_id]
    coordinator = entry_data[DATA_KEY_COORDINATOR]
    stats = entry_data[DATA_KEY_STATS_COORDINATOR]
    assert stats.data.total_cycles == 50
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"http://{TEST_IP}/http-read.json?encrypted=0",
        text=_COMPLETED_CHECKUP_LOCAL_JSON,
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-prepareStatistics.json?encrypted=0",
        json={"response": "SUCCESS"},
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0",
        status=200 if fresh else 503,
        text=_STATS_51_CYCLES if fresh else "",
    )
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert entry.data[key] == (51 if fresh else 40), (
        "Maintenance baseline advanced without confirmed counter"
    )
