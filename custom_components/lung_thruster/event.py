"""Moment events of the live ride."""

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RideEntry
from .entity import RideEntity
from .values import MOMENTS


class Moments(RideEntity, EventEntity):
    """One moment of the live ride as an event of Home Assistant."""

    def __init__(self, entry: RideEntry, part: str) -> None:
        """A moment of one part of the ride."""
        super().__init__(entry, f"{part}_moment")
        self._attr_event_types = list(MOMENTS[part])

    async def async_added_to_hass(self) -> None:
        """Start to listen once the entity is added."""
        await super().async_added_to_hass()
        self.async_on_remove(self.ride.on_moment(self._happened))

    @callback
    def _happened(self, moment: dict) -> None:
        """One moment of the ride, when it belongs to this entity."""
        name = moment.get("moment")
        if name not in self.event_types:
            return
        data = moment.get("data") or {}
        self._trigger_event(name, {"count": moment.get("count") or 1, **data})
        self.async_write_ha_state()


async def async_setup_entry(hass: HomeAssistant, entry: RideEntry, add: AddConfigEntryEntitiesCallback) -> None:
    """Add one event for each part of the live ride."""
    for part in MOMENTS:
        add([Moments(entry, part)])
