# Closed loop: grid -> trigger -> fleet controller -> sites -> grid,
# with the STL monitors running every step.

from dataclasses import dataclass, field

import numpy as np

from .control import FfrTrigger
from .models import Grid, Site, SiteParams
from .stl import Eventually, Monitor, Sig

DT = 0.05  # s

# limits used in the rules
SOC_RESERVE = 0.20
T_LIMIT = 27.0      # degC, server inlet
F_ON = 49.7         # Hz, FFR activation
T_RESPONSE = 1.3    # s, full activation time (Nordic FFR uses 0.7-1.3 s)


@dataclass
class Scenario:
    name: str
    trip_mw: float = 100.0       # generation lost at t_event
    t_event: float = 2.0
    duration: float = 120.0
    commitment_mw: float = 15.0  # what the fleet promised to deliver
    n_sites: int = 20
    soc0: float = 0.8
    t_base: float = 23.0
    p_flex: float = 0.5
    seed: int = 1
    site_overrides: dict = field(default_factory=dict)

    def sites(self):
        # sites are not identical: small random spread around the scenario values
        rng = np.random.default_rng(self.seed)
        out = []
        for i in range(self.n_sites):
            soc0 = np.clip(self.soc0 + rng.normal(0, 0.01), self.soc0 - 0.02, 1.0)
            t_base = self.t_base + rng.normal(0, 0.3)
            p_flex = max(0.0, self.p_flex * rng.uniform(0.7, 1.3))
            out.append(SiteParams(name=f"site{i:02d}", soc0=float(soc0), t_base=float(t_base),
                                  p_flex=float(p_flex), **self.site_overrides))
        return out


def specs(commitment_mw):
    # each rule is checked as G(rule) by a Monitor
    f, p = Sig("f"), Sig("p_ffr")
    return {
        "battery reserve": Sig("soc_min") >= SOC_RESERVE,
        "thermal limit": Sig("t_in_max") <= T_LIMIT,
        "critical IT": Sig("it_margin_min") >= 0.0,
        "FFR response": (f <= F_ON).implies(Eventually(p >= 0.95 * commitment_mw, 0, T_RESPONSE)),
    }


def run(sc, fleet_ctrl=None, dt=DT):
    # fleet_ctrl=None -> no FFR at all (reference case)
    grid = Grid()
    sites = [Site(p, dt) for p in sc.sites()]
    trig = FfrTrigger()
    monitors = [Monitor(name, rule, dt) for name, rule in specs(sc.commitment_mw).items()]

    names = ["t", "f", "p_ffr", "soc_min", "t_in_max", "it_margin_min", "batt", "it", "cool", "active"]
    sig = {n: [] for n in names}
    f = grid.f0
    n_steps = round(sc.duration / dt)

    for k in range(n_steps):
        t = k * dt
        active = fleet_ctrl is not None and trig.update(f, t)

        if active:
            shares = fleet_ctrl.dispatch(sites, sc.commitment_mw)
            for s, share in zip(sites, shares):
                s.step(*fleet_ctrl.site_ctrl.allocate(s, share))
        else:
            for s in sites:
                s.step(0.0, 0.0, 0.0)

        p_ffr = sum(s.p_ffr for s in sites)
        p_lost = sc.trip_mw if t >= sc.t_event else 0.0
        f = grid.step(dt, p_lost, p_ffr)

        # the monitors only see the worst site for each limit
        sig["t"].append(t)
        sig["f"].append(f)
        sig["p_ffr"].append(p_ffr)
        sig["soc_min"].append(min(s.soc for s in sites))
        sig["t_in_max"].append(max(s.t_in for s in sites))
        sig["it_margin_min"].append(min(s.it_margin for s in sites))
        sig["batt"].append(sum(s.batt for s in sites))
        sig["it"].append(sum(s.it_cut for s in sites))
        sig["cool"].append(sum(s.cool_cut for s in sites))
        sig["active"].append(float(active))

        for m in monitors:
            m.step(sig, k + 1)

    return {n: np.array(v) for n, v in sig.items()}, monitors


def scenario_matrix():
    # 3 trip sizes x 4 operating conditions = 12 scenarios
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
