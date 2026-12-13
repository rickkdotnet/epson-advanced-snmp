"""Printer status, notification counts, consumables, and meter."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EpsonConfigEntry
from .const import JOB_METADATA, STATUS_OPTIONS
from .entity import EpsonEntity
from .messages import message

PARALLEL_UPDATES = 0
_SUPPLIES = ("photo_black", "black", "cyan", "magenta", "yellow", "gray", "maintenance")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EpsonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add printer sensors, including supplies that may report on later polls."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            EpsonStatus(coordinator, "status"),
            *(EpsonNotifications(coordinator, key) for key in ("error", "warning")),
            *(EpsonSupply(coordinator, key) for key in _SUPPLIES if key != "maintenance"),
            EpsonMaintenance(coordinator, "maintenance"),
            EpsonPages(coordinator, "pages"),
            *([EpsonJobProgress(coordinator, "job_impressions")]
              if coordinator.identity.profile.st2_oid else []),
            *([EpsonJobDetails(coordinator, "job_details")]
              if coordinator.identity.profile.st2_oid and entry.options.get(JOB_METADATA) else []),
        ]
    )


class EpsonStatus(EpsonEntity, SensorEntity):
    """Printer mode with translated enum states."""

    _attr_device_class = SensorDeviceClass.ENUM

    @property
    def options(self) -> list[str]:
        return list(STATUS_OPTIONS)

    @property
    def native_value(self) -> str:
        value = self.coordinator.data.get(self.key)
        return value if value in STATUS_OPTIONS else "unknown"

    @property
    def extra_state_attributes(self):
        row = self.coordinator.data.get("paper_out_input")
        if self.available and row is not None:
            return {"paper_out_message": message(self.hass.config.language, "paper_out", row)}
        return None


class EpsonNotifications(EpsonEntity, SensorEntity):
    """Count active notifications; expose stable codes and localized messages."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> int | None:
        codes = self.coordinator.data.get(self.key)
        return None if codes is None else len(codes)

    @property
    def extra_state_attributes(self) -> dict[str, list[str]] | None:
        codes = self.coordinator.data.get(self.key)
        if not self.available or codes is None:
            return None
        language = self.hass.config.language
        input_row = self.coordinator.data.get("paper_out_input")
        return {
            "codes": list(codes),
            "messages": [message(language, code, input_row) for code in codes],
        }


class EpsonSupply(EpsonEntity, SensorEntity):
    """Remaining consumable percentage when the printer reports it."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get(self.key)


class EpsonMaintenance(EpsonEntity, SensorEntity):
    """Raw box level with unverified used-versus-remaining direction."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get(self.key)


class EpsonPages(EpsonEntity, SensorEntity):
    """Lifetime printer page counter."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get(self.key)


class EpsonJobProgress(EpsonEntity, SensorEntity):
    """Completed impressions for the current IPP job."""

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get(self.key)

    @property
    def extra_state_attributes(self):
        if not self.available:
            return None
        data = self.coordinator.data
        return {key: data[field] for key, field in
                (("total_impressions", "job_total"), ("current_page", "job_current_page"))
                if data.get(field) is not None} or None


class EpsonJobDetails(EpsonEntity, SensorEntity):
    """Opt-in live job metadata; exclude private attributes from Recorder."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["reported"]
    _unrecorded_attributes = frozenset({"document", "owner"})

    @property
    def native_value(self):
        return "reported" if self.extra_state_attributes else None

    @property
    def extra_state_attributes(self):
        if not self.available:
            return None
        data = self.coordinator.data
        return {key: data[field] for key, field in
                (("document", "job_name"), ("owner", "job_owner")) if data.get(field)} or None
