"""Selection boundaries for the CBDO washer firmware profile."""

import pytest

from custom_components.candy.const import (
    CONF_KEY_CBDO485TWME_COMPATIBILITY,
    CONF_KEY_DEVICE_MODEL,
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_IS_WASHER_DRYER,
    CONF_KEY_MODE,
    MODE_FULL_CONTROL,
)
from custom_components.candy.model_profiles import (
    CBDO485TWME_PROFILE,
    DEFAULT_WASHER_PROFILE,
    WasherModelProfile,
    washer_model_profile,
)

_LOCAL_SELECTION = {
    CONF_KEY_IS_WASHER_DRYER: True,
    CONF_KEY_CBDO485TWME_COMPATIBILITY: True,
}


@pytest.mark.parametrize(
    ("data", "telemetry_profile", "command_profile"),
    [
        pytest.param(
            {
                CONF_KEY_DEVICE_MODEL: " cbdo485twme/1-s ",
                CONF_KEY_INTERFACE_TYPE: " 3d_dual ",
            },
            CBDO485TWME_PROFILE,
            CBDO485TWME_PROFILE,
            id="exact-metadata-normalized",
        ),
        pytest.param(
            _LOCAL_SELECTION,
            CBDO485TWME_PROFILE,
            DEFAULT_WASHER_PROFILE,
            id="read-only-selection-without-metadata",
        ),
        pytest.param(
            _LOCAL_SELECTION | {CONF_KEY_INTERFACE_TYPE: "3D_DUAL"},
            CBDO485TWME_PROFILE,
            DEFAULT_WASHER_PROFILE,
            id="read-only-selection-with-matching-interface",
        ),
        pytest.param(
            _LOCAL_SELECTION
            | {CONF_KEY_DEVICE_MODEL: "OTHER", CONF_KEY_INTERFACE_TYPE: "3D_DUAL"},
            DEFAULT_WASHER_PROFILE,
            DEFAULT_WASHER_PROFILE,
            id="local-selection-cannot-override-model",
        ),
        pytest.param(
            _LOCAL_SELECTION | {CONF_KEY_INTERFACE_TYPE: "RAPIDO"},
            DEFAULT_WASHER_PROFILE,
            DEFAULT_WASHER_PROFILE,
            id="local-selection-cannot-override-interface",
        ),
        pytest.param(
            _LOCAL_SELECTION | {CONF_KEY_MODE: MODE_FULL_CONTROL},
            DEFAULT_WASHER_PROFILE,
            DEFAULT_WASHER_PROFILE,
            id="full-control-requires-metadata",
        ),
    ],
)
def test_washer_model_profile(
    data: dict[str, object],
    telemetry_profile: WasherModelProfile,
    command_profile: WasherModelProfile,
) -> None:
    assert washer_model_profile(data) is telemetry_profile
    assert washer_model_profile(data, allow_local=False) is command_profile
