"""Closed-loop simulation: grid + fleet of sites + controller + runtime monitors."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from .control import FfrTrigger
from .models import Grid, Site, SiteParams
from .stl import Eventually, Monitor, Sig

DT = 0.05  # s


@dataclass
class Scenario:
    name: str
    trip_mw: float = 100.0          # generation lost at t_event
    t_event: float = 2.0
    duration: float = 120.0
    commitment_mw: float = 15.0     # FFR the fleet has promised to deliver
    n_sites: int = 20
    soc0: float = 0.8
    t_base: float = 23.0
    p_flex: float = 0.5
    seed: int = 1
    site_overrides: dict = field(default_factory=dict)

    def sites(self):
        """Heterogeneous fleet: each site differs a little from the scenario average."""
        rng = np.random.default_rng(self.seed)
        out = []
        for i in range(self.n_sites):
            out.append(SiteParams(
                name=f"site{i:02d}",
                soc0=float(np.clip(self.soc0 + rng.normal(0, 0.01), self.soc0 - 0.02, 1.0)),
                t_base=float(self.t_base + rng.normal(0, 0.3)),
                p_flex=float(max(0.0, self.p_flex * rng.uniform(0.7, 1.3))),
                **self.site_overrides,
            ))
        return out


# Safety and performance rules, written in STL. Each is checked as G(rule).
SOC_RESERVE, T_LIMIT, F_ON, T_RESPONSE = 0.20, 27.0, 49.7, 1.3


def specs(commitment_mw):
    f, p = Sig("f"), Sig("p_ffr")
    return {
        "battery reserve  G(soc_min >= 0.20)": Sig("soc_min") >= SOC_RESERVE,
        "thermal limit    G(t_in_max <= 27.0)": Sig("t_in_max") <= T_LIMIT,
        "critical IT load G(it_margin_min >= 0)": Sig("it_margin_min") >= 0.0,
        "FFR response     G(f <= 49.7 -> F[0,1.3] p_ffr >= 0.95 C)":
            (f <= F_ON).implies(Eventually(p >= 0.95 * commitment_mw, 0, T_RESPONSE)),
    }


def run(scenario: Scenario, fleet_ctrl=None, dt=DT):
    """Simulate one scenario. fleet_ctrl=None runs without FFR (reference case)."""
    grid = Grid()
    sites = [Site(p, dt) for p in scenario.sites()]
    trig = FfrTrigger()
    monitors = [Monitor(n, phi, dt) for n, phi in specs(scenario.commitment_mw).items()]
    sig = {k: [] for k in ("t", "f", "p_ffr", "soc_min", "t_in_max", "it_margin_min",
                           "batt", "it", "cool", "active")}
    f = grid.f0
    for k in range(round(scenario.duration / dt)):
        t = k * dt
        active = fleet_ctrl is not None and trig.update(f, t)
        shares = fleet_ctrl.dispatch(sites, scenario.commitment_mw) if active else [0.0] * len(sites)
        for s, share in zip(sites, shares):
            cmd = fleet_ctrl.site_ctrl.allocate(s, share) if active else (0.0, 0.0, 0.0)
            s.step(*cmd)
        p_ffr = sum(s.p_ffr for s in sites)
        p_lost = scenario.trip_mw if t >= scenario.t_event else 0.0
        f = grid.step(dt, p_lost, p_ffr)
        for name, v in (("t", t), ("f", f), ("p_ffr", p_ffr),
                        ("soc_min", min(s.soc for s in sites)),
                        ("t_in_max", max(s.t_in for s in sites)),
                        ("it_margin_min", min(s.it_margin for s in sites)),
                        ("batt", sum(s.batt for s in sites)),
                        ("it", sum(s.it_cut for s in sites)),
                        ("cool", sum(s.cool_cut for s in sites)),
                        ("active", float(active))):
            sig[name].append(v)
        for m in monitors:  # runtime verification: checked while the simulation runs
            m.step(sig, k + 1)
    return {k: np.array(v) for k, v in sig.items()}, monitors


def scenario_matrix():
    """Automated grid-event scenarios: 3 event sizes x 4 operating conditions."""
    conditions = {
        "normal": {},
        "hot day": {"t_base": 25.5},
        "low battery": {"soc0": 0.26},
        "night, low battery": {"soc0": 0.26, "p_flex": 0.1},
    }
    out = []
    for trip in (60.0, 100.0, 140.0):
        for cname, kw in conditions.items():
            out.append(Scenario(name=f"{cname}, {trip:.0f} MW trip", trip_mw=trip, **kw))
    return out


__all__ = ["Scenario", "run", "scenario_matrix", "specs", "DT", "replace"]
