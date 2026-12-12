import pytest

from ffrdemo.control import NaiveFleet, SafeFleet
from ffrdemo.sim import Scenario, run
from ffrdemo.stl import Always, Eventually, Monitor, Sig

DT = 1.0


def test_predicate():
    sig = {"x": [3.0, 1.0]}
    assert (Sig("x") >= 2.0).rob(sig, 0, DT) == pytest.approx(1.0)
    assert (Sig("x") >= 2.0).rob(sig, 1, DT) == pytest.approx(-1.0)
    assert (Sig("x") <= 2.0).rob(sig, 1, DT) == pytest.approx(1.0)


def test_windows():
    sig = {"x": [0, 0, 5, 0]}
    assert Eventually(Sig("x") >= 1, 0, 2).rob(sig, 0, DT) > 0
    assert Eventually(Sig("x") >= 1, 0, 1).rob(sig, 0, DT) < 0  # 5 comes too late
    assert Always(Sig("x") >= 0, 0, 3).rob(sig, 0, DT) >= 0


def test_implies():
    rule = (Sig("f") <= 49.7).implies(Eventually(Sig("p") >= 1, 0, 1))
    assert rule.rob({"f": [50.0, 50.0], "p": [0, 0]}, 0, DT) > 0         # not triggered
    assert rule.rob({"f": [49.6] * 3, "p": [0, 0, 1]}, 0, DT) < 0         # too slow
    assert rule.rob({"f": [49.6, 49.6], "p": [0, 2]}, 0, DT) > 0          # in time


def test_monitor_delay():
    m = Monitor("r", Eventually(Sig("x") >= 1, 0, 2), DT)
    assert m.delay == 2
    sig = {"x": []}
    for i, v in enumerate([1, 0, 0, 0, 0, 1]):
        sig["x"].append(v)
        m.step(sig, i + 1)
    assert m.first_violation_s == 1.0
    assert len(m.robustness) == 4  # last two samples not decided yet


def test_hot_day():
    sc = Scenario(name="hot", trip_mw=100, t_base=25.5, duration=90)
    _, naive = run(sc, NaiveFleet())
    _, safe = run(sc, SafeFleet())
    assert not naive[1].ok           # room too hot
    assert all(m.ok for m in safe)


def test_night_low_battery():
    sc = Scenario(name="night", trip_mw=140, soc0=0.26, p_flex=0.1, duration=90)
    _, naive = run(sc, NaiveFleet())
    _, safe = run(sc, SafeFleet())
    assert not naive[0].ok                 # naive goes under the battery reserve
    assert safe[0].ok and not safe[3].ok   # safe keeps the reserve, response shortfall gets flagged
