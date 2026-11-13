# Coverage gate on the held quinoxaline series

## What Ligand promises

Ligand estimates potency for a compound that belongs to a chemotype it holds, measured
under one assay protocol. For anything else it returns the measured analogues it does
have, names the chemotypes it holds, and gives no number. It never reports a compound as
inactive.

The gate is calibrated on 48 compounds in 3 chemotypes: indazole, pyrazolopyrimidine, reversible aminopyrimidine. A fourth, the pyridinylimidazoles, is in the cohort but carries no publication compound number, so it does not train and the gate cannot answer for it.

Thresholds frozen on 2026-11-13 from the training cohort alone, then applied once
to the 13 quinoxalines. No threshold was refitted after seeing this series.

- Gate A, analogue support: **0.70** Tanimoto against the 48 measured analogues of the source-reviewed cohort.
- Gate B, measured range: floor pIC50 **5.03**.
- Nearest-analogue similarity across these 13 compounds: 0.151 to 0.284.

## Results

| Baseline | Answered | Bound contradictions | MAE when answering | Before the gate |
| --- | ---: | ---: | ---: | ---: |
| median | 0 / 13 | 0 / 0 | — | 7 / 7 contradictions, MAE 0.905 |
| neighbor | 0 / 13 | 0 / 0 | — | 7 / 7 contradictions, MAE 1.988 |

At the same threshold, 46 of 48 training compounds would have been
answered on leave-one-out, so the gate is not silent everywhere; it is silent on this
series, whose compounds have no close measured analogue.

## Degeneracy check: not met

The median and neighbor baselines answered all or none of the 13 compounds.
A gate that never speaks cannot contradict a bound, so the zero above earns no
credit on this series. The pre-registered check in Plan 02 fails the run for exactly
this reason, and the script exits non-zero.

## Every decision

| Compound | Reported | Tanimoto | Median | Nearest neighbor |
| --- | ---: | ---: | --- | --- |
| 7a | > 10000 nM | 0.218 | analogues only | analogues only |
| 7b | > 10000 nM | 0.174 | analogues only | analogues only |
| 7c | > 10000 nM | 0.157 | analogues only | analogues only |
| 7d | > 10000 nM | 0.151 | analogues only | analogues only |
| 7e | > 10000 nM | 0.202 | analogues only | analogues only |
| 7f | 2499 nM | 0.284 | analogues only | analogues only |
| 7g | 179 nM | 0.215 | analogues only | analogues only |
| 7h | 25 nM | 0.273 | analogues only | analogues only |
| 7i | > 10000 nM | 0.220 | analogues only | analogues only |
| 7j | 123 nM | 0.200 | analogues only | analogues only |
| 7k | 3117 nM | 0.193 | analogues only | analogues only |
| 7l | 101 nM | 0.250 | analogues only | analogues only |
| 7m | > 10000 nM | 0.226 | analogues only | analogues only |

[Per-compound decisions](egfr-gate-decisions.csv) · [Calibration](egfr-gate-calibration.md) · [Fourth-series holdout](egfr-quinoxaline-holdout.md)
