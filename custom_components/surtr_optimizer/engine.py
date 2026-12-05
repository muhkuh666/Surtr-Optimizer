"""Pure-Python accounting engine for Surtr Optimizer (no Home Assistant imports).

Collects burner runs, condensing time, modulation, outside temperature and gas
consumption per day and derives efficiency KPIs.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime

HISTORY_DAYS = 90
MIN_RUN_S = 20  # runs shorter than this are ignored (sensor glitches)


@dataclass
class DayStats:
    day: str
    starts: int = 0
    starts_hz: int = 0
    starts_ww: int = 0
    run_s: float = 0.0
    run_s_hz: float = 0.0
    run_s_ww: float = 0.0
    on_s: float = 0.0          # sampled burner-on time
    cond_s: float = 0.0        # burner on and return temp below threshold
    mod_s: float = 0.0         # integral of modulation % over burner-on time
    ret_s: float = 0.0         # integral of return temp over burner-on time
    ta_s: float = 0.0          # integral of outside temp
    ta_n: float = 0.0          # seconds with outside temp
    est_kwh: float = 0.0       # estimated energy from modulation x nominal power
    gas_start: float | None = None
    gas_end: float | None = None
    shortest_run_s: float | None = None

    # ---- derived -------------------------------------------------------
    def avg_run_min(self) -> float | None:
        return self.run_s / self.starts / 60 if self.starts else None

    def ta_mean(self) -> float | None:
        return self.ta_s / self.ta_n if self.ta_n else None

    def cond_share(self) -> float | None:
        return self.cond_s / self.on_s * 100 if self.on_s else None

    def avg_mod(self) -> float | None:
        return self.mod_s / self.on_s if self.on_s else None

    def avg_return(self) -> float | None:
        return self.ret_s / self.on_s if self.on_s else None

    def gas_delta(self) -> float | None:
        if self.gas_start is None or self.gas_end is None:
            return None
        d = self.gas_end - self.gas_start
        return d if d >= 0 else None

    def degree_days(self, room: float, limit: float, fraction: float = 1.0) -> float | None:
        """Gradtagzahl G(room)/(limit) for the (partial) day."""
        tm = self.ta_mean()
        if tm is None:
            return None
        return (room - tm) * fraction if tm < limit else 0.0


@dataclass
class Settings:
    cond_threshold: float = 45.0
    room_temp: float = 20.0
    heat_limit: float = 15.0
    gas_factor: float = 10.3     # kWh per gas unit (1.0 if meter already in kWh)
    nominal_kw: float = 0.0      # 0 = no estimate
    takt_good_min: float = 15.0


@dataclass
class Engine:
    settings: Settings = field(default_factory=Settings)
    today: DayStats | None = None
    history: list[dict] = field(default_factory=list)
    burner_on_since: float | None = None
    run_ww_s: float = 0.0
    run_total_s: float = 0.0
    last_tick: float | None = None

    # ---- persistence ---------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "today": asdict(self.today) if self.today else None,
            "history": self.history,
            "burner_on_since": self.burner_on_since,
            "run_ww_s": self.run_ww_s,
            "run_total_s": self.run_total_s,
            "last_tick": self.last_tick,
        }

    def load(self, data: dict | None) -> None:
        if not data:
            return
        if data.get("today"):
            self.today = DayStats(**data["today"])
        self.history = data.get("history") or []
        self.burner_on_since = data.get("burner_on_since")
        self.run_ww_s = data.get("run_ww_s") or 0.0
        self.run_total_s = data.get("run_total_s") or 0.0
        self.last_tick = data.get("last_tick")

    # ---- day handling --------------------------------------------------
    def _ensure_day(self, d: date, gas: float | None) -> DayStats:
        key = d.isoformat()
        if self.today is None:
            self.today = DayStats(day=key, gas_start=gas, gas_end=gas)
        elif self.today.day != key:
            self._close_day(gas)
            self.today = DayStats(day=key, gas_start=gas, gas_end=gas)
        return self.today

    def _close_day(self, gas: float | None) -> None:
        t = self.today
        if t is None:
            return
        if gas is not None:
            t.gas_end = gas
        self.history.append(self.summary(t, 1.0))
        self.history = self.history[-HISTORY_DAYS:]

    # ---- events --------------------------------------------------------
    def burner(self, on: bool, ts: float, d: date, gas: float | None = None) -> None:
        day = self._ensure_day(d, gas)
        if on and self.burner_on_since is None:
            self.burner_on_since = ts
            self.run_ww_s = 0.0
            self.run_total_s = 0.0
        elif not on and self.burner_on_since is not None:
            dur = ts - self.burner_on_since
            self.burner_on_since = None
            if dur < MIN_RUN_S:
                return
            ww = self.run_total_s > 0 and self.run_ww_s / self.run_total_s > 0.5
            day.starts += 1
            day.run_s += dur
            if ww:
                day.starts_ww += 1
                day.run_s_ww += dur
            else:
                day.starts_hz += 1
                day.run_s_hz += dur
            if day.shortest_run_s is None or dur < day.shortest_run_s:
                day.shortest_run_s = dur

    def tick(self, ts: float, d: date, *, burner_on: bool, ret: float | None, mod: float | None,
             outside: float | None, ww_mode: bool, gas: float | None) -> None:
        """Integrate the time since the last tick with the given (current) values."""
        day = self._ensure_day(d, gas)
        if gas is not None:
            if day.gas_start is None or gas < (day.gas_start or 0):
                day.gas_start = gas
            day.gas_end = gas
        if self.last_tick is None or ts <= self.last_tick:
            self.last_tick = ts
            return
        dt = min(ts - self.last_tick, 600)  # cap gaps (restart, downtime)
        self.last_tick = ts
        if outside is not None:
            day.ta_s += outside * dt
            day.ta_n += dt
        if burner_on:
            day.on_s += dt
            self.run_total_s += dt
            if ww_mode:
                self.run_ww_s += dt
            if ret is not None:
                day.ret_s += ret * dt
                if ret < self.settings.cond_threshold:
                    day.cond_s += dt
            if mod is not None:
                day.mod_s += mod * dt
                if self.settings.nominal_kw:
                    day.est_kwh += self.settings.nominal_kw * mod / 100 * dt / 3600

    # ---- results -------------------------------------------------------
    def summary(self, t: DayStats, fraction: float) -> dict:
        s = self.settings
        gd = t.gas_delta()
        kwh = gd * s.gas_factor if gd is not None else (t.est_kwh if s.nominal_kw else None)
        dd = t.degree_days(s.room_temp, s.heat_limit, fraction)
        return {
            "day": t.day,
            "starts": t.starts,
            "starts_hz": t.starts_hz,
            "starts_ww": t.starts_ww,
            "run_h": round(t.run_s / 3600, 3),
            "avg_run_min": _r(t.avg_run_min(), 1),
            "avg_run_hz_min": _r(t.run_s_hz / t.starts_hz / 60 if t.starts_hz else None, 1),
            "avg_run_ww_min": _r(t.run_s_ww / t.starts_ww / 60 if t.starts_ww else None, 1),
            "shortest_run_min": _r(t.shortest_run_s / 60 if t.shortest_run_s else None, 1),
            "cond_share": _r(t.cond_share(), 1),
            "avg_mod": _r(t.avg_mod(), 1),
            "avg_return": _r(t.avg_return(), 1),
            "ta_mean": _r(t.ta_mean(), 1),
            "gas": _r(gd, 3),
            "kwh": _r(kwh, 2),
            "kwh_source": "meter" if gd is not None else ("estimate" if s.nominal_kw else None),
            "degree_days": _r(dd, 2),
            "kwh_per_dd": _r(kwh / dd if kwh is not None and dd else None, 2),
        }

    def today_summary(self, now: datetime) -> dict | None:
        if self.today is None:
            return None
        frac = (now.hour * 3600 + now.minute * 60 + now.second) / 86400
        return self.summary(self.today, max(frac, 1 / 1440))

    def rolling(self, now: datetime, days: int = 7) -> dict:
        """Aggregate the last `days` complete days (falls back to today if no history)."""
        rows = self.history[-days:]
        if not rows:
            t = self.today_summary(now)
            rows = [t] if t else []
        if not rows:
            return {}
        starts = sum(r["starts"] for r in rows)
        run_h = sum(r["run_h"] for r in rows)
        kwh_rows = [r for r in rows if r.get("kwh") is not None]
        dd_rows = [r for r in kwh_rows if r.get("degree_days")]
        kwh = sum(r["kwh"] for r in kwh_rows) if kwh_rows else None
        kwh_dd = sum(r["kwh"] for r in dd_rows)
        dd = sum(r["degree_days"] for r in dd_rows)
        cond = [r["cond_share"] * r["run_h"] for r in rows if r.get("cond_share") is not None]
        cond_w = sum(r["run_h"] for r in rows if r.get("cond_share") is not None)
        ww_starts = sum(r["starts_ww"] for r in rows)
        res = {
            "days": len(rows),
            "starts": starts,
            "starts_per_day": _r(starts / len(rows), 1),
            "avg_run_min": _r(run_h * 60 / starts if starts else None, 1),
            "cond_share": _r(sum(cond) / cond_w if cond_w else None, 1),
            "kwh": _r(kwh, 1),
            "degree_days": _r(sum(r["degree_days"] or 0 for r in rows), 1),
            "kwh_per_dd": _r(kwh_dd / dd if dd else None, 2),
            "ww_start_share": _r(ww_starts / starts * 100 if starts else None, 0),
        }
        res["score"] = self.score(res)
        return res

    def score(self, r: dict) -> int | None:
        """0-100: half cycling quality (avg run vs. target), half condensing share."""
        run, cond = r.get("avg_run_min"), r.get("cond_share")
        if run is None and cond is None:
            return None
        parts, weight = 0.0, 0.0
        if run is not None:
            parts += min(1.0, run / self.settings.takt_good_min) * 50
            weight += 50
        if cond is not None:
            parts += min(100.0, cond) / 100 * 50
            weight += 50
        return round(parts / weight * 100)


def _r(v, n):
    return None if v is None else round(v, n)
