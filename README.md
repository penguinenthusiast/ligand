# Ligand

Ligand is a compound-screening workbench for discovery research.

> **What Ligand promises.** Ligand estimates potency for a compound that belongs to a chemotype it holds, measured under one assay protocol. For anything else it returns the measured analogues it does have, names the chemotypes it holds, and gives no number. It never reports a compound as inactive.

Every clause of that promise is a measurement, checked in the [coverage map](reports/egfr-coverage-map.md). Today the gate can answer for three chemotypes: indazoles, pyrazolopyrimidines and reversible aminopyrimidines. Its first milestone compares public ChEMBL assays for EGFR, BRAF and CDK2 to find a single protein form and assay context suitable for a predictive baseline.

## Run the pilot audit

From the Ligand folder, using uv with Python 3.12 available:

```sh
uv run --offline ligand audit
uv run --offline ligand audit --report reports/assay-audit.md --ledger reports/activity-ledger.csv
uv run --offline python -m unittest discover -s tests
```

The audit checks the frozen snapshot, joins activities to their assays and documents, and combines row checks with the decisions in `data/pilot/assay-review.csv`. It emits one disposition per activity and keeps the original relations and values, including bounds.

- [Plan 01](docs/plans/plan-01-scope-audit.html) describes the three-target build.
- [Research brief](docs/research-brief.md) records the decision, assay scope and next review.
- [Assay audit](reports/assay-audit.md) separates full query counts from reviewed pilot results.
- [Snapshot manifest](data/pilot/manifest.json) records queries, release, attribution and hashes for the saved responses.
- [Activity ledger](reports/activity-ledger.csv) gives the disposition and reasons for each sampled measurement.

The snapshot contains a deliberate selection of assays for feasibility review. The wider query counts describe activity records, while the pilot report counts distinct reported structures within the sample. The source review selected wild-type EGFR for the exploratory benchmark.

## Rebuild the expanded EGFR audit

```sh
uv run --offline python scripts/egfr_coverage.py
```

The expanded audit reviews every activity row in 13 selected assays and counts eligible ChEMBL parent compounds by chemical series. It uses a separate frozen snapshot with the same row checks as the pilot. [Coverage report](reports/egfr-coverage.md) · [Activity ledger](reports/egfr-activity-ledger.csv) · [Snapshot manifest](data/egfr-coverage/manifest.json)

The independent assay check compares shared control compounds and explains the evaluation split. [Protocol comparison](reports/egfr-protocol-comparison.md)

## Run the exploratory EGFR benchmark

```sh
uv run --offline python scripts/egfr_coverage.py
uv run --python 3.12 --script scripts/egfr_baseline.py
```

The second command uses the script's pinned RDKit version in an isolated uv environment. Add `--offline` once uv has cached the packages. Each of the 48 analogues receives one prediction from each baseline with its entire chemical series held out. [Benchmark report](reports/egfr-baseline.md) · [Per-compound predictions](reports/egfr-baseline-predictions.csv)

The follow-up review traces the predictions to the published compound data. It documents two unresolved Engel potency values, three low Grabe values that warrant a sensitivity check, and the results of rerunning the benchmark without those points. [Benchmark review](reports/egfr-baseline-review.md)

## Evaluate the quinoxaline holdout

```sh
uv run --python 3.12 --script scripts/egfr_quinoxaline_holdout.py
```

This run uses 43 source-reviewed training analogues and one held-out series. It reports error on the six exact values and checks the seven bounds separately. Add `--offline` once uv has cached the packages. [Holdout report](reports/egfr-quinoxaline-holdout.md) · [Prediction ledger](reports/egfr-quinoxaline-predictions.csv) · [Publication review](data/egfr-cohort/publication-review.csv)

## Run the coverage gate

```sh
uv run --python 3.12 --script scripts/egfr_gate.py calibrate
uv run --python 3.12 --script scripts/egfr_gate.py apply
```

The gate decides whether a compound gets a potency estimate at all. `calibrate` reads only the 43 training analogues and writes the error curve; the thresholds are then frozen in `data/egfr-cohort/gate-thresholds.yaml` and `apply` reads that file without refitting. [Plan 02](docs/plans/plan-02-abstention.html) explains why a similarity threshold alone cannot work here.

`apply` exits non-zero when a baseline answers all or none of the held series. That is the pre-registered degeneracy check, not a crash: a gate that never speaks cannot contradict a bound, so the result earns no credit. On the quinoxalines it declines all 13, removing the seven bound contradictions and giving no coverage, while answering 41 of 43 training compounds at the same threshold. [Calibration](reports/egfr-gate-calibration.md) · [Gate report](reports/egfr-gate.md) · [Decisions](reports/egfr-gate-decisions.csv)

## Measured failures

```sh
uv run --python 3.12 --script scripts/egfr_censored.py
```

Since [Plan 03](docs/plans/plan-03-censored-labels.html) the audit keeps censored measurements instead of discarding them. Seven rows in the frozen snapshot report a limit and pass every other check; the source review traced five failures into the training cohort, which now holds 43 exact values and 5 compounds measured as inactive up to 10 µM. A label carries its relation everywhere and never enters a mean: against a bound a prediction can only agree or contradict.

This script compares the cohort before and after and measures reach, the only route by which a failure changes a prediction. Inside the cohort the five failures are nearest for 2 of 43 compounds; on the quinoxaline series they are nearest for 12 of 13, because nothing there has a close analogue either way. [Cohort comparison](reports/egfr-censored-cohort.md) · [Per-compound reach](reports/egfr-censored-reach.csv)

## Map the chemical coverage

```sh
uv run --python 3.12 --script scripts/egfr_coverage_map.py
```

[Plan 04](docs/plans/plan-04-coverage.html) measured where the gate's threshold sits. Of 2,420 cross-series pairs none reaches 0.70, and no compound's closest analogue outside its own chemotype does either, while 79 of 82 clear it inside their own. The threshold is a membership test, so coverage is a count of chemotypes rather than a quantity to raise gradually.

Two assays held since November only for unconfirmed ATP and substrate concentrations were settled on the laboratory's documented protocol, adding a fourth chemotype: 28 trisubstituted pyridinylimidazoles. Neither paper's compound table is reachable, so the new compounds carry no publication compound number and stay out of the source-reviewed training cohort; the gate and the quinoxaline holdout are unchanged. [Coverage map](reports/egfr-coverage-map.md) · [Every pair](reports/egfr-similarity-pairs.csv)

## Tests

```sh
uv run --offline python -m unittest discover -s tests
uv run --python 3.12 --with rdkit==2026.9.1 --with pyyaml==6.0.3 python -m unittest discover -s tests
```

The first command runs the audit tests; the gate and censored-label tests skip, because those scripts pin their dependencies in their own headers. The second runs all 38.
