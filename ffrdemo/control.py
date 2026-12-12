# FFR control, two levels:
#   fleet level -> splits the MW commitment between sites
#   site level  -> splits the site's share between battery, IT load and cooling
#
# NaiveFleet / NaiveSite : equal split, fastest resources first, ignores limits
# SafeFleet / SafeSite   : each site says what it can give safely, fleet splits in
#                          proportion, site uses IT load first and battery only as a bridge


class FfrTrigger:
    # on at f <= 49.7 Hz, off again when f >= 49.9 Hz and at least hold_s has passed
    def __init__(self, f_on=49.7, f_off=49.9, hold_s=30.0):
        self.f_on = f_on
        self.f_off = f_off
        self.hold_s = hold_s
        self.active = False
        self.t_on = None

    def update(self, f, t):
        if not self.active and f <= self.f_on:
            self.active = True
            self.t_on = t
        elif self.active and f >= self.f_off and t - self.t_on >= self.hold_s:
            self.active = False
        return self.active


# ---------- naive ----------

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
        share = commitment / len(sites)
        return [share] * len(sites)


# ---------- safe ----------

class SafeSite:
    def __init__(self, reserve=0.20, soc_margin=0.02, t_limit=27.0, t_margin=0.3,
                 hold_s=30.0, flex_use=0.9):
        self.reserve = reserve
        self.soc_margin = soc_margin
        self.t_limit = t_limit
        self.t_margin = t_margin
        self.hold_s = hold_s
        self.flex_use = flex_use   # only use 90 % of flexible IT, keep some margin

    def battery_limit(self, site):
        # power we can hold for hold_s without going under reserve + margin.
        # recalculated every step -> output fades out and SoC never crosses the reserve
        p = site.p
        spare_mwh = max(0.0, site.soc - self.reserve - self.soc_margin) * p.batt_mwh
        return min(p.batt_pmax, spare_mwh * 3600.0 / self.hold_s)

    def cooling_limit(self, site):
        # biggest cut where steady-state temp stays under the limit
        p = site.p
        cut = (self.t_limit - self.t_margin - p.t_base) / p.k_temp
        return max(0.0, min(p.cool_max_cut * p.p_cool_nom, cut))

    def headroom(self, site):
        return self.flex_use * site.p.p_flex + self.cooling_limit(site) + self.battery_limit(site)

    def allocate(self, site, target):
        it = min(target, self.flex_use * site.p.p_flex)
        cool = min(self.cooling_limit(site), max(0.0, target - it))
        # battery covers the gap while IT throttling is still ramping
        batt = min(self.battery_limit(site), max(0.0, target - site.it_cut - cool))
        return batt, it, cool


class SafeFleet:
    site_ctrl = SafeSite()

    def dispatch(self, sites, commitment):
        heads = [self.site_ctrl.headroom(s) for s in sites]
        total = sum(heads)
        if total <= commitment:
            # not enough safe headroom - give what we can, the monitor will flag the shortfall
            return heads
        return [commitment * h / total for h in heads]
