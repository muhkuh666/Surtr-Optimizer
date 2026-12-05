import importlib.util
import pathlib
from datetime import date, datetime

p = pathlib.Path(__file__).parents[1] / "custom_components/surtr_optimizer/engine.py"
spec = importlib.util.spec_from_file_location("engine", p)
engine = importlib.util.module_from_spec(spec)
import sys; sys.modules["engine"] = engine
spec.loader.exec_module(engine)


def run_day(e, d, t0, runs, ww_runs=(), outside=4.0, ret=30.0, mod=30.0, gas0=1000.0, gas_per_h=0.5):
    """Simulate a day with 60 s ticks. runs: list of (start_min, dur_min)."""
    on_set = {}
    for s, dur in runs:
        for m in range(s, s + dur):
            on_set[m] = (s, dur)
    gas = gas0
    prev = False
    for m in range(0, 1440):
        ts = t0 + m * 60
        on = m in on_set
        ww = on and on_set[m][0] in ww_runs
        if on != prev:
            e.burner(on, ts, d, gas)
            prev = on
        if on:
            gas += gas_per_h / 60
        e.tick(ts, d, burner_on=on, ret=ret, mod=mod, outside=outside, ww_mode=ww, gas=gas)
    return gas


def test_day_accounting():
    e = engine.Engine(settings=engine.Settings(nominal_kw=14))
    d = date(2026, 12, 1)
    t0 = datetime(2026, 12, 1).timestamp()
    runs = [(60 * h, 8) for h in range(24)]  # 24 starts, 8 min each
    gas = run_day(e, d, t0, runs, ww_runs={360, 1080})
    s = e.today_summary(datetime(2026, 12, 1, 23, 59, 59))
    assert s["starts"] == 24
    assert s["starts_ww"] == 2 and s["starts_hz"] == 22
    assert abs(s["avg_run_min"] - 8.0) < 0.05
    assert s["cond_share"] == 100.0
    assert abs(s["gas"] - 24 * 8 / 60 * 0.5) < 0.01
    # roll over into next day
    e.tick(datetime(2026, 12, 2, 0, 0, 30).timestamp(), date(2026, 12, 2), burner_on=False,
           ret=30, mod=0, outside=4, ww_mode=False, gas=gas)
    assert len(e.history) == 1
    h = e.history[0]
    assert h["degree_days"] == 16.0  # 20 - 4
    assert h["kwh_source"] == "meter"
    assert abs(h["kwh_per_dd"] - h["kwh"] / 16) < 0.01
    r = e.rolling(datetime(2026, 12, 2, 1))
    assert r["starts"] == 24
    assert 0 < r["score"] <= 100


def test_short_glitch_ignored_and_persistence():
    e = engine.Engine()
    d = date(2026, 12, 1)
    e.burner(True, 1000, d)
    e.burner(False, 1005, d)
    assert e.today.starts == 0
    e2 = engine.Engine()
    e2.load(e.to_dict())
    assert e2.today.day == "2026-12-01"


def test_warm_day_no_degree_days():
    e = engine.Engine()
    d = date(2026, 6, 1)
    t0 = datetime(2026, 6, 1).timestamp()
    run_day(e, d, t0, [(400, 20)], outside=18.0)
    s = e.today_summary(datetime(2026, 6, 1, 23, 59))
    assert s["degree_days"] == 0.0 and s["kwh_per_dd"] is None
