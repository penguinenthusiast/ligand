# Ligand

Ligand is a compound-screening workbench for discovery research.

> **What Ligand promises.** Ligand estimates potency for a compound that belongs to a chemotype it holds, measured under one assay protocol. For anything else it returns the measured analogues it does have, names the chemotypes it holds, and gives no number. It never reports a compound as inactive.

**Start with the [case study](docs/case-study.html)**, which covers the whole project in about ten minutes. Every clause of the promise above is a measurement, checked in the [coverage map](reports/egfr-coverage-map.md). Today the gate can answer for three chemotypes: indazoles, pyrazolopyrimidines and reversible aminopyrimidines.

The target is wild-type EGFR, chosen in the first milestone by comparing public ChEMBL assays for EGFR, BRAF and CDK2 to find one protein form and assay context that could support a predictive baseline. The cohort now holds 82 analogues across four chemotypes, measured under a single protocol. Each build step has an HTML plan that was approved before any code was written: [01 scope and audit](docs/plans/plan-01-scope-audit.html), [02 the coverage gate](docs/plans/plan-02-abstention.html), [03 censored labels](docs/plans/plan-03-censored-labels.html), [04 chemical coverage](docs/plans/plan-04-coverage.html), [05 the research agent](docs/plans/plan-05-agent.html).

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

The second command uses the script's pinned RDKit version in an isolated uv environment. Add `--offline` once uv has cached the packages. Each of the 82 analogues receives one prediction from each baseline with its entire chemical series held out, across four series. [Benchmark report](reports/egfr-baseline.md) · [Per-compound predictions](reports/egfr-baseline-predictions.csv)

The follow-up review traces the predictions to the published compound data. It documents two unresolved Engel potency values, three low Grabe values that warrant a sensitivity check, and the results of rerunning the benchmark without those points. [Benchmark review](reports/egfr-baseline-review.md)

## Evaluate the quinoxaline holdout

```sh
uv run --python 3.12 --script scripts/egfr_quinoxaline_holdout.py
```

This run uses the 48 source-reviewed training analogues and one held-out series. It reports error on the six exact values and checks the seven bounds separately. Add `--offline` once uv has cached the packages. [Holdout report](reports/egfr-quinoxaline-holdout.md) · [Prediction ledger](reports/egfr-quinoxaline-predictions.csv) · [Publication review](data/egfr-cohort/publication-review.csv)

## Run the coverage gate

```sh
uv run --python 3.12 --script scripts/egfr_gate.py calibrate
uv run --python 3.12 --script scripts/egfr_gate.py apply
```

The gate decides whether a compound gets a potency estimate at all. `calibrate` reads only the 48 source-reviewed training analogues and writes the error curve; the thresholds are then frozen in `data/egfr-cohort/gate-thresholds.yaml` and `apply` reads that file without refitting. [Plan 02](docs/plans/plan-02-abstention.html) explains why a similarity threshold alone cannot work here.

`apply` exits non-zero when a baseline answers all or none of the held series. That is the pre-registered degeneracy check, not a crash: a gate that never speaks cannot contradict a bound, so the result earns no credit. On the quinoxalines it declines all 13, removing the seven bound contradictions and giving no coverage, while answering 46 of 48 training compounds at the same threshold. [Calibration](reports/egfr-gate-calibration.md) · [Gate report](reports/egfr-gate.md) · [Decisions](reports/egfr-gate-decisions.csv)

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

## Produce a shortlist

```sh
uv run --python 3.12 --script scripts/egfr_shortlist.py --request data/requests/new-series.yaml
uv run --python 3.12 --script scripts/egfr_compare_workflows.py
```

[Plan 05](docs/plans/plan-05-agent.html) adds a bounded research agent with three typed tools: `validate_structures`, `score_compounds` and `lookup_evidence`. The gate runs inside the scoring tool, upstream of the agent, so a refusal arrives already decided and no wording can turn it into a number. The agent finishes by submitting a typed shortlist, which is then checked against the tool results: a potency that was not scored, a citation that was never looked up, a dropped row or a claim of inactivity fails the run and keeps the trace.

A fixed workflow calls the same tools in a fixed order with no model, and is the thing the agent has to beat. Each request is run three times, because a single run is not a measurement for a model.

| Workflow | Runs | Outcomes | Refusals preserved | Faithful runs | Median latency | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed | 3 | 18 / 18 | 9 / 9 | 3 / 3 | 3 ms | $0.0000 |
| Agent | 9 | 54 / 54 | 27 / 27 | 8 / 9 | 10,944 ms | $0.0128 |

The agent never got the science wrong: every outcome matched the gate and every refusal survived. The one rejected run wrote a similarity into a field typed for identifiers, which is a formatting slip rather than a fabrication. **On this task the fixed workflow wins**, which Plan 05 recorded as a legitimate outcome before either was built. [Comparison](reports/agent-vs-fixed.md) · [Requests](data/requests) · [Traces](runs/traces)

The agent needs an OpenRouter key in `ligand/.env`, which is git-ignored. Spending is capped at $5 in `scripts/agent/client.py` and a run that would exceed it does not start; the comparison above cost $0.036 in total. Every call is cached, so repeating a run is free, and a cached re-run will not overwrite the trace that holds the live timing.

## Screen a spreadsheet

```sh
uv run --python 3.12 --script scripts/egfr_screen.py data/screens/example-screen.csv
```

[Plan 06](docs/plans/plan-06-evaluate.html) adds the demonstration. A CSV arrives with whatever columns the sender chose; the command finds the structure column, or stops and names the columns it did find rather than screening the wrong one. On the example spreadsheet, 5 of 14 rows get an estimate and the other 9 appear below them with the reason attached: nothing is dropped. [Shortlist](reports/egfr-shortlist.md) · [As CSV](reports/egfr-shortlist.csv)

## Can it rank?

```sh
uv run --python 3.12 --script scripts/egfr_retrospective.py
```

A scientist does not need an accurate potency, they need the right compounds at the top. Inside a chemotype Ligand holds, the order it produces correlates with measured potency at Spearman +0.30 to +0.44 — informative rather than reliable. Pooling the three chemotypes gives +0.601, and that figure flatters by about a third, because part of the agreement comes from placing a family rather than a compound. Enrichment is reported beside the ceiling the base rate allows. [Retrospective](reports/egfr-retrospective.md)

## Run the workbench

```sh
uv run uvicorn app.api.main:app --reload
```

```sh
cd app/web && npm install && npm run dev
```

[Plan 07](docs/plans/plan-07-workbench.html) puts the approved screens in a browser: the coverage map, the screening intake and the shortlist, plus a fourth added in [Plan 08](docs/plans/plan-08-agent-screen.html) for the agent comparison — the measured result that kept the language model out of the shipped path, with one recorded run stepped through and the single check it failed. The first command serves three endpoints on port 8000, the second serves the interface on 5173 and proxies to it. There is no chemistry in the API — it imports the same functions the command line runs, and every figure on the coverage map is parsed out of a committed report, so the interface cannot drift from the measurements. Uploads are read in memory and never written to disk.

To serve the interface from one process instead, build it first with `cd app/web && npm run build`; FastAPI then serves it at the API's own port.

## Publish the screens without a server

```sh
uv run python scripts/build_fixtures.py
```

```sh
cd app/web && npm run build:fixtures
```

Decision D34: hosting the live API needs a machine with RDKit and the cohort snapshot, so the screens also build as a static copy that serves the API's own frozen answers from `app/web/src/fixtures/`. The second command also writes `dist-static/page.html`, the same page as a fragment, for hosts that supply their own document skeleton. The fixtures are measured output rather than a mock-up, a test fails if they stop matching what the API returns, and the interface says plainly that your own spreadsheet cannot be screened there.

## Tests

```sh
uv run python -m unittest discover -s tests
```

```sh
cd app/web && npm test
```

The first command runs all 122 Python tests in the project environment, which now carries RDKit and FastAPI for the API. Run `uv run --offline python -m unittest discover -s tests` instead and the tests whose scripts pin dependencies in their own headers will skip. The second runs the 8 interface tests, which check that only an estimate ever renders a potency figure.

Two of the API tests are the ones worth reading. One compares the screening response with `reports/egfr-shortlist.csv` row for row, and one re-reads the coverage map with its own parser and compares every figure the interface shows. Between them they fail the build the moment the workbench and the measurements disagree, which is the one failure this project has actually suffered: a true number, correctly computed, then retyped into prose and left behind when the data moved.
