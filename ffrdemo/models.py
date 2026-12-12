# Grid frequency model + one edge datacenter site.
# Both are first-order / very simplified. Fine for testing the control and the
# monitor, not for real numbers.

from collections import deque
from dataclasses import dataclass


class Grid:
    # One-area swing equation with one governor (primary control):
    #   d(df)/dt = f0 / (2 H S) * (P_gov + P_ffr - P_lost - D*S*df/f0)
    # Units: MW, Hz, s. D in pu/pu.

    def __init__(self, s_base_mw=1000.0, h_s=4.0, damping=1.0, droop=0.05, t_gov_s=3.0, f0=50.0):
        self.s = s_base_mw
        self.h = h_s
        self.d = damping
        self.r = droop
        self.t_gov = t_gov_s
        self.f0 = f0
        self.df = 0.0      # Hz
        self.p_gov = 0.0   # MW

    def step(self, dt, p_lost_mw, p_ffr_mw):
        # p_ffr > 0 = load reduced, helps the grid
        p_net = self.p_gov + p_ffr_mw - p_lost_mw - self.d * self.s * self.df / self.f0
        self.df += self.f0 / (2 * self.h * self.s) * p_net * dt
        # governor: first order towards droop target
        p_target = -(self.s / self.r) * (self.df / self.f0)
        self.p_gov += (p_target - self.p_gov) / self.t_gov * dt
        return self.f0 + self.df


@dataclass
class SiteParams:
    name: str
    p_critical: float = 1.2    # MW, IT load that must never be cut
    p_flex: float = 0.5        # MW, batch jobs that can be paused
    p_cool_nom: float = 0.5    # MW
    batt_mwh: float = 0.25     # UPS
    batt_pmax: float = 1.0     # MW
    soc0: float = 0.8
    t_base: float = 23.0       # inlet temp with normal cooling, degC
    k_temp: float = 10.0       # degC per MW of cooling cut (steady state)
    tau_temp_s: float = 60.0
    it_delay_s: float = 0.4    # scheduler needs some time before throttling acts
    it_ramp: float = 1.0       # MW/s
    cool_max_cut: float = 0.6  # max 60 % of cooling can be cut


class Site:
    # Three ways to give FFR:
    #   battery  - fast, but must keep a reserve for backup
    #   IT load  - pause batch jobs, slower (delay + ramp)
    #   cooling  - fast, but room heats up

    def __init__(self, p, dt):
        self.p = p
        self.dt = dt
        self.soc = p.soc0
        self.t_in = p.t_base
        self.batt = 0.0
        self.it_cut = 0.0
        self.cool_cut = 0.0
        n_delay = max(1, round(p.it_delay_s / dt))
        self._it_queue = deque([0.0] * n_delay)

    def step(self, cmd_batt, cmd_it, cmd_cool):
        p, dt = self.p, self.dt

        # battery (assume power follows command instantly)
        cmd_batt = min(max(cmd_batt, 0.0), p.batt_pmax)
        if self.soc <= 0.0:
            cmd_batt = 0.0
        self.batt = cmd_batt
        self.soc = max(0.0, self.soc - self.batt * dt / 3600.0 / p.batt_mwh)

        # IT throttling: delayed, then ramp limited.
        # Note: nothing here stops it cutting critical load - that is the controller's job.
        self._it_queue.append(min(max(cmd_it, 0.0), p.p_flex + p.p_critical))
        it_target = self._it_queue.popleft()
        max_step = p.it_ramp * dt
        self.it_cut += max(-max_step, min(max_step, it_target - self.it_cut))

        # cooling cut, instant
        self.cool_cut = min(max(cmd_cool, 0.0), p.cool_max_cut * p.p_cool_nom)

        # room temperature, first order
        t_eq = p.t_base + p.k_temp * self.cool_cut
        self.t_in += (t_eq - self.t_in) / p.tau_temp_s * dt

    @property
    def p_ffr(self):
        return self.batt + self.it_cut + self.cool_cut

    @property
    def it_margin(self):
        # how much IT load is still running above the critical level, must stay >= 0
        return self.p.p_flex - self.it_cut
