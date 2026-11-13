# Coverage gate calibration

## Method

Each of the 48 training analogues is hidden in turn and predicted from the other 47, so the nearest measured analogue is often in the same chemical
series. That spans a much wider range of similarity than the series holdouts, where every
neighbor is in another series.

The acceptance rule was fixed in Plan 02 before any threshold was computed: take the lowest
candidate with at least 10 compounds above it whose nearest-neighbor mean
absolute error is at most 1.0 pIC50. An error of 1.0 pIC50 is a tenfold error
in IC50. The rule is allowed to select nothing.

### One amendment, made on training data alone

Every training compound's nearest analogue is in its own series, at similarity
0.655 or above. Nothing in this cohort sits below that, so every candidate
threshold under it selects all 43 compounds and reports the same error. That number is
evidence about close analogues, not about the threshold wearing its label, and the original
rule would have returned the lowest grid point on the strength of it.

Candidates below the observed range are therefore skipped. The amendment reads only training
data, and it changes no decision on the held series, where every compound falls below 0.3
under either version. The rows it excludes are marked in the table.

## Leave-one-out error against nearest-analogue similarity

| Threshold | Within the evidence | Compounds above | Neighbor MAE above | Median MAE above | Neighbor MAE below |
| ---: | :---: | ---: | ---: | ---: | ---: |
| 0.20 | no | 41 | 0.675 | 0.867 | — |
| 0.25 | no | 41 | 0.675 | 0.867 | — |
| 0.30 | no | 41 | 0.675 | 0.867 | — |
| 0.35 | no | 41 | 0.675 | 0.867 | — |
| 0.40 | no | 41 | 0.675 | 0.867 | — |
| 0.45 | no | 41 | 0.675 | 0.867 | — |
| 0.50 | no | 41 | 0.675 | 0.867 | — |
| 0.55 | no | 41 | 0.675 | 0.867 | — |
| 0.60 | no | 41 | 0.675 | 0.867 | — |
| 0.65 | no | 41 | 0.675 | 0.867 | — |
| 0.70 | yes | 39 | 0.670 | 0.850 | 0.781 |
| 0.75 | yes | 36 | 0.689 | 0.893 | 0.577 |
| 0.80 | yes | 28 | 0.716 | 0.763 | 0.588 |
| 0.85 | yes | 19 | 0.847 | 0.912 | 0.528 |
| 0.90 | yes | 0 | — | — | 0.675 |
| 0.95 | yes | 0 | — | — | 0.675 |
| none | — | 41 | 0.675 | 0.932 | — |

## Outcome

**Gate A threshold: 0.70.** 39 of 48 leave-one-out compounds sit at or above it, with a nearest-neighbor MAE of 0.670 pIC50 against 0.675 for the whole cohort.

This threshold is the edge of the evidence, not an optimum. Inside the range the
cohort covers, error does not fall as similarity rises: it is flat and then slightly
worse at the top, which agrees with the finding in Plan 02 that closeness does not
predict accuracy. What the cohort does show is that compounds with an analogue this
close are predicted to about 0.65 pIC50, and it shows nothing at all below.

A compound whose nearest measured analogue falls below this similarity gets no
numeric estimate. It is reported with its measured analogues instead.

## Gate B, the measured range

The cohort's 43 exact values span pIC50 5.03 to 9.46, that is 0.35 nM to 9272 nM. Beneath them sit **5 compounds measured as inactive** up to 10 uM (Plan 03), which is all the evidence there is about the weak end.

An estimate at or below the weakest exact measurement, and any prediction that is itself a limit, is reported as being at or below the measured range rather than as a figure. Five failures are too few to tell a weak compound from an inactive one, so the gate states the range rather than relaxing. This gate needs no fitting.

## Every leave-one-out prediction

| Parent | Series | Observed pIC50 | Nearest analogue | Its series | Tanimoto | Neighbor error | Median error |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| CHEMBL4060039 | Indazole | 8.85 | CHEMBL4079566 | Indazole | 0.893 | 1.372 | 1.496 |
| CHEMBL4079566 | Indazole | 7.48 | CHEMBL4060039 | Indazole | 0.893 | 1.372 | 0.123 |
| CHEMBL4061043 | Indazole | 6.51 | CHEMBL4089863 | Indazole | 0.889 | 1.586 | 0.927 |
| CHEMBL4089863 | Indazole | 8.09 | CHEMBL4061043 | Indazole | 0.889 | 1.586 | 0.733 |
| CHEMBL4098500 | Indazole | 6.41 | CHEMBL4103757 | Indazole | 0.887 | 0.906 | 1.021 |
| CHEMBL4103757 | Indazole | 7.32 | CHEMBL4098500 | Indazole | 0.887 | 0.906 | 0.114 |
| CHEMBL4060103 | Indazole | 7.59 | CHEMBL4097594 | Indazole | 0.886 | 0.582 | 0.227 |
| CHEMBL4097594 | Indazole | 8.17 | CHEMBL4060103 | Indazole | 0.886 | 0.582 | 0.809 |
| CHEMBL4071463 | Indazole | 8.30 | CHEMBL4060103 | Indazole | 0.875 | 0.716 | 0.943 |
| CHEMBL5269375 | Reversible aminopyrimidine | 7.64 | CHEMBL5275642 | Reversible aminopyrimidine | 0.873 | 1.362 | 0.280 |
| CHEMBL5275642 | Reversible aminopyrimidine | 9.00 | CHEMBL5269375 | Reversible aminopyrimidine | 0.873 | 1.362 | 1.642 |
| CHEMBL5278657 | Reversible aminopyrimidine | 8.28 | CHEMBL5269375 | Reversible aminopyrimidine | 0.873 | 0.646 | 0.926 |
| CHEMBL4079501 | Indazole | 7.52 | CHEMBL4060103 | Indazole | 0.859 | 0.062 | 0.165 |
| CHEMBL4088277 | Indazole | 8.55 | CHEMBL4060039 | Indazole | 0.859 | 0.301 | 1.194 |
| CHEMBL5287229 | Reversible aminopyrimidine | 9.46 | CHEMBL5275642 | Reversible aminopyrimidine | 0.855 | 0.456 | 2.098 |
| CHEMBL5280082 | Reversible aminopyrimidine | 9.40 | CHEMBL5288276 | Reversible aminopyrimidine | 0.852 | 0.332 | 2.040 |
| CHEMBL5288276 | Reversible aminopyrimidine | 9.07 | CHEMBL5280082 | Reversible aminopyrimidine | 0.852 | 0.332 | 1.707 |
| CHEMBL4062509 | Pyrazolopyrimidine | 6.89 | CHEMBL4072299 | Pyrazolopyrimidine | 0.850 | 0.813 | 0.547 |
| CHEMBL4072299 | Pyrazolopyrimidine | 7.70 | CHEMBL4062509 | Pyrazolopyrimidine | 0.850 | 0.813 | 0.341 |
| CHEMBL4099713 | Pyrazolopyrimidine | 6.85 | CHEMBL4072299 | Pyrazolopyrimidine | 0.847 | 0.845 | 0.579 |
| CHEMBL4080424 | Indazole | 7.01 | CHEMBL4079501 | Indazole | 0.838 | 0.510 | 0.420 |
| CHEMBL4081698 | Pyrazolopyrimidine | 5.14 | CHEMBL4103121 (limit) | Pyrazolopyrimidine | 0.833 | contradicts | 2.297 |
| CHEMBL4103121 | Pyrazolopyrimidine | < 5.00 | CHEMBL4081698 | Pyrazolopyrimidine | 0.833 | contradicts | contradicts |
| CHEMBL4082000 | Indazole | 7.80 | CHEMBL4071463 | Indazole | 0.831 | 0.505 | 0.438 |
| CHEMBL2180203 | Pyrazolopyrimidine | 7.22 | CHEMBL4062509 | Pyrazolopyrimidine | 0.825 | 0.336 | 0.211 |
| CHEMBL4063701 | Pyrazolopyrimidine | 5.19 | CHEMBL4103121 (limit) | Pyrazolopyrimidine | 0.825 | contradicts | 2.246 |
| CHEMBL2180204 | Pyrazolopyrimidine | 6.43 | CHEMBL2180203 | Pyrazolopyrimidine | 0.821 | 0.790 | 1.001 |
| CHEMBL4083739 | Pyrazolopyrimidine | < 5.00 | CHEMBL4063701 | Pyrazolopyrimidine | 0.821 | contradicts | contradicts |
| CHEMBL4100655 | Pyrazolopyrimidine | 6.89 | CHEMBL4062509 | Pyrazolopyrimidine | 0.812 | 0.000 | 0.547 |
| CHEMBL4090601 | Pyrazolopyrimidine | 7.70 | CHEMBL4099713 | Pyrazolopyrimidine | 0.810 | 0.845 | 0.341 |
| CHEMBL4073960 | Pyrazolopyrimidine | 7.15 | CHEMBL4095447 | Pyrazolopyrimidine | 0.806 | 0.067 | 0.278 |
| CHEMBL4095447 | Pyrazolopyrimidine | 7.22 | CHEMBL4073960 | Pyrazolopyrimidine | 0.806 | 0.067 | 0.211 |
| CHEMBL4074766 | Indazole | 5.03 | CHEMBL4061043 | Indazole | 0.789 | 1.473 | 2.400 |
| CHEMBL4075015 | Pyrazolopyrimidine | 6.09 | CHEMBL4073960 | Pyrazolopyrimidine | 0.786 | 1.063 | 1.342 |
| CHEMBL4065517 | Indazole | < 5.00 | CHEMBL4074766 | Indazole | 0.785 | contradicts | contradicts |
| CHEMBL4098444 | Indazole | 8.03 | CHEMBL4060039 | Indazole | 0.780 | 0.822 | 0.673 |
| CHEMBL4069284 | Indazole | < 5.00 | CHEMBL4090330 (limit) | Indazole | 0.770 | agrees | contradicts |
| CHEMBL4071151 | Pyrazolopyrimidine | 5.82 | CHEMBL4082783 | Pyrazolopyrimidine | 0.770 | 0.301 | 1.609 |
| CHEMBL4082783 | Pyrazolopyrimidine | 6.12 | CHEMBL4071151 | Pyrazolopyrimidine | 0.770 | 0.301 | 1.308 |
| CHEMBL4090330 | Indazole | < 5.00 | CHEMBL4069284 (limit) | Indazole | 0.770 | agrees | contradicts |
| CHEMBL4069586 | Pyrazolopyrimidine | 6.12 | CHEMBL4082783 | Pyrazolopyrimidine | 0.769 | 0.000 | 1.308 |
| CHEMBL4091966 | Pyrazolopyrimidine | 6.55 | CHEMBL4099254 | Pyrazolopyrimidine | 0.768 | 0.398 | 0.880 |
| CHEMBL4099254 | Pyrazolopyrimidine | 6.15 | CHEMBL4091966 | Pyrazolopyrimidine | 0.768 | 0.398 | 1.278 |
| CHEMBL4094959 | Pyrazolopyrimidine | 7.40 | CHEMBL4095447 | Pyrazolopyrimidine | 0.746 | 0.176 | 0.004 |
| CHEMBL4060919 | Pyrazolopyrimidine | 7.70 | CHEMBL4099713 | Pyrazolopyrimidine | 0.734 | 0.845 | 0.341 |
| CHEMBL4103201 | Pyrazolopyrimidine | 8.00 | CHEMBL4090601 | Pyrazolopyrimidine | 0.712 | 0.301 | 0.642 |
| CHEMBL5285308 | Reversible aminopyrimidine | 7.47 | CHEMBL5269375 | Reversible aminopyrimidine | 0.681 | 0.170 | 0.110 |
| CHEMBL4094527 | Pyrazolopyrimidine | 5.16 | CHEMBL4091966 | Pyrazolopyrimidine | 0.655 | 1.392 | 2.272 |

No system was re-run to produce this report, and no test compound was read.

[Gate script](../scripts/egfr_gate.py) · [Frozen thresholds](../data/egfr-cohort/gate-thresholds.yaml)

Input ledger SHA-256 `3770f5b2ec81da5af200b5548efbf0a3e7d8689202f1169be59f29785d2dfa09`
