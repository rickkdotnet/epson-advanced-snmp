"""Shared coordinator-backed entity behavior."""

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import EpsonCoordinator


class EpsonEntity(CoordinatorEntity[EpsonCoordinator]):
    """A translated entity belonging to the printer device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EpsonCoordinator, key: str) -> None:
        """Bind a stable entity identifier and translation key."""
        super().__init__(coordinator)
        self.key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.printer_id}_{key}"
        self._attr_device_info = coordinator.device_info
