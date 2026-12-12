# Fast frequency response from edge datacenters, with runtime verification

A small simulation study: a fleet of edge datacenters helps the grid after a generator trip by
quickly reducing its power use (fast frequency response, FFR), and a **runtime monitor written in
Signal Temporal Logic (STL)** checks while the system runs that no site breaks its safety limits.

Written in plain Python (numpy + matplotlib). The STL monitor is implemented from scratch in
`ffrdemo/stl.py` (about 200 lines) so that every step can be followed.

## The question

A datacenter can deliver FFR in three ways, each with a catch:

| Resource | Speed | Catch |
|---|---|---|
| UPS battery | instant | the battery must keep a reserve for its real job, backup power |
| Throttling batch IT jobs | about 1–2 s (delay + ramp) | critical workloads must never be cut |
| Cutting cooling | instant | the server room heats up |

A controller that only looks at the power target can keep its promise to the grid while quietly
breaking one of these limits. Can a runtime monitor catch that, and can a limit-aware controller avoid it?

## The rules (STL)

Each rule is checked as `G(rule)` ("must hold at every sample"):

| Rule | STL |
|---|---|
| Battery reserve | `G(soc_min >= 0.20)` |
| Thermal limit | `G(t_in_max <= 27.0)` (°C, server inlet) |
| Critical IT load | `G(it_margin_min >= 0)` |
| FFR response | `G(f <= 49.7 -> F[0,1.3] p_ffr >= 0.95 C)`: when frequency falls to 49.7 Hz, the fleet delivers 95 % of its commitment C within 1.3 s, and keeps delivering it while the frequency stays low |

The monitor gives a **robustness** value at every sample: positive means the rule holds with that
margin; negative means it is violated by that amount. A rule that looks 1.3 s ahead can only be
decided 1.3 s later, and the monitor handles that delay explicitly.

## The two controllers (hierarchical: fleet level → site level)

- **Naive:** the fleet splits the commitment equally between sites; each site uses the instant
  resources first (cooling, then battery), then IT throttling. It does not look at limits.
- **Safe:** each site reports how much it can deliver *without* breaking its limits; the fleet
  splits the commitment in proportion. Each site uses IT throttling as the main resource, cuts
  cooling only as far as the steady-state temperature allows, and uses the battery to bridge the
  first seconds while IT throttling ramps up. Battery power is sized so the state of charge
  approaches, but never crosses, the reserve.

## Scenarios

20 slightly different sites, a 15 MW FFR commitment, and a 1000 MW single-area grid model.
3 event sizes (60, 100 and 140 MW generator trips) × 4 operating conditions (normal, hot day,
low battery, night with low battery and little flexible load) = 12 scenarios per controller,
all run automatically.

## Results

Full table: [`results/summary.md`](results/summary.md)

- **Safe controller:** meets every rule in 11 of 12 scenarios.
- **Naive controller:** breaks the thermal limit on every hot day (by up to 1.7 °C) and the battery
  reserve in every low-battery case, while still appearing to deliver its FFR promise.
- **Night, low battery, 140 MW trip:** the frequency stays below 49.7 Hz for a long time, and there is
  not enough flexible load. The naive controller keeps its promise by draining the battery below
  the reserve. The safe controller protects the reserve, so its output fades, and the monitor
  reports a **response violation at 71 s**. This is the useful outcome: the commitment
  was too large for the fleet's state that night, and the monitor makes that visible instead of
  hiding it.

![Hot day](results/hot_day_100MW.png)
![Night, low battery](results/night_low_battery_140MW.png)
![Robustness](results/robustness_hot_day_100MW.png)

## Run it

```bash
pip install -r requirements.txt
python run_demo.py      # runs all scenarios, writes results/
python -m pytest        # unit tests for the STL monitor and two end-to-end checks
```

## Project layout

```
ffrdemo/stl.py       STL formulas, robustness, and the runtime Monitor
ffrdemo/models.py    grid frequency model and datacenter site model
ffrdemo/control.py   FFR trigger, naive and safe controllers (fleet + site level)
ffrdemo/sim.py       closed-loop simulation, STL rules, scenario matrix
run_demo.py          runs everything and writes results/
tests/test_stl.py    tests
```

## Limitations

The models are simple and first-order on purpose: one aggregated grid area with one governor,
a first-order room temperature, ideal battery power control and no communication delays. The
numbers show the method; they are not predictions for a real grid or datacenter.

## Possible next steps

- Cross-check the monitor against an established STL tool (for example RTAMT).
- Move from monitoring to **enforcement**: use the monitor's predicted robustness to block an
  unsafe command before it is applied.
- Controller hardware-in-the-loop: run the site controller on a Raspberry Pi and connect it to
  this simulation over Modbus/TCP.
- Use measured frequency data from a real event instead of the simple grid model.

## Author

Amjad Ali (publishes as A. A. Lashari). Built as a learning project on runtime verification for
grid-interactive control.
