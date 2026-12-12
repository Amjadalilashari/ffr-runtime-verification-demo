"""Unit tests for the STL monitor and a few end-to-end checks of the simulation."""
import pytest

from ffrdemo.control import NaiveFleet, SafeFleet
from ffrdemo.sim import Scenario, run
from ffrdemo.stl import Always, Eventually, Monitor, Sig

DT = 1.0


def test_predicate_robustness_is_the_margin():
    sig = {"x": [3.0, 1.0]}
    assert (Sig("x") >= 2.0).rob(sig, 0, DT) == pytest.approx(1.0)
    assert (Sig("x") >= 2.0).rob(sig, 1, DT) == pytest.approx(-1.0)
    assert (Sig("x") <= 2.0).rob(sig, 1, DT) == pytest.approx(1.0)


def test_eventually_and_always_use_the_window():
    sig = {"x": [0, 0, 5, 0]}
    assert Eventually(Sig("x") >= 1, 0, 2).rob(sig, 0, DT) > 0   # 5 arrives at t=2
    assert Eventually(Sig("x") >= 1, 0, 1).rob(sig, 0, DT) < 0   # too late for a 1 s window
    assert Always(Sig("x") >= 0, 0, 3).rob(sig, 0, DT) >= 0


def test_implication_only_matters_when_triggered():
    rule = (Sig("f") <= 49.7).implies(Eventually(Sig("p") >= 1, 0, 1))
    calm = {"f": [50.0, 50.0], "p": [0, 0]}
    late = {"f": [49.6, 49.6, 49.6], "p": [0, 0, 1]}
    ontime = {"f": [49.6, 49.6], "p": [0, 2]}
    assert rule.rob(calm, 0, DT) > 0
    assert rule.rob(late, 0, DT) < 0
    assert rule.rob(ontime, 0, DT) > 0


def test_monitor_reports_first_violation_and_delay():
    rule = Eventually(Sig("x") >= 1, 0, 2)
    m = Monitor("r", rule, DT)
    assert m.delay == 2
    sig = {"x": []}
    for i, v in enumerate([1, 0, 0, 0, 0, 1]):
        sig["x"].append(v)
        m.step(sig, i + 1)
    assert m.first_violation_s == 1.0   # at t=1 nothing >= 1 arrives within 2 s
    assert len(m.robustness) == 4        # last 2 samples cannot be decided yet


def test_safe_controller_keeps_limits_where_naive_breaks_them():
    hot = Scenario(name="hot", trip_mw=100, t_base=25.5, duration=90)
    _, naive = run(hot, NaiveFleet())
    _, safe = run(hot, SafeFleet())
    assert not naive[1].ok          # naive overheats the room
    assert all(m.ok for m in safe)  # safe meets every rule


def test_monitor_flags_an_unsafe_commitment():
    night = Scenario(name="night", trip_mw=140, soc0=0.26, p_flex=0.1, duration=90)
    _, naive = run(night, NaiveFleet())
    _, safe = run(night, SafeFleet())
    assert not naive[0].ok                    # naive keeps the promise by draining the reserve
    assert safe[0].ok and not safe[3].ok      # safe protects the reserve; response shortfall is reported
