# Results

Pass/fail of each rule, checked as G(rule) during the run. In brackets: worst robustness (margin in the rule's own units, negative = violated).

| Scenario | Controller | Nadir without FFR (Hz) | Nadir with FFR (Hz) | Battery reserve | Thermal limit | Critical IT | FFR response |
|---|---|---|---|---|---|---|---|
| normal, 60 MW trip | naive | 49.602 | 49.661 | pass (+0.52) | pass (+0.79) | pass (+0.39) | pass (+0.30) |
| normal, 60 MW trip | safe | 49.602 | 49.661 | pass (+0.58) | pass (+1.10) | pass (+0.04) | pass (+0.30) |
| hot day, 60 MW trip | naive | 49.602 | 49.661 | pass (+0.52) | **FAIL** at 23.4 s (-1.71) | pass (+0.39) | pass (+0.30) |
| hot day, 60 MW trip | safe | 49.602 | 49.661 | pass (+0.56) | pass (+0.38) | pass (+0.04) | pass (+0.30) |
| low battery, 60 MW trip | naive | 49.602 | 49.661 | **FAIL** at 83.0 s (-0.02) | pass (+0.79) | pass (+0.39) | pass (+0.30) |
| low battery, 60 MW trip | safe | 49.602 | 49.661 | pass (+0.04) | pass (+0.96) | pass (+0.04) | pass (+0.30) |
| night, low battery, 60 MW trip | naive | 49.602 | 49.661 | **FAIL** at 83.0 s (-0.02) | pass (+0.79) | pass (+0.08) | pass (+0.30) |
| night, low battery, 60 MW trip | safe | 49.602 | 49.661 | pass (+0.02) | pass (+0.79) | pass (+0.01) | pass (+0.18) |
| normal, 100 MW trip | naive | 49.337 | 49.426 | pass (+0.52) | pass (+0.79) | pass (+0.39) | pass (+0.30) |
| normal, 100 MW trip | safe | 49.337 | 49.428 | pass (+0.58) | pass (+1.09) | pass (+0.04) | pass (+0.30) |
| hot day, 100 MW trip | naive | 49.337 | 49.426 | pass (+0.52) | **FAIL** at 22.9 s (-1.71) | pass (+0.39) | pass (+0.30) |
| hot day, 100 MW trip | safe | 49.337 | 49.428 | pass (+0.56) | pass (+0.38) | pass (+0.04) | pass (+0.30) |
| low battery, 100 MW trip | naive | 49.337 | 49.426 | **FAIL** at 82.6 s (-0.02) | pass (+0.79) | pass (+0.39) | pass (+0.30) |
| low battery, 100 MW trip | safe | 49.337 | 49.428 | pass (+0.04) | pass (+0.96) | pass (+0.04) | pass (+0.30) |
| night, low battery, 100 MW trip | naive | 49.337 | 49.426 | **FAIL** at 82.6 s (-0.02) | pass (+0.79) | pass (+0.08) | pass (+0.30) |
| night, low battery, 100 MW trip | safe | 49.337 | 49.426 | pass (+0.02) | pass (+0.79) | pass (+0.01) | pass (+0.08) |
| normal, 140 MW trip | naive | 49.072 | 49.166 | pass (+0.52) | pass (+0.79) | pass (+0.39) | pass (+0.30) |
| normal, 140 MW trip | safe | 49.072 | 49.168 | pass (+0.58) | pass (+1.09) | pass (+0.04) | pass (+0.30) |
| hot day, 140 MW trip | naive | 49.072 | 49.166 | pass (+0.52) | **FAIL** at 22.8 s (-1.71) | pass (+0.39) | pass (+0.30) |
| hot day, 140 MW trip | safe | 49.072 | 49.168 | pass (+0.56) | pass (+0.38) | pass (+0.04) | pass (+0.30) |
| low battery, 140 MW trip | naive | 49.072 | 49.166 | **FAIL** at 82.4 s (-0.02) | pass (+0.79) | pass (+0.39) | pass (+0.30) |
| low battery, 140 MW trip | safe | 49.072 | 49.168 | pass (+0.04) | pass (+0.96) | pass (+0.04) | pass (+0.30) |
| night, low battery, 140 MW trip | naive | 49.072 | 49.166 | **FAIL** at 82.4 s (-0.02) | pass (+0.79) | pass (+0.08) | pass (+0.30) |
| night, low battery, 140 MW trip | safe | 49.072 | 49.167 | pass (+0.02) | pass (+0.79) | pass (+0.01) | **FAIL** at 71.4 s (-0.01) |
