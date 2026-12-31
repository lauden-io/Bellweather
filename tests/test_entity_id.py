"""A new location's weather entity never takes an id from another entity
(0.1.4)."""

from __future__ import annotations

import ast
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "bellweather"
sys.path.insert(0, str(INTEGRATION))

from core.naming import weather_entity_id  # noqa: E402

# Everything in Home Assistant's entity and device registries that changes an
# entry which is already there.
REGISTRY_CHANGES = {
    "async_update_entity", "async_update_entity_options", "async_update_entity_platform",
    "async_update_device", "async_remove_device",
}


class ReadOnlyRegistry:
    """The two lookups the integration may use. Any other call fails."""

    def __init__(self, entries: dict[str, tuple[str, str]]) -> None:
        self.entries = entries  # entity id -> (platform, unique id)

    def async_get(self, entity_id):
        return self.entries.get(entity_id)

    def async_get_entity_id(self, domain, platform, unique_id):
        for entity_id, entry in self.entries.items():
            if entity_id.startswith(f"{domain}.") and entry == (platform, unique_id):
                return entity_id
        return None


def choose(name: str, entries: dict[str, tuple[str, str]], states: tuple[str, ...] = ()) -> str | None:
    """Runs weather.choose_entity_id itself, without Home Assistant. Returns
    the id it set, or None when it left the id to Home Assistant."""
    tree = ast.parse((INTEGRATION / "weather.py").read_text(encoding="utf-8"))
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "choose_entity_id")
    future = ast.parse("from __future__ import annotations").body
    registry = ReadOnlyRegistry(dict(entries))
    scope = {
        "DOMAIN": "bellweather",
        "_LOGGER": SimpleNamespace(info=lambda *args: None),
        "callback": lambda f: f,
        "er": SimpleNamespace(async_get=lambda hass: registry),
        "slugify": lambda text: re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_"),
        "weather_entity_id": weather_entity_id,
    }
    exec(compile(ast.Module(future + [function], []), "weather.py", "exec"), scope)  # noqa: S102
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda entity_id: entity_id if entity_id in states else None))
    entity = SimpleNamespace(unique_id="new_weather", entity_id=None, coordinator=SimpleNamespace(location_name=name))
    scope["choose_entity_id"](hass, entity)
    assert registry.entries == entries
    return entity.entity_id


class WeatherEntityId(unittest.TestCase):
    def test_free_name_is_left_to_home_assistant(self):
        self.assertIsNone(choose("Home", {"weather.forecast_home": ("met", "a")}))

    def test_another_integration_keeps_weather_home(self):
        self.assertEqual(choose("Home", {"weather.home": ("open_meteo", "a")}), "weather.bellweather")

    def test_entity_without_a_registry_entry_keeps_its_id(self):
        self.assertEqual(choose("Home", {}, states=("weather.home",)), "weather.bellweather")

    def test_second_fallback_carries_the_name(self):
        entries = {"weather.lake_house": ("met", "a"), "weather.bellweather": ("bellweather", "b_weather")}
        self.assertEqual(choose("Lake house", entries), "weather.bellweather_lake_house")

    def test_two_locations_with_the_same_name(self):
        self.assertEqual(choose("Home", {"weather.home": ("bellweather", "b_weather")}), "weather.bellweather")

    def test_registered_entity_is_left_alone(self):
        entries = {"weather.home": ("open_meteo", "a"), "weather.my_own_name": ("bellweather", "new_weather")}
        self.assertIsNone(choose("Home", entries))

    def test_all_three_taken(self):
        self.assertIsNone(weather_entity_id("home", lambda entity_id: True))


class RegistriesAreOnlyRead(unittest.TestCase):
    def test_no_code_changes_a_registry_entry(self):
        for path in sorted(INTEGRATION.rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Attribute):
                    self.assertNotIn(node.attr, REGISTRY_CHANGES, f"{path.name}:{node.lineno}")


if __name__ == "__main__":
    unittest.main()
