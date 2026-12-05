"""Config flow for Surtr Optimizer."""
from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_BURNER, CONF_COND_THRESHOLD, CONF_GAS, CONF_GAS_FACTOR, CONF_LIMIT, CONF_MODULATION,
    CONF_NOMINAL_KW, CONF_OUTSIDE, CONF_RETURN, CONF_ROOM, CONF_TAKT_GOOD, CONF_VALVE,
    DEFAULTS, DOMAIN, SUGGEST,
)


def _suggest(hass: HomeAssistant) -> dict[str, str]:
    out: dict[str, str] = {}
    ids = sorted(hass.states.async_entity_ids())
    for key, (domain, suffix) in SUGGEST.items():
        cands = [i for i in ids if i.startswith(domain + ".") and i.endswith(suffix)]
        wolf = [i for i in cands if ".wolf_" in i]
        if wolf or cands:
            out[key] = (wolf or cands)[0]
    for i in ids:
        if re.search(r"gas.*(zaehler|zahler|meter|stand|total)|(zaehler|meter).*gas", i):
            out.setdefault(CONF_GAS, i)
    return out


def _num(minv, maxv, step, unit):
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=minv, max=maxv, step=step, unit_of_measurement=unit, mode=selector.NumberSelectorMode.BOX))


def _schema(cur: dict[str, Any]) -> vol.Schema:
    def ent(key, domains, required=False):
        sel = selector.EntitySelector(selector.EntitySelectorConfig(domain=domains))
        marker = vol.Required if required else vol.Optional
        return marker(key, description={"suggested_value": cur.get(key)}), sel

    fields = dict([
        ent(CONF_BURNER, ["binary_sensor", "sensor"], True),
        ent(CONF_RETURN, ["sensor"]),
        ent(CONF_MODULATION, ["sensor"]),
        ent(CONF_OUTSIDE, ["sensor", "weather"]),
        ent(CONF_VALVE, ["sensor", "select"]),
        ent(CONF_GAS, ["sensor", "input_number", "counter"]),
    ])
    fields[vol.Required(CONF_GAS_FACTOR, default=cur.get(CONF_GAS_FACTOR, DEFAULTS[CONF_GAS_FACTOR]))] = _num(0.5, 15, 0.01, "kWh/m³")
    fields[vol.Required(CONF_NOMINAL_KW, default=cur.get(CONF_NOMINAL_KW, DEFAULTS[CONF_NOMINAL_KW]))] = _num(0, 100, 0.1, "kW")
    fields[vol.Required(CONF_COND_THRESHOLD, default=cur.get(CONF_COND_THRESHOLD, DEFAULTS[CONF_COND_THRESHOLD]))] = _num(30, 60, 0.5, "°C")
    fields[vol.Required(CONF_ROOM, default=cur.get(CONF_ROOM, DEFAULTS[CONF_ROOM]))] = _num(15, 25, 0.5, "°C")
    fields[vol.Required(CONF_LIMIT, default=cur.get(CONF_LIMIT, DEFAULTS[CONF_LIMIT]))] = _num(8, 20, 0.5, "°C")
    fields[vol.Required(CONF_TAKT_GOOD, default=cur.get(CONF_TAKT_GOOD, DEFAULTS[CONF_TAKT_GOOD]))] = _num(3, 60, 1, "min")
    return vol.Schema(fields)


class SurtrOptimizerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            if self.hass.states.get(user_input[CONF_BURNER]) is None:
                errors[CONF_BURNER] = "entity_not_found"
            else:
                await self.async_set_unique_id(f"{DOMAIN}_{user_input[CONF_BURNER]}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Surtr Optimizer", data=user_input)
        cur = user_input or {**DEFAULTS, **_suggest(self.hass)}
        return self.async_show_form(step_id="user", data_schema=_schema(cur), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SurtrOptimizerOptionsFlow()


class SurtrOptimizerOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        cur = {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_schema(cur))
