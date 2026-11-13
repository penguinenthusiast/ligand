# Measured failures in the cohort

Plan 03 kept the censored measurements the audit used to discard. This report compares the
cohort before and after, and measures the only route by which a failure can change a
prediction: becoming some compound's nearest measured analogue.

## The cohort

| | Before | After |
| --- | ---: | ---: |
| Training compounds | 43 | 48 |
| Exact values | 43 | 43 |
| Measured failures | 0 | 5 |

The audit now classes **21 rows** as measured limits across the
whole snapshot. Five of them are failures that passed the source review and train; one
failure is in ChEMBL but absent from its paper's table, and one result below the assay's
floor is recorded but never trained on. Both are held out by their review role.

## Reach

A failure changes nothing unless it is the closest thing to some compound.

| Query set | Compounds | Nearest analogue changed | Nearest is a failure |
| --- | ---: | ---: | ---: |
| training (leave-one-out) | 43 | 2 | 2 |
| quinoxaline holdout | 13 | 12 | 12 |

On the held series the five failures reach **12 of 13**
compounds, against 2 of 43 inside the training cohort. Plan 03 predicted they would
reach almost nothing. That was right where real analogues exist and wrong where they
do not, and the gap between the two numbers is the finding.

Inside the cohort every compound already has a close relative, around 0.83 Tanimoto, so
five distant additions change almost nothing. The quinoxalines have no close relative
at all: their nearest analogue sits near 0.2 either way. At that distance which
compound happens to rank first is close to arbitrary, and adding five of them flipped
twelve of the thirteen. Reach is not a property of the failures; it is a symptom of
having nothing similar to compare against.

## What it bought

The nearest-neighbor rule can now answer “inactive”, and on the held series it says so
for nearly every compound. That turns all seven bound contradictions into agreements
and simultaneously calls five of the six measurable compounds inactive, including one
measured at 25 nM. The rule did not become better at the weak end; it moved its single
guess there.

The training median is unchanged, exactly as predicted: it averages exact values only,
so five limits leave it where it was. One number cannot express a failure.

The coverage gate still declines all thirteen quinoxalines, so none of this reaches a
shortlist. The gate is what stands between a vocabulary for failure and its misuse.

[Per-compound reach](egfr-censored-reach.csv) · [Benchmark](egfr-baseline.md) · [Fourth-series holdout](egfr-quinoxaline-holdout.md) · [Gate](egfr-gate.md)
