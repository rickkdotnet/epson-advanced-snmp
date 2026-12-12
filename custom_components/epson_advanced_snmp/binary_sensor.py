"""Printer condition binary sensors."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EpsonConfigEntry
from .entity import EpsonEntity

_CLASSES = {
    "problem": BinarySensorDeviceClass.PROBLEM,
    "paper_out": BinarySensorDeviceClass.PROBLEM,
    "paper_jam": BinarySensorDeviceClass.PROBLEM,
    "cover_open": BinarySensorDeviceClass.OPENING,
    "active_job": BinarySensorDeviceClass.RUNNING,
}
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EpsonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add printer conditions."""
    async_add_entities(EpsonCondition(entry.runtime_data, key) for key in _CLASSES)


class EpsonCondition(EpsonEntity, BinarySensorEntity):
    """A condition is unknown when it was not reported, not off."""

    @property
    def device_class(self) -> BinarySensorDeviceClass:
        return _CLASSES[self.key]

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get(self.key)
