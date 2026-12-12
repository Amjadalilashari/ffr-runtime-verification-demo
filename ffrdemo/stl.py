# Minimal STL (signal temporal logic) with robustness, for discrete-time traces.
#
# Robustness at sample k:  > 0 rule holds (value = margin), < 0 rule violated.
# Times a, b are in seconds, dt is the sample time.
#
# Usage:
#   rule = Sig("soc") >= 0.2
#   rule = (Sig("f") <= 49.7).implies(Eventually(Sig("p_ffr") >= 14.25, 0, 1.3))
#
# I wrote this myself instead of using rtamt so I could see exactly what happens.
# TODO: cross-check results against rtamt.

import math


class Formula:
    def rob(self, sig, k, dt):
        raise NotImplementedError

    def horizon_s(self):
        # how far ahead (s) the formula needs data
        return 0.0

    def __and__(self, other):
        return And(self, other)

    def __or__(self, other):
        return Or(self, other)

    def __invert__(self):
        return Not(self)

    def implies(self, other):
        # a -> b  ==  (not a) or b
        return Or(Not(self), other)


class Sig:
    # lets me write Sig("x") >= 3 instead of Pred("x", ">=", 3)
    def __init__(self, name):
        self.name = name

    def __ge__(self, c):
        return Pred(self.name, ">=", c)

    def __le__(self, c):
        return Pred(self.name, "<=", c)


class Pred(Formula):
    def __init__(self, name, op, c):
        if op not in (">=", "<="):
            raise ValueError("op must be >= or <=")
        self.name, self.op, self.c = name, op, float(c)

    def rob(self, sig, k, dt):
        v = sig[self.name][k]
        if self.op == ">=":
            return v - self.c
        return self.c - v

    def __repr__(self):
        return f"({self.name} {self.op} {self.c:g})"


class Not(Formula):
    def __init__(self, phi):
        self.phi = phi

    def rob(self, sig, k, dt):
        return -self.phi.rob(sig, k, dt)

    def horizon_s(self):
        return self.phi.horizon_s()


class And(Formula):
    def __init__(self, a, b):
        self.a, self.b = a, b

    def rob(self, sig, k, dt):
        return min(self.a.rob(sig, k, dt), self.b.rob(sig, k, dt))

    def horizon_s(self):
        return max(self.a.horizon_s(), self.b.horizon_s())


class Or(Formula):
    def __init__(self, a, b):
        self.a, self.b = a, b

    def rob(self, sig, k, dt):
        return max(self.a.rob(sig, k, dt), self.b.rob(sig, k, dt))

    def horizon_s(self):
        return max(self.a.horizon_s(), self.b.horizon_s())


class Eventually(Formula):
    # F[a,b] phi : phi is true at least once in [t+a, t+b]
    def __init__(self, phi, a, b):
        assert 0 <= a <= b
        self.phi, self.a, self.b = phi, a, b

    def rob(self, sig, k, dt):
        i0, i1 = k + round(self.a / dt), k + round(self.b / dt)
        return max(self.phi.rob(sig, i, dt) for i in range(i0, i1 + 1))

    def horizon_s(self):
        return self.b + self.phi.horizon_s()


class Always(Formula):
    # G[a,b] phi : phi is true for the whole of [t+a, t+b]
    def __init__(self, phi, a, b):
        assert 0 <= a <= b
        self.phi, self.a, self.b = phi, a, b

    def rob(self, sig, k, dt):
        i0, i1 = k + round(self.a / dt), k + round(self.b / dt)
        return min(self.phi.rob(sig, i, dt) for i in range(i0, i1 + 1))

    def horizon_s(self):
        return self.b + self.phi.horizon_s()


class Monitor:
    """Online check of G(phi), i.e. phi must hold at every sample.

    Call step() every time a new sample is added. If phi looks ahead (e.g. F[0,1.3]),
    the verdict for sample k is only known 1.3 s later, so the monitor lags by that much.
    """

    def __init__(self, name, phi, dt):
        self.name = name
        self.phi = phi
        self.dt = dt
        self.delay = round(phi.horizon_s() / dt)  # in samples
        self.robustness = []
        self.first_violation_s = None

    def step(self, sig, n_samples):
        k = len(self.robustness)
        while k + self.delay <= n_samples - 1:
            r = self.phi.rob(sig, k, self.dt)
            self.robustness.append(r)
            if r < 0 and self.first_violation_s is None:
                self.first_violation_s = k * self.dt
            k += 1

    @property
    def ok(self):
        return self.first_violation_s is None

    @property
    def worst(self):
        if not self.robustness:
            return math.inf
        return min(self.robustness)
