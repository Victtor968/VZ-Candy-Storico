"""Regression tests for changing the downloadable program filter."""

from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.candy.const import (
    UNIQUE_ID_WASH_NFC_SWITCH,
    UNIQUE_ID_WASH_PROGRAM_DESCRIPTION,
    UNIQUE_ID_WASH_PROGRAM_SELECT,
    UNIQUE_ID_WASH_SOIL_SELECT,
    UNIQUE_ID_WASH_SPIN_SELECT,
    UNIQUE_ID_WASH_TEMP_SELECT,
)

from .test_write_entities_washing_machine import (
    _IDLE_JSON,
    _init_full_control_nfc,
    _state,
)


async def test_disabling_downloadable_programs_resets_dependent_selects(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Removing a selected recipe must restore coherent standard controls."""
    entry = await _init_full_control_nfc(hass, aioclient_mock, _IDLE_JSON)
    program = _state(hass, entry, "select", UNIQUE_ID_WASH_PROGRAM_SELECT)
    switch = _state(hass, entry, "switch", UNIQUE_ID_WASH_NFC_SWITCH)
    assert program is not None
    assert switch is not None

    with patch(
        "custom_components.candy.client.CandyClient.send_command",
        new_callable=AsyncMock,
    ) as send:
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": program.entity_id, "option": "Home Care - Tablecloths"},
            blocking=True,
        )
        assert _state(hass, entry, "select", UNIQUE_ID_WASH_TEMP_SELECT).state == "60"
        assert (
            _state(hass, entry, "select", UNIQUE_ID_WASH_SPIN_SELECT).state
            == "unavailable"
        )
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": switch.entity_id}, blocking=True
        )
        await hass.async_block_till_done()
        send.assert_not_called()

    program = _state(hass, entry, "select", UNIQUE_ID_WASH_PROGRAM_SELECT)
    assert program.state == "Whites"
    assert "Home Care - Tablecloths" not in program.attributes["options"]
    assert "duration_minutes" not in program.attributes
    assert _state(hass, entry, "select", UNIQUE_ID_WASH_TEMP_SELECT).state == "40"
    assert _state(hass, entry, "select", UNIQUE_ID_WASH_SPIN_SELECT).state == "800"
    assert _state(hass, entry, "select", UNIQUE_ID_WASH_SOIL_SELECT).state not in (
        "unknown",
        "unavailable",
    )
    description = _state(hass, entry, "select", UNIQUE_ID_WASH_PROGRAM_DESCRIPTION)
    assert description.state.startswith("This programme is developed")


async def test_disabling_downloadable_programs_keeps_valid_standard_selection(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Toggling the filter must not overwrite a valid custom temperature."""
    entry = await _init_full_control_nfc(hass, aioclient_mock, _IDLE_JSON)
    program = _state(hass, entry, "select", UNIQUE_ID_WASH_PROGRAM_SELECT)
    switch = _state(hass, entry, "switch", UNIQUE_ID_WASH_NFC_SWITCH)
    temp = _state(hass, entry, "select", UNIQUE_ID_WASH_TEMP_SELECT)
    assert program is not None
    assert switch is not None
    assert temp is not None
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": program.entity_id, "option": "Whites"},
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": temp.entity_id, "option": "60"},
        blocking=True,
    )
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": switch.entity_id}, blocking=True
    )
    await hass.async_block_till_done()
    assert (
        _state(hass, entry, "select", UNIQUE_ID_WASH_PROGRAM_SELECT).state == "Whites"
    )
    assert _state(hass, entry, "select", UNIQUE_ID_WASH_TEMP_SELECT).state == "60"
