# Can Ligand rank?

A scientist choosing compounds does not need an accurate potency, they need the right
compounds at the top of the list. Five plans measured error; this measures order.

Leave-one-out over the 48 compounds of the source-reviewed cohort. A
compound can be ranked only if its label and its prediction are both exact values, and
only if the gate would answer for it at all, which leaves **39**.

## Inside a chemotype, which is where a researcher stands

| Chemotype | Compounds | Spearman | Mean error (pIC50) |
| --- | ---: | ---: | ---: |
| Pyrazolopyrimidine | 18 | +0.412 | 0.464 |
| Indazole | 15 | +0.302 | 0.886 |
| Reversible aminopyrimidine | 6 | +0.441 | 0.748 |

**Pooled across all three: +0.601** — and that figure flatters by about a
third. Part of the agreement in a pooled list comes from placing a *family* correctly
rather than a *compound*, and families differ in average potency. A researcher is
always already inside one family, so the per-chemotype figures above are the ones
that describe what they would experience.

The per-family correlations are weak to moderate. The order is informative rather than
reliable, which is worth saying plainly: Ligand's value is mostly that it refuses what
it cannot support and shows the measured analogues behind what it does say. The
ranking is a modest bonus on top of that.

## Enrichment, with the ceiling it is measured against

If two thirds of a set is already potent, picking at random puts potent compounds on
top two thirds of the time, and no ranking can beat chance by more than one and a
half times. Every enrichment below is printed beside that ceiling.

| Active means | Base rate | Ceiling | Top 5 | Top 10 | Top 20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ≤ 100 nM | 67% | 1.50× | 1.50× (5/5) | 1.35× (9/10) | 1.28× (17/20) |
| ≤ 32 nM | 49% | 2.05× | 1.64× (4/5) | 1.64× (8/10) | 1.54× (15/20) |
| ≤ 10 nM | 31% | 3.25× | 1.95× (3/5) | 1.62× (5/10) | 1.79× (11/20) |

At ≤ 100 nM the ceiling is low and the result sits on it, which looks like a perfect
score and proves little: the cohort is mostly potent compounds because published
medicinal chemistry is mostly potent compounds. At ≤ 10 nM the base rate falls, the
ceiling rises, and the result stays above chance with room to have failed. That is the
one to quote.

## Where the order goes wrong

| Chemotype | Compound | Measured | Predicted from | Tanimoto | Error (pIC50) |
| --- | --- | ---: | --- | ---: | ---: |
| Pyrazolopyrimidine | CHEMBL4075015 | 810 nM | CHEMBL4073960 | 0.786 | 1.063 |
| Pyrazolopyrimidine | CHEMBL4060919 | 20 nM | CHEMBL4099713 | 0.734 | 0.845 |
| Indazole | CHEMBL4061043 | 312 nM | CHEMBL4089863 | 0.889 | 1.586 |
| Indazole | CHEMBL4089863 | 8.1 nM | CHEMBL4061043 | 0.889 | 1.586 |
| Reversible aminopyrimidine | CHEMBL5269375 | 23 nM | CHEMBL5275642 | 0.873 | 1.362 |
| Reversible aminopyrimidine | CHEMBL5275642 | 1 nM | CHEMBL5269375 | 0.873 | 1.362 |

Observed potency across these 39 compounds spans 0.35 nM to 9272 nM, with a standard deviation of 1.01 pIC50. An error of 1.0 is a tenfold
miss, so the largest misses above are real but not wild.

## What this does and does not show

Leave-one-out answers: given everything else the cohort has measured, could Ligand
have called this compound? That is a fair question, and it is the one the gate's
promise rests on, since the gate only answers when a close measured analogue exists.

It is **not** a test of generalisation to new chemistry. That question was answered by
the quinoxaline series, which the gate declined entirely, and by the measurement that
no cross-chemotype pair in the cohort reaches the gate's threshold. Nothing here
contradicts that, and no number on this page should be read as a claim about a
chemotype Ligand does not hold.

Gate threshold 0.70 Tanimoto · [Coverage map](egfr-coverage-map.md) · [Benchmark](egfr-baseline.md) · [Gate](egfr-gate.md)
