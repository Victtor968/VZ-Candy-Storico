"""Regression tests for the observed Rapid 30 catalog alias."""

import pytest

from custom_components.candy.client import (
    parse_wash_programs,
    resolve_downloadable_programs,
)
from custom_components.candy.client.model import DownloadableProgram


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (("RAPID_30",), "RAPID_30"),
        (("RAPID_30", "RAPID_30_MIN"), "RAPID_30_MIN"),
        (("RAPID_30", "SAVING_30"), "SAVING_30"),
        (("RAPID_14", "RAPID_44"), None),
    ],
)
def test_new_clothes_parent_resolves_only_known_rapid_30_alias(
    names: tuple[str, ...], expected: str | None
) -> None:
    """Resolve the actual catalog name without changing existing priorities."""
    recipe = DownloadableProgram(
        position=33,
        name="DUAL_WM_WD_PROGRAM_DOWNLOAD_NAME_NEW_CLOTHES",
        parent=6,
        temperature=20,
        spin_speed=1000,
        soil_level=2,
        options=0,
        steam=0,
        translations={"en": "New Clothes"},
        category_translations={"en": "Special"},
        description_translations={"en": "Wash new clothes."},
    )
    programs = parse_wash_programs(
        [
            {
                "program": {
                    "position": 5 + index,
                    "name": f"DUAL_WM_WD_PROGRAM_NAME_{name}",
                    "command_parameters": [
                        {
                            "command_parameter": {
                                "name": "selector_position",
                                "validation": "4",
                            }
                        },
                    ],
                }
            }
            for index, name in enumerate(names)
        ]
    )

    result = resolve_downloadable_programs([recipe], programs)
    if expected is None:
        assert result == []
    else:
        assert result == [(recipe, programs[names.index(expected)])]
