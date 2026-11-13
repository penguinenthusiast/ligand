# Wild-type EGFR · Fourth-series holdout

12 November 2026 · M2

> **This page records two runs.** Everything up to “Reproduce” is the frozen holdout of 12 November,
> when the series had never been used. Plan 03 later added five measured failures to the training
> cohort, so the script now prints different numbers; that run is a disclosed second look, reported
> at the end, and it is not a held-out result. Decision D14 explains why.

I froze a source-reviewed training set of 43 analogues and tested the two existing baselines on the quinoxalines from do Amaral et al. The training median was closer on the six compounds with exact IC50 values. Both baselines contradicted the reported bounds for the other seven compounds.

## Freeze the reference cohort

The publication review joins back to the frozen ChEMBL ledger by activity ID. It records a compound number or name, source location, published IC50 in nM where verified, and a disposition for each of the 54 eligible records. The 43 training analogues comprise 15 indazoles, 21 pyrazolopyrimidines and seven reversible aminopyrimidines. Two Engel values remain in source review, three Grabe values stay available for sensitivity analysis, and the six named controls stay with the assay audit. This conservative training set is the same 43-compound subset used in the earlier sensitivity review. [Publication review ledger](../data/egfr-cohort/publication-review.csv) · [ChEMBL activity ledger](egfr-activity-ledger.csv) · [Earlier source review](egfr-baseline-review.md)

## Check the fourth series

Do Amaral et al. report the same wild-type assay settings as the reference group on the fields we matched. The study used Carna lot `13CBS-0005K` at 0.67 nM nominal EGFR, 9.5 µM ATP, 1 µM TK peptide, a 30-minute preincubation and a 25-minute HTRF reaction. The authors include collaborators from the reference group, so this holdout measures transfer to a new chemical series under matching assay conditions. Independent-lab validation remains open. [Do Amaral et al., methods and author contributions](https://pmc.ncbi.nlm.nih.gov/articles/PMC6327040/)

Table 1 has 13 quinoxalines, with six exact wild-type values and seven reported as `>10,000 nM`, plus three controls. The table extract keeps each relation and the standard deviation where the paper provides one. The exact value for 7j, for example, is 123 nM with an SD of 134 nM. The scores use the published point estimates. A ChEMBL document search by DOI returned zero results on 12 November, so the holdout uses the DOI and publication compound numbers. I encoded the structures from the synthesis names, including reported alkene geometry, and checked the calculated deprotonated masses against the reported ions. The structures had no normalized identity overlap with the 54 reference records. The 13 share one exact Bemis–Murcko scaffold, which is absent from the training set. [Table 1 extract](../data/egfr-cohort/quinoxaline-table1.csv) · [Original Table 1 and synthesis](https://pmc.ncbi.nlm.nih.gov/articles/PMC6327040/) · [ChEMBL DOI query](https://www.ebi.ac.uk/chembl/api/data/document.json?doi=10.1038%2Fs41598-018-36846-7)

## Score exact values and bounds separately

The same training median and chirality-aware Morgan nearest neighbor from the exploratory run scored all 13 quinoxalines. The training set contains only the 43 source-reviewed analogues. The exact-value score is mean absolute error in pIC50. For a bound of `IC50 > 10,000 nM`, any prediction at or below 10,000 nM contradicts the reported measurement. The true IC50 on that side of the bound is unknown, so those cases contribute to the contradiction count.

| Check | Training median | Nearest neighbor |
| --- | ---: | ---: |
| MAE across six exact IC50 values, pIC50 | **0.905** | 1.988 |
| Predictions contradicting a reported bound | 7 / 7 | 7 / 7 |

The training median gave every compound a prediction of 40 nM. For the seven bounded compounds, that is more than 250-fold below their actual IC50. The nearest neighbor had a median similarity of 0.210 across the six exact cases and 0.193 across all 13. It borrowed 9,272 nM for compound 7h, which measured 25 nM. Even the closest training compound had only 0.229 Tanimoto similarity for 7h. [Per-compound predictions](egfr-quinoxaline-predictions.csv)

The exact-value score alone leaves out more than half the series, including all seven compounds known to be weaker than 10,000 nM. Keeping both metrics shows that neither baseline identified those weak compounds. Future evaluation should preserve the bounds when judging whether a shortlist can screen out weak candidates.

## Reproduce

From the Ligand folder, run `uv run --offline --python 3.12 --script scripts/egfr_quinoxaline_holdout.py` after uv has cached the pinned RDKit environment. The script joins the published review to the frozen activity ledger, checks compound identities, regenerates the prediction CSV and prints both scores. I independently recomputed all 13 predictions from the fingerprint bits and verified that the original exploratory outputs still regenerate byte for byte. [Holdout script](../scripts/egfr_quinoxaline_holdout.py)

## 13 November 2026 · Disclosed second look

Plan 03 kept the censored rows the audit used to discard, so the training cohort grew from 43 exact values to 48: the same 43 plus five compounds measured as inactive up to 10 µM, three from Tomassi and two from Engel. Rerunning this script against that cohort is not a second holdout. The series was already used on 12 November, and decision D14 allows one disclosed rerun rather than a fresh claim of generalization. A clean test needs a new series, as this one was.

| Check | Training median | Nearest neighbor |
| --- | ---: | ---: |
| Pairs scored as an error | 6 | 1 |
| MAE across those pairs, pIC50 | **0.905** | 2.194 |
| Agrees with a reported bound | 0 | **7** |
| Contradicts a reported bound | 7 | 5 |

The training median is unchanged, to the digit. It averages exact values only, so five limits leave it where it was, and one number can never express a failure. That was decision D13, and the run confirms the rule rather than testing it.

The nearest neighbor changed completely. Twelve of the thirteen quinoxalines now have a measured failure as their closest analogue, so the rule predicts "inactive" for nearly the whole series. Every one of the seven bounds it previously contradicted is now an agreement. It also calls five of the six measurable compounds inactive, including 7h at 25 nM and 7l at 101 nM. The rule did not learn where the weak compounds are; it moved its one guess to the weak end and was right about the half of the series that is weak.

The reason is distance, not chemistry. Inside the training cohort, where every compound has a relative at about 0.83 Tanimoto, the five failures become the nearest analogue for only 2 of 43 compounds. The quinoxalines have nothing close at all: their nearest analogue sits near 0.2 before and after. At that range the ranking is close to arbitrary, and five additions were enough to flip twelve of thirteen. [Cohort comparison and reach](egfr-censored-cohort.md)

The coverage gate declines all thirteen either way, because 0.2 is far below its 0.70 threshold. None of this reaches a shortlist, which is the gate working as intended. [Gate report](egfr-gate.md)
