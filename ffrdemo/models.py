"""Simplified physical models: the grid frequency and one edge datacenter site.

These are deliberately simple, first-order models. They are good enough to show the
control and verification ideas, not to predict real numbers.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass


class Grid:
    """Single-area frequency model: aggregated swing equation plus one governor.

    2H/f0 * d(df)/dt = (P_gov + P_ffr - P_lost - D * S * df/f0) / S
    The governor (primary reserve) responds slowly, with time constant t_gov.
    """

    def __init__(self, s_base_mw=1000.0, h_s=4.0, damping=1.0, droop=0.05, t_gov_s=3.0, f0=50.0):
        self.s, self.h, self.d = s_base_mw, h_s, damping
        self.r, self.t_gov, self.f0 = droop, t_gov_s, f0
        self.df = 0.0     # frequency deviation, Hz
        self.p_gov = 0.0  # governor response, MW

    def step(self, dt, p_lost_mw, p_ffr_mw):
        """Advance one time step. p_ffr_mw > 0 means demand was reduced (helps the grid)."""
        p_net = self.p_gov + p_ffr_mw - p_lost_mw - self.d * self.s * self.df / self.f0
        self.df += self.f0 / (2 * self.h * self.s) * p_net * dt
        gov_target = -(self.s / self.r) * (self.df / self.f0)
        self.p_gov += (gov_target - self.p_gov) / self.t_gov * dt
        return self.f0 + self.df


@dataclass
class SiteParams:
    name: str
    p_critical: float = 1.2     # MW of IT load that must never be cut
    p_flex: float = 0.5         # MW of deferrable IT load (batch jobs) available now
    p_cool_nom: float = 0.5     # MW of cooling at normal operation
    batt_mwh: float = 0.25      # UPS battery energy
    batt_pmax: float = 1.0      # MW
    soc0: float = 0.8           # initial state of charge (0..1)
    t_base: float = 23.0        # server inlet temperature at normal cooling, deg C
    k_temp: float = 10.0        # deg C rise (steady state) per MW of cooling cut
    tau_temp_s: float = 60.0    # thermal time constant
    it_delay_s: float = 0.4     # time before workload throttling starts to act
    it_ramp: float = 1.0        # MW/s throttling ramp rate
    cool_max_cut: float = 0.6   # cooling can be cut by at most 60 %


class Site:
    """One edge datacenter: critical IT load, flexible IT load, cooling and a UPS battery.

    Three ways to reduce grid demand (= deliver FFR):
      battery  - fast (practically instant), limited by energy and by the backup reserve
      IT load  - throttle batch jobs; slower (delay + ramp), limited by flexible load
      cooling  - instant, but the room heats up
    """

    def __init__(self, p: SiteParams, dt: float):
        self.p, self.dt = p, dt
        self.soc = p.soc0
        self.t_in = p.t_base
        self.batt = 0.0
        self.it_cut = 0.0
        self.cool_cut = 0.0
        self._it_queue = deque([0.0] * max(1, round(p.it_delay_s / dt)))

    def step(self, cmd_batt, cmd_it, cmd_cool):
        p, dt = self.p, self.dt
        # battery: instant, limited by power rating and by an empty battery
        cmd_batt = min(max(cmd_batt, 0.0), p.batt_pmax)
        if self.soc <= 0.0:
            cmd_batt = 0.0
        self.batt = cmd_batt
        self.soc = max(0.0, self.soc - self.batt * dt / 3600.0 / p.batt_mwh)
        # IT throttling: the command arrives after a delay, then ramps.
        # Physically, throttling can reach critical workloads too; only the controller stops that.
        self._it_queue.append(min(max(cmd_it, 0.0), p.p_flex + p.p_critical))
        target = self._it_queue.popleft()
        step = p.it_ramp * dt
        self.it_cut += max(-step, min(step, target - self.it_cut))
        # cooling: instant
        self.cool_cut = min(max(cmd_cool, 0.0), p.cool_max_cut * p.p_cool_nom)
        # first-order thermal response to the cooling cut
        t_eq = p.t_base + p.k_temp * self.cool_cut
        self.t_in += (t_eq - self.t_in) / p.tau_temp_s * dt

    @property
    def p_ffr(self):
        return self.batt + self.it_cut + self.cool_cut

    @property
    def it_margin(self):
        """IT load still running above the critical level (must stay >= 0)."""
        return self.p.p_flex - self.it_cut
