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

| Held-out series | Train | Test | Median MAE | Neighbor MAE | Median Tanimoto |
| --- | ---: | ---: | ---: | ---: | ---: |
| Indazole analogues | 33 | 15 | 0.812 | 2.200 | 0.235 |
| Pyrazolopyrimidine analogues | 25 | 23 | 1.562 | 1.665 | 0.170 |
| Reversible aminopyrimidine analogues | 38 | 10 | 1.909 | 1.516 | 0.302 |
| Pooled | — | 48 | 1.400 | 1.801 | 0.226 |

### Largest nearest-neighbor miss per series

| Held-out parent | Measured IC50 (nM) | Neighbor parent | Neighbor IC50 (nM) | Tanimoto | Absolute pIC50 error |
| --- | ---: | --- | ---: | ---: | ---: |
| CHEMBL4074766 | 9272.0 | CHEMBL5289859 | 0.16 | 0.267 | 4.763 |
| CHEMBL4094527 | 6900.0 | CHEMBL5287229 | 0.35 | 0.155 | 4.295 |
| CHEMBL5289859 | 0.16 | CHEMBL4074766 | 9272.0 | 0.267 | 4.763 |

Each series also identifies its source publication in this dataset, so the results
combine chemistry and study effects. Performance in an independent lab remains
untested.

[Audit ledger](egfr-activity-ledger.csv) · [Per-compound predictions](egfr-baseline-predictions.csv) · [Benchmark script](../scripts/egfr_baseline.py)

Input ledger SHA-256 `5cbfceb6535d6daddfed9b1e889d0673017dce51e64a561bfa2ddc4e2a828ffc`
