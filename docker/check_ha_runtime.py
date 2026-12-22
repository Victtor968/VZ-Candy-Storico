"""Exercise the Candy integration in the official Home Assistant image."""

from __future__ import annotations

import asyncio
from collections import Counter
import logging
from pathlib import Path
import tempfile
from unittest.mock import patch

from aiohttp import ThreadedResolver, web
from homeassistant import data_entry_flow, loader
from homeassistant.bootstrap import async_from_config_dict
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigEntryState,
)
from homeassistant.const import CONF_IP_ADDRESS, CONF_PASSWORD, __version__
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.candy.client.cloud import CloudApplianceData
from custom_components.candy.const import (
    CONF_KEY_DEVICE_MODEL,
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_IS_WASHER_DRYER,
    CONF_KEY_IS_WASHING_MACHINE,
    CONF_KEY_MODE,
    CONF_KEY_PROGRAM_LANGUAGE,
    CONF_KEY_USE_ENCRYPTION,
    DATA_KEY_COORDINATOR,
    DATA_KEY_STATS_COORDINATOR,
    DOMAIN,
    MODE_FULL_CONTROL,
    UNIQUE_ID_WASH_CYCLE_STATUS,
    UNIQUE_ID_WASH_DRY_TOTAL_CYCLES,
    UNIQUE_ID_WASH_ERROR,
    UNIQUE_ID_WASH_REMAINING_TIME,
    UNIQUE_ID_WASH_TOTAL_CYCLES,
)

LOGGER = logging.getLogger(__name__)
COMPONENT = Path("/workspace/custom_components/candy")


class LoopbackResolver(ThreadedResolver):
    """Provide the resolver lifecycle Home Assistant expects without multicast."""

    async def close(self) -> None:
        """Leave cleanup to Home Assistant's shutdown callback."""

    async def real_close(self) -> None:
        """Close the shared resolver at shutdown."""
        await super().close()


class Washer:
    """Serve a synthetic washer-dryer via the container's loopback interface."""

    def __init__(self) -> None:
        self.telemetry = {
            "WiFiStatus": "1",
            "Err": "255",
            "MachMd": "1",
            "Pr": "1",
            "PrPh": "0",
            "PrCode": "136",
            "SLevel": "0",
            "Temp": "40",
            "SpinSp": "8",
            "DelVal": "0",
            "RemTime": "0",
            "FillR": "0",
        }
        self.reject_statistics = False
        self.status_not_ready = False
        self.calls: Counter[str] = Counter()

    async def reply(self, request: web.Request) -> web.Response:
        self.calls[request.path] += 1
        match request.path:
            case "/http-read.json":
                if self.status_not_ready:
                    return web.json_response({"response": "NO GET"})
                return web.json_response({"statusLavatrice": self.telemetry})
            case "/http-prepareStatistics.json":
                return web.json_response(
                    {"response": "ERROR" if self.reject_statistics else "SUCCESS"}
                )
            case "/http-getStatistics.json":
                return web.json_response(
                    {
                        "statusCounters": {
                            "Temp0to30": "51",
                            "DryCotton60": "2",
                            "DrySynt60": "3",
                        }
                    }
                )
        raise web.HTTPNotFound


async def boot(config_dir: str) -> HomeAssistant:
    hass = HomeAssistant(config_dir)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    assert await async_from_config_dict({}, hass) is hass
    await hass.async_start()
    await hass.async_block_till_done()
    return hass


def sensor_state(hass: HomeAssistant, entry_id: str, unique_id: str):
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, unique_id.format(entry_id)
    )
    assert entity_id, unique_id
    state = hass.states.get(entity_id)
    assert state, entity_id
    return state


async def first_boot(config_dir: str, address: str, washer: Washer):
    hass = await boot(config_dir)
    try:
        entry = ConfigEntry(
            data={
                CONF_IP_ADDRESS: address,
                CONF_PASSWORD: "",
                CONF_KEY_USE_ENCRYPTION: False,
                CONF_KEY_DEVICE_MODEL: "CBDO485TWME/1-S",
                CONF_KEY_INTERFACE_TYPE: "3D_DUAL",
                CONF_KEY_IS_WASHER_DRYER: True,
                CONF_KEY_IS_WASHING_MACHINE: True,
            },
            domain=DOMAIN,
            title="Simulated Candy",
            source="user",
            version=1,
            minor_version=1,
            unique_id="simulated-candy",
            options={},
            discovery_keys={},
            subentries_data=(),
        )
        await hass.config_entries.async_add(entry)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED, entry.state
        entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        registry_snapshot = {item.unique_id: item.entity_id for item in entries}
        assert (
            len(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id))
            == 1
        )
        assert (
            sensor_state(hass, entry.entry_id, UNIQUE_ID_WASH_TOTAL_CYCLES).state
            == "51"
        )
        drying = sensor_state(hass, entry.entry_id, UNIQUE_ID_WASH_DRY_TOTAL_CYCLES)
        assert drying.state == "5", drying
        assert drying.attributes["cotton_cycles"] == 2
        assert drying.attributes["synthetic_cycles"] == 3

        coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
        error = sensor_state(hass, entry.entry_id, UNIQUE_ID_WASH_ERROR)
        assert error.state == "255", error
        assert error.attributes["firmware_code_interpretation"] == "unknown"
        for remaining in (14, 7, 1, 0):
            washer.telemetry.update(MachMd="2", PrPh="2", RemTime=str(remaining))
            await coordinator.async_refresh()
            await hass.async_block_till_done()
            timer = sensor_state(hass, entry.entry_id, UNIQUE_ID_WASH_REMAINING_TIME)
            assert timer.state == str(remaining), timer
            phase = sensor_state(hass, entry.entry_id, UNIQUE_ID_WASH_CYCLE_STATUS)
            assert phase.attributes["firmware_phase_code"] == 2
            assert phase.attributes["physical_phase_reliable"] is False
        assert timer.entity_id.startswith("sensor.bathroom_"), timer
        washer.status_not_ready = True
        last_confirmed = coordinator.last_successful_read
        await coordinator.async_refresh()
        assert not coordinator.status_fresh
        assert coordinator.last_successful_read == last_confirmed
        washer.status_not_ready = False
        await coordinator.async_refresh()
        assert coordinator.status_fresh
        assert coordinator.last_successful_read > last_confirmed
        LOGGER.info(
            "Setup, device, %d registered entities, counters, 14→0, phase, code 255 and NO GET recovery: PASS",
            len(entries),
        )
        return entry.entry_id, registry_snapshot
    finally:
        await hass.async_stop()


async def reconfigure(hass: HomeAssistant, entry: ConfigEntry) -> None:
    flow = hass.config_entries.flow
    result = await flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    snapshot = CloudApplianceData(
        mac_address="",
        encryption_key="",
        appliance_model="CBDO485TWME/1-S",
        serial_number="",
        purchase_date="",
        programs=[],
        interface_type="3D_DUAL",
        downloadable_programs=[],
        brand="Candy",
        appliance_type="washer_dryer",
    )
    old_coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    with patch(
        "custom_components.candy.config_flow.fetch_appliance_data",
        return_value=snapshot,
    ) as cloud:
        result = await flow.async_configure(
            result["flow_id"],
            user_input={"email": "sim@example.invalid", "password": "simulated"},
        )
        cloud.assert_awaited_once()
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "language"
    result = await flow.async_configure(
        result["flow_id"], user_input={CONF_KEY_PROGRAM_LANGUAGE: "it"}
    )
    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data[CONF_KEY_MODE] == MODE_FULL_CONTROL
    assert entry.data[CONF_KEY_PROGRAM_LANGUAGE] == "it"
    assert (
        hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR] is not old_coordinator
    )


async def second_boot(
    config_dir: str, entry_id: str, registry_snapshot: dict[str, str], washer: Washer
) -> None:
    washer.telemetry.update(MachMd="1", PrPh="0", RemTime="0")
    washer.reject_statistics = True
    stats_reads = washer.calls["/http-getStatistics.json"]
    hass = await boot(config_dir)
    try:
        entry = hass.config_entries.async_get_entry(entry_id)
        assert entry is not None
        assert entry.state is ConfigEntryState.LOADED, entry.state
        entries = er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        assert {item.unique_id: item.entity_id for item in entries} == registry_snapshot
        stats = hass.data[DOMAIN][entry_id][DATA_KEY_STATS_COORDINATOR]
        await stats.async_refresh()
        await hass.async_block_till_done()
        wash = sensor_state(hass, entry_id, UNIQUE_ID_WASH_TOTAL_CYCLES)
        dry = sensor_state(hass, entry_id, UNIQUE_ID_WASH_DRY_TOTAL_CYCLES)
        assert wash.state == "51" and dry.state == "5", (wash, dry)
        assert wash.attributes["statistics_status"] == "firmware_rejected_cached"
        assert dry.attributes["cotton_cycles"] == 2, dry
        assert dry.attributes["synthetic_cycles"] == 3, dry
        assert washer.calls["/http-getStatistics.json"] == stats_reads
        LOGGER.info(
            "Restart, entity identity, confirmed statistics and rejected preparation: PASS"
        )

        assert await hass.config_entries.async_unload(entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED
        assert entry_id not in hass.data.get(DOMAIN, {})
        assert await hass.config_entries.async_setup(entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert sensor_state(hass, entry_id, UNIQUE_ID_WASH_TOTAL_CYCLES).state == "51"
        LOGGER.info("Unload, setup again and preserved counter: PASS")
        await reconfigure(hass, entry)
        entries = er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        after_reconfigure = {item.unique_id: item.entity_id for item in entries}
        assert all(
            after_reconfigure.get(key) == value
            for key, value in registry_snapshot.items()
        )
        LOGGER.info(
            "Reconfigure, reload with simulated cloud metadata and retain existing IDs: PASS"
        )

    finally:
        await hass.async_stop()


async def main() -> None:
    assert __version__ == "2026.12.3", __version__
    LOGGER.info("Home Assistant %s", __version__)
    washer = Washer()
    app = web.Application()
    app.router.add_get("/{endpoint}", washer.reply)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        site = web.TCPSite(runner, "127.0.0.1", 8765)
        await site.start()
        # With Docker's network disabled there are no multicast interfaces.
        # Keep HA's HTTP session and the Candy transport; use a loopback resolver.
        with (
            patch(
                "homeassistant.helpers.aiohttp_client._async_make_resolver",
                side_effect=lambda hass: LoopbackResolver(),
            ),
            tempfile.TemporaryDirectory(prefix="vz-candy-ha-") as config_dir,
        ):
            components = Path(config_dir, "custom_components")
            components.mkdir()
            (components / DOMAIN).symlink_to(COMPONENT, target_is_directory=True)
            entry_id, registry_snapshot = await first_boot(
                config_dir, "127.0.0.1:8765", washer
            )
            await second_boot(config_dir, entry_id, registry_snapshot, washer)
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    LOGGER.setLevel(logging.INFO)
    asyncio.run(main())
