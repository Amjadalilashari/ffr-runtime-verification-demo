# FFR from edge datacenters + runtime verification (STL)

[![tests](https://github.com/Amjadalilashari/ffr-runtime-verification-demo/actions/workflows/tests.yml/badge.svg)](https://github.com/Amjadalilashari/ffr-runtime-verification-demo/actions/workflows/tests.yml)

Small Python simulation I made to learn about runtime verification for grid services.

A fleet of 20 edge datacenters gives fast frequency response (FFR) after a generator trip.
While the simulation runs, a monitor written in Signal Temporal Logic (STL) checks that no
site breaks its own limits. I compare a naive controller with one that knows the limits.

Only needs numpy and matplotlib. The STL part is my own small implementation (`ffrdemo/stl.py`).

## Idea

A datacenter can cut its grid power in three ways:

| | Speed | Problem |
|---|---|---|
| UPS battery | instant | it must keep a reserve for backup |
| pause batch IT jobs | ~1-2 s (delay + ramp) | critical workloads must keep running |
| cut cooling | instant | the room heats up |

If the controller only follows the MW target it can look fine from the grid side and still break
one of these limits. I wanted to see if an STL monitor catches this.

## Rules checked

Each rule is checked as `G(rule)`, i.e. at every sample:

| Rule | STL |
|---|---|
| battery reserve | `G(soc_min >= 0.20)` |
| thermal | `G(t_in_max <= 27.0)` (server inlet, °C) |
| critical IT | `G(it_margin_min >= 0)` |
| FFR response | `G(f <= 49.7 -> F[0,1.3] p_ffr >= 0.95*C)` |

The last one means: whenever frequency is at or below 49.7 Hz, the fleet must deliver 95 % of its
commitment C within 1.3 s (similar to the Nordic FFR product).

The monitor gives a robustness value for every sample (positive = margin, negative = violated).
Because the response rule looks 1.3 s ahead, its verdict always comes 1.3 s late.

## Controllers

**Naive:** commitment split equally between sites. Each site uses cooling first, then battery,
then IT. No limits checked.

**Safe:** every site reports how much it can give without breaking a limit, and the fleet splits
the commitment in proportion. On site level, IT throttling is the main resource, the battery only
bridges the first seconds while IT ramps up, and cooling is only cut as far as the steady-state
temperature allows. Battery power is recalculated every step so the SoC goes towards the reserve
but never below it.

## Scenarios

20 sites (slightly different from each other), 15 MW commitment, 1000 MW one-area grid model.
Trips of 60, 100 and 140 MW, each in 4 conditions: normal, hot day, low battery, and night with
low battery and very little flexible IT load. So 12 scenarios per controller.

## Results

Full table in [`results/summary.md`](results/summary.md).

- Safe controller: all four rules pass in 11 of the 12 scenarios.
- Naive controller: the inlet temperature goes over 27 °C on every hot day (up to 1.71 °C over,
  first at about 23 s), and the battery goes under the 20 % reserve in all 6 low-battery runs.
  From the grid side it still looks fine, because it delivers the full 15 MW.
- Night, low battery, 140 MW trip: frequency stays below 49.7 Hz for a long time and there is
  very little IT load to pause. The naive controller keeps 15 MW going by draining the batteries
  under the reserve. The safe controller keeps the reserve, so its output drops, and the monitor
  flags the FFR response rule at 71.4 s. In other words the 15 MW commitment was too big for the
  fleet that night, and the monitor shows it.

FFR improves the frequency nadir by about 0.06-0.10 Hz here (15 MW against a 60-140 MW trip).

![hot day](results/hot_day_100MW.png)
![night, low battery](results/night_low_battery_140MW.png)
![robustness](results/robustness_hot_day_100MW.png)

## Run

```
pip install -r requirements.txt
python run_demo.py
python -m pytest
```

Tests and the full scenario run also run automatically on every push (GitHub Actions, Python 3.10 and 3.12).

## Files

```
ffrdemo/stl.py      STL formulas, robustness, Monitor
ffrdemo/models.py   grid frequency model, datacenter site model
ffrdemo/control.py  FFR trigger, naive and safe controllers
ffrdemo/sim.py      simulation loop, rules, scenarios
run_demo.py         runs everything, writes results/
tests/              pytest tests
```

## Limitations

Everything is simplified on purpose: one grid area with one governor, first-order room
temperature, ideal battery, no communication delays. The numbers show the method, they are not
predictions for a real system.

## Next

- compare my monitor with rtamt
- use the monitor to block unsafe commands before they are applied, not only report them
- run the site controller on a Raspberry Pi and connect it to the simulation over Modbus/TCP
  (controller hardware-in-the-loop)
- use measured frequency from a real event instead of the grid model

Amjad Ali (A. A. Lashari)
