# Ligand

Ligand is a compound-screening workbench for discovery research. Its first milestone compares public ChEMBL assays for EGFR, BRAF and CDK2 to find a single protein form and assay context suitable for a predictive baseline.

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
