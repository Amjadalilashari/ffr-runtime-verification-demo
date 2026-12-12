"""Run every grid-event scenario with the naive and the safe controller, check the STL rules
at runtime, and write a results table and plots to results/.

    python run_demo.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ffrdemo.control import NaiveFleet, SafeFleet
from ffrdemo.sim import F_ON, SOC_RESERVE, T_LIMIT, Scenario, run, scenario_matrix

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
CTRLS = {"naive": NaiveFleet, "safe": SafeFleet}
SHORT = ["reserve", "thermal", "critical IT", "response"]


def verdict(m):
    if m.ok:
        return f"pass ({m.worst:+.2f})"
    return f"**FAIL** at {m.first_violation_s:.1f} s ({m.worst:+.2f})"


def summary():
    rows = []
    for sc in scenario_matrix():
        ref, _ = run(sc, None)
        for cname, ctrl in CTRLS.items():
            sig, mons = run(sc, ctrl())
            rows.append((sc.name, cname, ref["f"].min(), sig["f"].min(), mons))
            print(f"{sc.name:34s} {cname:6s} " + "  ".join(
                f"{s}:{'ok' if m.ok else 'FAIL'}" for s, m in zip(SHORT, mons)))
    lines = [
        "# Results",
        "",
        "Each rule is checked as G(rule) at runtime. Number in brackets = worst robustness "
        "(safety margin; negative = violated, in the rule's units).",
        "",
        "| Scenario | Controller | Nadir without FFR (Hz) | Nadir with FFR (Hz) | "
        "Battery reserve | Thermal limit | Critical IT | FFR response |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, cname, n0, n1, mons in rows:
        lines.append(f"| {name} | {cname} | {n0:.3f} | {n1:.3f} | " +
                     " | ".join(verdict(m) for m in mons) + " |")
    with open(os.path.join(OUT, "summary.md"), "w", encoding="utf8") as fh:
        fh.write("\n".join(lines) + "\n")


def plot_case(sc, fname, title):
    ref, _ = run(sc, None)
    res = {c: run(sc, k()) for c, k in CTRLS.items()}
    fig, ax = plt.subplots(5, 1, figsize=(9, 12), sharex=True)
    t = ref["t"]
    ax[0].plot(t, ref["f"], "k:", label="no FFR")
    for c, (s, _) in res.items():
        ax[0].plot(t, s["f"], label=c)
    ax[0].axhline(F_ON, color="grey", lw=0.8, ls="--")
    ax[0].set_ylabel("Frequency (Hz)")
    for c, (s, _) in res.items():
        ax[1].plot(t, s["p_ffr"], label=c)
    ax[1].axhline(0.95 * sc.commitment_mw, color="grey", lw=0.8, ls="--", label="95 % of commitment")
    ax[1].set_ylabel("Fleet FFR (MW)")
    for c, (s, _) in res.items():
        ax[2].plot(t, s["soc_min"], label=c)
    ax[2].axhline(SOC_RESERVE, color="r", lw=0.8, ls="--", label="reserve")
    ax[2].set_ylabel("Lowest battery SoC")
    for c, (s, _) in res.items():
        ax[3].plot(t, s["t_in_max"], label=c)
    ax[3].axhline(T_LIMIT, color="r", lw=0.8, ls="--", label="limit")
    ax[3].set_ylabel("Hottest inlet (°C)")
    s, _ = res["safe"]
    ax[4].stackplot(t, s["batt"], s["it"], s["cool"], labels=["battery", "IT throttling", "cooling"], alpha=0.8)
    ax[4].set_ylabel("Safe: FFR by source (MW)")
    ax[4].set_xlabel("Time (s)")
    for a in ax:
        a.grid(alpha=0.3)
        a.legend(loc="best", fontsize=8)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, fname), dpi=110)
    plt.close(fig)


def plot_robustness(sc, fname):
    fig, ax = plt.subplots(len(SHORT), 1, figsize=(9, 8), sharex=True)
    for c, k in CTRLS.items():
        _, mons = run(sc, k())
        for a, m, label in zip(ax, mons, SHORT):
            a.plot([i * m.dt for i in range(len(m.robustness))], m.robustness, label=c)
            a.set_ylabel(label, fontsize=9)
    for a in ax:
        a.axhline(0, color="r", lw=0.8)
        a.grid(alpha=0.3)
        a.legend(fontsize=8)
    ax[-1].set_xlabel("Time (s)")
    fig.suptitle(f"Robustness of each rule (below 0 = violated): {sc.name}")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, fname), dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    summary()
    hot = Scenario(name="hot day, 100 MW trip", trip_mw=100, t_base=25.5)
    night = Scenario(name="night, low battery, 140 MW trip", trip_mw=140, soc0=0.26, p_flex=0.1)
    plot_case(hot, "hot_day_100MW.png", "Hot day, 100 MW generator trip")
    plot_case(night, "night_low_battery_140MW.png", "Night, low battery, 140 MW generator trip")
    plot_robustness(hot, "robustness_hot_day_100MW.png")
    print("written to", OUT)
