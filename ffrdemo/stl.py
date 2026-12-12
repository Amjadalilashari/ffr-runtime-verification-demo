"""A small Signal Temporal Logic (STL) library with quantitative robustness.

Robustness is a number for each sample:
    > 0  the rule holds, and the value says by how much (the safety margin)
    < 0  the rule is violated, and the value says by how much

Example
-------
    soc = Sig("soc")
    rule = soc >= 0.20                          # "state of charge is at least 20 %"
    f, p = Sig("f"), Sig("p_ffr")
    rule = (f <= 49.7).implies(Eventually(p >= 14.25, 0, 1.3))
                                                # "if frequency is low, full response within 1.3 s"

A Monitor checks the safety property  G(rule)  ("the rule must hold at every sample")
while the simulation runs.
"""
from __future__ import annotations

import math


class Formula:
    """Base class. Times (a, b) are in seconds; dt is the sample time."""

    def rob(self, sig, k, dt):
        """Robustness of this formula at sample index k."""
        raise NotImplementedError

    def horizon_s(self):
        """How far into the future (seconds) this formula needs to look."""
        return 0.0

    # operators: a & b, a | b, ~a, a.implies(b)
    def __and__(self, other):
        return And(self, other)

    def __or__(self, other):
        return Or(self, other)

    def __invert__(self):
        return Not(self)

    def implies(self, other):
        return Or(Not(self), other)


class Sig:
    """A named signal, so rules can be written as  Sig("soc") >= 0.2."""

    def __init__(self, name):
        self.name = name

    def __ge__(self, c):
        return Pred(self.name, ">=", c)

    def __le__(self, c):
        return Pred(self.name, "<=", c)


class Pred(Formula):
    """Atomic rule  signal >= c  or  signal <= c."""

    def __init__(self, name, op, c):
        if op not in (">=", "<="):
            raise ValueError(op)
        self.name, self.op, self.c = name, op, float(c)

    def rob(self, sig, k, dt):
        v = sig[self.name][k]
        return v - self.c if self.op == ">=" else self.c - v

    def __repr__(self):
        return f"({self.name} {self.op} {self.c:g})"


class Not(Formula):
    def __init__(self, phi):
        self.phi = phi

    def rob(self, sig, k, dt):
        return -self.phi.rob(sig, k, dt)

    def horizon_s(self):
        return self.phi.horizon_s()

    def __repr__(self):
        return f"not {self.phi}"


class And(Formula):
    def __init__(self, a, b):
        self.a, self.b = a, b

    def rob(self, sig, k, dt):
        return min(self.a.rob(sig, k, dt), self.b.rob(sig, k, dt))

    def horizon_s(self):
        return max(self.a.horizon_s(), self.b.horizon_s())

    def __repr__(self):
        return f"({self.a} and {self.b})"


class Or(Formula):
    def __init__(self, a, b):
        self.a, self.b = a, b

    def rob(self, sig, k, dt):
        return max(self.a.rob(sig, k, dt), self.b.rob(sig, k, dt))

    def horizon_s(self):
        return max(self.a.horizon_s(), self.b.horizon_s())

    def __repr__(self):
        if isinstance(self.a, Not):
            return f"({self.a.phi} -> {self.b})"
        return f"({self.a} or {self.b})"


class _Window(Formula):
    """Shared code for Eventually[a,b] and Always[a,b]."""

    agg = None
    sym = "?"

    def __init__(self, phi, a, b):
        if not 0 <= a <= b:
            raise ValueError("need 0 <= a <= b")
        self.phi, self.a, self.b = phi, float(a), float(b)

    def rob(self, sig, k, dt):
        i0 = k + round(self.a / dt)
        i1 = k + round(self.b / dt)
        return self.agg(self.phi.rob(sig, i, dt) for i in range(i0, i1 + 1))

    def horizon_s(self):
        return self.b + self.phi.horizon_s()

    def __repr__(self):
        return f"{self.sym}[{self.a:g},{self.b:g}] {self.phi}"


class Eventually(_Window):
    """F[a,b] phi: phi holds at some time in [t+a, t+b]."""

    agg = staticmethod(max)
    sym = "F"


class Always(_Window):
    """G[a,b] phi: phi holds at every time in [t+a, t+b]."""

    agg = staticmethod(min)
    sym = "G"


class Monitor:
    """Runtime monitor for the safety property G(phi): phi must hold at every sample.

    Call step() after each new sample. A verdict for sample k can only be given once the
    data up to k + horizon has arrived, so a rule that looks 1.3 s ahead is decided 1.3 s late.
    """

    def __init__(self, name, phi, dt):
        self.name, self.phi, self.dt = name, phi, dt
        self.delay = round(phi.horizon_s() / dt)
        self.robustness = []  # robustness of phi at each decided sample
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
        return min(self.robustness) if self.robustness else math.inf
