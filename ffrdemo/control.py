"""Hierarchical FFR control: a fleet level that splits the commitment between sites,
and a site level that splits each site's share between battery, IT load and cooling.

Two versions are compared:
  naive  - equal split between sites; uses the "instant" resources first (cooling, battery)
           and does not look at the battery reserve or the room temperature
  safe   - each site reports how much it can deliver without breaking its limits,
           the fleet splits the commitment in proportion, and the site uses IT throttling
           as the main resource, with the battery only bridging the first seconds
"""
from __future__ import annotations


class FfrTrigger:
    """Activate when frequency falls to f_on; release when it is back above f_off
    and the minimum hold time has passed."""

    def __init__(self, f_on=49.7, f_off=49.9, hold_s=30.0):
        self.f_on, self.f_off, self.hold_s = f_on, f_off, hold_s
        self.active, self.t_on = False, None

    def update(self, f, t):
        if not self.active and f <= self.f_on:
            self.active, self.t_on = True, t
        elif self.active and f >= self.f_off and t - self.t_on >= self.hold_s:
            self.active = False
        return self.active


# ---------------------------------------------------------------- naive
class NaiveSite:
    def allocate(self, site, target):
        p = site.p
        cool = min(target, p.cool_max_cut * p.p_cool_nom)
        batt = min(target - cool, p.batt_pmax)
        it = max(0.0, target - cool - batt)
        return batt, it, cool


class NaiveFleet:
    site_ctrl = NaiveSite()

    def dispatch(self, sites, commitment):
        return [commitment / len(sites)] * len(sites)


# ---------------------------------------------------------------- safe
class SafeSite:
    """Respects three limits with a margin: battery reserve, inlet temperature, critical IT
    (uses at most 90 % of the flexible IT load)."""

    def __init__(self, reserve=0.20, soc_margin=0.02, t_limit=27.0, t_margin=0.3, hold_s=30.0, flex_use=0.9):
        self.reserve, self.soc_margin, self.flex_use = reserve, soc_margin, flex_use
        self.t_limit, self.t_margin, self.hold_s = t_limit, t_margin, hold_s

    def battery_limit(self, site):
        """Battery power that can be held for hold_s without going below reserve + margin.
        Recomputed every step, so the battery output fades out instead of crossing the reserve."""
        p = site.p
        spare_mwh = max(0.0, site.soc - self.reserve - self.soc_margin) * p.batt_mwh
        return min(p.batt_pmax, spare_mwh * 3600.0 / self.hold_s)

    def cooling_limit(self, site):
        """Largest cooling cut whose steady-state temperature stays below the limit."""
        p = site.p
        head = (self.t_limit - self.t_margin - p.t_base) / p.k_temp
        return max(0.0, min(p.cool_max_cut * p.p_cool_nom, head))

    def headroom(self, site):
        return self.flex_use * site.p.p_flex + self.cooling_limit(site) + self.battery_limit(site)

    def allocate(self, site, target):
        it = min(target, self.flex_use * site.p.p_flex)      # keep a margin above critical load
        cool = min(self.cooling_limit(site), max(0.0, target - it))
        batt = min(self.battery_limit(site), max(0.0, target - site.it_cut - cool))
        return batt, it, cool


class SafeFleet:
    site_ctrl = SafeSite()

    def dispatch(self, sites, commitment):
        heads = [self.site_ctrl.headroom(s) for s in sites]
        total = sum(heads)
        if total <= commitment:  # cannot meet the commitment safely: give what is safe
            return heads
        return [commitment * h / total for h in heads]
