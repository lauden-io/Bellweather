"""Which entity id a new location's weather entity asks for.

weather.<name> when it is free. When any other entity already has it, that
entity keeps it, and this one becomes weather.bellweather, or
weather.bellweather_<name>.
"""

from __future__ import annotations

from collections.abc import Callable


def weather_entity_id(object_id: str, taken: Callable[[str], bool]) -> str | None:
    """The first free id, or None when all three are taken (Home Assistant
    then numbers the name)."""
    for candidate in (f"weather.{object_id}", "weather.bellweather", f"weather.bellweather_{object_id}"):
        if not taken(candidate):
            return candidate
    return None
