# Exploratory wild-type EGFR baseline

## Method

Each fold holds out one reviewed chemical series and trains on the other two. The 48
analogues come from three publications that share a research group and use the same
reviewed wild-type EGFR protocol. Six reference controls stay in the assay audit.

Both baselines use `pIC50 = 9 − log10(IC50 in nM)`. The median assigns every test
compound the median training pIC50. The nearest-neighbor baseline copies the pIC50 of
the training compound with the highest Tanimoto similarity (shared fingerprint bits
divided by the union). Ties go to the lexicographically first ChEMBL parent ID.

RDKit 2026.09.1 parses the reported SMILES and computes 2,048-bit Morgan
fingerprints with radius 2 and chirality enabled. The run checks parent IDs and
canonical isomeric SMILES for duplicates. The settings are fixed across folds.

## Holdout errors

Mean absolute error (MAE) is in pIC50 units. An absolute error of 1.0 corresponds
to a tenfold difference in IC50 for an individual compound.

A limit never enters a mean. Where the label or the prediction is a bound, the pair can
only agree or contradict, and those counts are reported separately below.

| Held-out series | Train | Test | Exact pairs | Median MAE | Neighbor MAE | Median Tanimoto |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Indazole analogues | 36 | 18 | 15 | 0.812 | 2.200 | 0.232 |
| Pyrazolopyrimidine analogues | 28 | 26 | 23 | 1.562 | 1.665 | 0.172 |
| Reversible aminopyrimidine analogues | 44 | 10 | 10 | 1.909 | 1.156 | 0.302 |
| Pooled | — | 54 | 48 | 1.400 | 1.738 | 0.222 |

### Measured failures

Pairs where the label, the prediction or both is a limit. The median rule emits one
number and so can never predict a failure; the nearest-neighbor rule predicts one
whenever its closest measured analogue is itself a failure.

| Baseline | Exact pairs | Agrees | Contradicts |
| --- | ---: | ---: | ---: |
| Training median | 48 | 0 | 6 |
| Nearest neighbor | 47 | 0 | 7 |

### Largest nearest-neighbor miss per series

| Held-out parent | Measured IC50 (nM) | Neighbor parent | Neighbor IC50 (nM) | Tanimoto | Absolute pIC50 error |
| --- | ---: | --- | ---: | ---: | ---: |
| CHEMBL4074766 | 9272.0 | CHEMBL5289859 | 0.16 | 0.267 | 4.763 |
| CHEMBL4094527 | 6900.0 | CHEMBL5287229 | 0.35 | 0.155 | 4.295 |
| CHEMBL5284924 | 0.053 | CHEMBL4098444 | 9.3 | 0.297 | 2.244 |

Each series also identifies its source publication in this dataset, so the results
combine chemistry and study effects. Performance in an independent lab remains
untested.

[Audit ledger](egfr-activity-ledger.csv) · [Per-compound predictions](egfr-baseline-predictions.csv) · [Benchmark script](../scripts/egfr_baseline.py)

Input ledger SHA-256 `ccfb22cf5fd41ac857759c741e8d047248216cb4a2d809549ed2212cba09c2d0`
