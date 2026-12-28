"""Sensors of the shown values of the live ride."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RideEntry
from .entity import ValueEntity
from .values import VALUES, read

UNITS: dict[str, str] = {"w": "W", "bpm": "bpm", "rpm": "rpm", "s": "s", "pct": "%", "kj": "kJ", "deg": "°", "px": "px"}
CLASSES: dict[str, SensorDeviceClass] = {"w": SensorDeviceClass.POWER, "s": SensorDeviceClass.DURATION}


class ValueSensor(ValueEntity, SensorEntity):
    """One value of the live ride, shown as a sensor."""

    def __init__(self, entry: RideEntry, name: str) -> None:
        """A sensor of one name, kept apart from the name Home Assistant owns."""
        self._key = name
        super().__init__(entry, name, VALUES[name].shown)
        value = VALUES[name]
        if value.options is not None:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(value.options)
            return
        if value.text:
            return
        tail = name.removesuffix("_ftp").rsplit("_", 1)[-1]
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_native_unit_of_measurement = UNITS.get(tail)
        self._attr_device_class = CLASSES.get(tail)

    @property
    def native_value(self) -> Any:
        """The value the ride gives now."""
        return read(self._key, self.ride.state)


async def async_setup_entry(hass: HomeAssistant, entry: RideEntry, add: AddConfigEntryEntitiesCallback) -> None:
    """One sensor for every value that is not a yes or no."""
    add(ValueSensor(entry, name) for name in VALUES if not VALUES[name].yes_no)
