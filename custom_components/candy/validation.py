"""Schema validators for current and earlier Home Assistant versions."""

import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Each CI interpreter targets the schema API shipped with its Home Assistant.
    if sys.version_info >= (3, 14):
        from probatio import In, Required, Schema
    else:
        from voluptuous import In, Required, Schema
else:
    try:
        from probatio import In, Required, Schema
    except ModuleNotFoundError:
        from voluptuous import In, Required, Schema

__all__ = ["In", "Required", "Schema"]
