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
| Indazole analogues | 64 | 18 | 15 | 0.713 | 0.722 | 0.292 |
| Pyrazolopyrimidine analogues | 56 | 26 | 23 | 1.261 | 1.047 | 0.262 |
| Reversible aminopyrimidine analogues | 72 | 10 | 10 | 1.621 | 1.197 | 0.427 |
| Pyridinylimidazole analogues | 54 | 28 | 28 | 0.580 | 1.016 | 0.244 |
| Pooled | — | 82 | 76 | 0.949 | 0.987 | 0.284 |

### Measured failures

Pairs where the label, the prediction or both is a limit. The median rule emits one
number and so can never predict a failure; the nearest-neighbor rule predicts one
whenever its closest measured analogue is itself a failure.

| Baseline | Exact pairs | Agrees | Contradicts |
| --- | ---: | ---: | ---: |
| Training median | 76 | 0 | 6 |
| Nearest neighbor | 65 | 0 | 17 |

### Largest nearest-neighbor miss per series

| Held-out parent | Measured IC50 (nM) | Neighbor parent | Neighbor IC50 (nM) | Tanimoto | Absolute pIC50 error |
| --- | ---: | --- | ---: | ---: | ---: |
| CHEMBL4074766 | 9272.0 | CHEMBL4076854 | 17.0 | 0.300 | 2.737 |
| CHEMBL4073874 | 3000.0 | CHEMBL4071180 | 2.7 | 0.260 | 3.046 |
| CHEMBL5284924 | 0.053 | CHEMBL1229592 | 11.0 | 0.468 | 2.317 |
| CHEMBL4071180 | 2.7 | CHEMBL4073874 | 3000.0 | 0.260 | 3.046 |

Each series also identifies its source publication in this dataset, so the results
combine chemistry and study effects. Performance in an independent lab remains
untested.

[Audit ledger](egfr-activity-ledger.csv) · [Per-compound predictions](egfr-baseline-predictions.csv) · [Benchmark script](../scripts/egfr_baseline.py)

Input ledger SHA-256 `3770f5b2ec81da5af200b5548efbf0a3e7d8689202f1169be59f29785d2dfa09`
