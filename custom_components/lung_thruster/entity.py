"""The base entities of a linked ride."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from . import RideEntry
from .const import DOMAIN, GAME


class RideEntity(Entity):
    """One part of a rider's link, named for its key."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: RideEntry, key: str) -> None:
        """Ties the entity to the ride of the entry."""
        self.ride = entry.runtime_data
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Lung Thruster",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=GAME,
        )


class ValueEntity(RideEntity):
    """A value of the ride, which may be left out of the guide."""

    def __init__(self, entry: RideEntry, key: str, shown: bool) -> None:
        """Names the value and its place in the guide."""
        super().__init__(entry, key)
        self._attr_entity_registry_enabled_default = shown

    async def async_added_to_hass(self) -> None:
        """Follows the ride from the moment the entity exists."""
        await super().async_added_to_hass()
        self.async_on_remove(self.ride.on_state(self.async_write_ha_state))
