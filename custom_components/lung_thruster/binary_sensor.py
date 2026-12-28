"""The binary sensors of the live ride."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RideEntry
from .entity import ValueEntity
from .values import VALUES, read


async def async_setup_entry(hass: HomeAssistant, entry: RideEntry, add: AddConfigEntryEntitiesCallback) -> None:
    """Add a binary sensor for every yes or no name of the ride."""
    add([YesNo(entry, name) for name in VALUES if VALUES[name].yes_no])


class YesNo(ValueEntity, BinarySensorEntity):
    """One yes or no of the ride."""

    def __init__(self, entry: RideEntry, name: str) -> None:
        """A named binary sensor of the ride."""
        self._key = name
        super().__init__(entry, name, VALUES[name].shown)

    @property
    def is_on(self) -> bool | None:
        """True or False, and None when the ride cannot say."""
        return read(self._key, self.ride.state)
