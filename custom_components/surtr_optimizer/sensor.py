"""Sensors for Surtr Optimizer."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, VERSION

T, R = "today", "rolling"


@dataclass(frozen=True, kw_only=True)
class SurtrSensorDescription(SensorEntityDescription):
    src: str
    field: str
    with_history: bool = False


DESCRIPTIONS = (
    SurtrSensorDescription(key="efficiency_score", src=R, field="score", icon="mdi:fire-circle",
                           state_class=SensorStateClass.MEASUREMENT, with_history=True),
    SurtrSensorDescription(key="kwh_per_degree_day_7d", src=R, field="kwh_per_dd", icon="mdi:chart-bell-curve",
                           native_unit_of_measurement="kWh/Kd", state_class=SensorStateClass.MEASUREMENT, with_history=True),
    SurtrSensorDescription(key="starts_today", src=T, field="starts", icon="mdi:counter", state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="starts_heating_today", src=T, field="starts_hz", icon="mdi:radiator", state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="starts_dhw_today", src=T, field="starts_ww", icon="mdi:water-boiler", state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="starts_per_day_7d", src=R, field="starts_per_day", icon="mdi:calendar-week", state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="avg_runtime_today", src=T, field="avg_run_min", icon="mdi:timer-outline",
                           native_unit_of_measurement=UnitOfTime.MINUTES, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="avg_runtime_7d", src=R, field="avg_run_min", icon="mdi:timer-sand",
                           native_unit_of_measurement=UnitOfTime.MINUTES, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="burner_hours_today", src=T, field="run_h", icon="mdi:fire",
                           native_unit_of_measurement=UnitOfTime.HOURS, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="condensing_share_today", src=T, field="cond_share", icon="mdi:water-percent",
                           native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="condensing_share_7d", src=R, field="cond_share", icon="mdi:water-percent",
                           native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="avg_modulation_today", src=T, field="avg_mod", icon="mdi:speedometer",
                           native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="energy_today", src=T, field="kwh", icon="mdi:meter-gas",
                           native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="energy_7d", src=R, field="kwh", icon="mdi:meter-gas-outline",
                           native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="degree_days_today", src=T, field="degree_days", icon="mdi:snowflake-thermometer",
                           native_unit_of_measurement="Kd", state_class=SensorStateClass.MEASUREMENT),
    SurtrSensorDescription(key="degree_days_7d", src=R, field="degree_days", icon="mdi:snowflake-thermometer",
                           native_unit_of_measurement="Kd", state_class=SensorStateClass.MEASUREMENT),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    opt = entry.runtime_data
    add(SurtrSensor(opt, entry, d) for d in DESCRIPTIONS)


class SurtrSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    entity_description: SurtrSensorDescription

    def __init__(self, opt, entry: ConfigEntry, description: SurtrSensorDescription) -> None:
        self._opt = opt
        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self.entity_id = f"sensor.surtr_optimizer_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Surtr Optimizer",
            manufacturer="muhkuh666",
            model="Efficiency Analytics",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._opt.async_add_listener(self.async_write_ha_state))

    def _src(self) -> dict:
        return self._opt.today() if self.entity_description.src == T else self._opt.rolling(7)

    @property
    def native_value(self) -> Any:
        return self._src().get(self.entity_description.field)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        d = self.entity_description
        if d.src == T:
            return None
        attrs: dict[str, Any] = {"days": self._src().get("days")}
        if d.with_history:
            attrs["rolling_7d"] = self._opt.rolling(7)
            attrs["rolling_30d"] = self._opt.rolling(30)
            attrs["today"] = self._opt.today()
            attrs["history"] = self._opt.engine.history[-60:]
        return attrs
