"""Surtr Optimizer – efficiency analytics for Wolf boilers."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BURNER, CONF_COND_THRESHOLD, CONF_GAS, CONF_GAS_FACTOR, CONF_LIMIT, CONF_MODULATION,
    CONF_NOMINAL_KW, CONF_OUTSIDE, CONF_RETURN, CONF_ROOM, CONF_TAKT_GOOD, CONF_VALVE,
    DEFAULTS, DOMAIN, ON_STATES, WW_WORDS,
)
from .engine import Engine, Settings

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR]
TICK = timedelta(seconds=60)


class SurtrOptimizer:
    """Collects data from the boiler entities and feeds the engine."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.conf = {**DEFAULTS, **entry.data, **entry.options}
        self.engine = Engine(settings=Settings(
            cond_threshold=float(self.conf[CONF_COND_THRESHOLD]),
            room_temp=float(self.conf[CONF_ROOM]),
            heat_limit=float(self.conf[CONF_LIMIT]),
            gas_factor=float(self.conf[CONF_GAS_FACTOR]),
            nominal_kw=float(self.conf[CONF_NOMINAL_KW] or 0),
            takt_good_min=float(self.conf[CONF_TAKT_GOOD]),
        ))
        self.store: Store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []

    # ---- helpers -------------------------------------------------------
    def _state(self, key: str):
        eid = self.conf.get(key)
        return self.hass.states.get(eid) if eid else None

    def _num(self, key: str) -> float | None:
        st = self._state(key)
        try:
            return float(st.state) if st else None
        except (TypeError, ValueError):
            return None

    def _burner_on(self) -> bool:
        st = self._state(CONF_BURNER)
        return bool(st and str(st.state).lower() in ON_STATES)

    def _ww_mode(self) -> bool:
        st = self._state(CONF_VALVE)
        return bool(st and any(w in str(st.state).lower() for w in WW_WORDS))

    # ---- lifecycle -----------------------------------------------------
    async def async_start(self) -> None:
        self.engine.load(await self.store.async_load())
        self.engine.burner_on_since = None  # don't count downtime as burner run
        self.engine.last_tick = None
        now = dt_util.now()
        if self._burner_on():
            self.engine.burner(True, now.timestamp(), now.date(), self._num(CONF_GAS))
        self._tick(now)
        self._unsubs.append(async_track_state_change_event(
            self.hass, [self.conf[CONF_BURNER]], self._on_burner))
        self._unsubs.append(async_track_time_interval(self.hass, self._on_tick, TICK))
        self._unsubs.append(self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._on_stop))

    async def async_stop(self) -> None:
        for u in self._unsubs:
            try:
                u()
            except ValueError:
                pass
        self._unsubs.clear()
        await self.store.async_save(self.engine.to_dict())

    async def _on_stop(self, _event) -> None:
        await self.store.async_save(self.engine.to_dict())

    # ---- events --------------------------------------------------------
    @callback
    def _on_burner(self, event: Event) -> None:
        new = event.data.get("new_state")
        if new is None or new.state in ("unknown", "unavailable"):
            return
        now = dt_util.now()
        self._tick(now)  # integrate up to the switch moment first
        self.engine.burner(str(new.state).lower() in ON_STATES, now.timestamp(), now.date(), self._num(CONF_GAS))
        self._changed()

    @callback
    def _on_tick(self, _now) -> None:
        self._tick(dt_util.now())
        self._changed()

    def _tick(self, now) -> None:
        self.engine.tick(
            now.timestamp(), now.date(),
            burner_on=self._burner_on(),
            ret=self._num(CONF_RETURN),
            mod=self._num(CONF_MODULATION),
            outside=self._num(CONF_OUTSIDE),
            ww_mode=self._ww_mode(),
            gas=self._num(CONF_GAS),
        )

    @callback
    def _changed(self) -> None:
        self.store.async_delay_save(self.engine.to_dict, 120)
        for cb in list(self._listeners):
            cb()

    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    # ---- results -------------------------------------------------------
    def today(self) -> dict:
        return self.engine.today_summary(dt_util.now()) or {}

    def rolling(self, days: int = 7) -> dict:
        return self.engine.rolling(dt_util.now(), days)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    opt = SurtrOptimizer(hass, entry)
    await opt.async_start()
    entry.runtime_data = opt
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.async_stop()
    return ok


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
