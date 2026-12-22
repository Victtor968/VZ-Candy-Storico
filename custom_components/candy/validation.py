"""Schema validators for current and earlier Home Assistant versions."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from probatio import In, Required, Schema
else:
    try:
        from probatio import In, Required, Schema
    except ModuleNotFoundError:
        from voluptuous import In, Required, Schema

__all__ = ["In", "Required", "Schema"]
