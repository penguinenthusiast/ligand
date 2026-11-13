# What chemistry Ligand holds

Gate A answers only when a compound has a measured analogue at or above **0.70 Tanimoto**. This report measures where that threshold sits relative to the cohort, and therefore what Ligand can be asked about.

## The chemotypes

| Chemotype | Compounds | Source-reviewed | Closest analogue inside it |
| --- | ---: | ---: | --- |
| Pyridinylimidazole analogues | 28 | 0 | 0.327 – 0.926, median 0.787 |
| Pyrazolopyrimidine analogues | 26 | 23 | 0.655 – 0.850, median 0.806 |
| Indazole analogues | 18 | 18 | 0.770 – 0.893, median 0.867 |
| Reversible aminopyrimidine analogues | 10 | 7 | 0.681 – 0.893, median 0.864 |

Measured under the same protocol but not chemotypes, so they never form a holdout fold: Covalent screening panel (6), Reference controls (7).

“Source-reviewed” counts compounds traced to a published compound table. The rest were admitted with their assay on laboratory-protocol evidence and carry only a ChEMBL activity record, so they stay out of the training cohort the gate is calibrated on.

## Where the threshold sits

| | Pairs | Range | Clearing the threshold |
| --- | ---: | --- | ---: |
| Within a series | 901 | 0.126 – 0.926, median 0.592 | 233 |
| Across series | 2420 | 0.050 – 0.468, median 0.148 | **0** |

Not one of the 2420 cross-series pairs clears 0.70, and no compound's closest analogue in another series does either. **The threshold is a membership test**: it asks whether a compound belongs to a chemotype the cohort already holds, not how close it is on a scale.

The two ranges **overlap** between 0.126 and 0.468. On the three original series they did not, and Plan 04 was written on that basis. A published series is not always a tight chemotype: the pyridinylimidazoles span 11 Murcko scaffolds, so some of their own pairs are as distant as a cross-series pair.

The separation was a property of three unusually tight series rather than of chemistry. What survives is the operational finding, which is the one the gate depends on: nothing outside a series reaches the threshold.

## What the gate can answer

| Closest analogue | Compounds clearing the threshold |
| --- | ---: |
| Inside its own chemotype | 79 of 82 |
| In any other chemotype | 0 of 82 |

So coverage is a count of chemotypes, not a quantity to raise gradually. Adding compounds to a chemotype already held changes nothing for a stranger; only a new chemotype makes future members of it answerable.

[Every pair](egfr-similarity-pairs.csv) · [Coverage report](egfr-coverage.md) · [Benchmark](egfr-baseline.md) · [Gate](egfr-gate.md)
