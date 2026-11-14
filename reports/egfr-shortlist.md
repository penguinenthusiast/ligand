# Screening shortlist

`example-screen.csv`, 14 rows. Structures read from the column 'Structure (SMILES)', labels from 'Internal ID'.

**5 of 14 rows received a potency estimate.** The rest are below, with
what Ligand does know about them. Nothing has been dropped.

## Estimates, most potent first

| # | Compound | Estimate | Chemotype | Nearest measured analogue | Tanimoto |
| ---: | --- | ---: | --- | --- | ---: |
| 1 | RAP-011 | 0.4 nM | Reversible aminopyrimidine | CHEMBL5280082 | 0.7619 |
| 2 | RAP-002 | 23 nM | Reversible aminopyrimidine | CHEMBL5269375 | 0.8732 |
| 3 | RAP-007 | 23 nM | Reversible aminopyrimidine | CHEMBL5269375 | 0.8267 |
| 4 | REF-CHEMBL | 23 nM | Reversible aminopyrimidine | CHEMBL5269375 | 0.8267 |
| 5 | PZP-021 | 140 nM | Pyrazolopyrimidine | CHEMBL4099713 | 0.7313 |

An estimate is the measured potency of the nearest analogue, which is why the
analogue and its closeness are shown beside it. Follow the citation before acting.

## At or below the measured range

The closest analogue is itself at or below the weakest measurement in the cohort, so Ligand reports a range rather than a figure. It does not say these are inactive: it holds too few measured failures to tell weak from inactive.

| Compound | Nearest analogue | Tanimoto | Reason |
| --- | --- | ---: | --- |
| PZP-014 | CHEMBL4103121 | 0.8125 | below_measured_range |
| SALT-01 | CHEMBL4083739 | 1.0 | below_measured_range |

## No estimate: no close measured analogue

These compounds are not within reach of anything Ligand has measured. The nearest analogue is named so you can judge the distance yourself.

| Compound | Nearest analogue | Tanimoto | Reason |
| --- | --- | ---: | --- |
| PYI-003 | CHEMBL4060103 | 0.2157 | no_close_analogue |
| PYI-009 | CHEMBL4103121 | 0.1868 | no_close_analogue |
| QX-7a | CHEMBL4090330 | 0.2184 | no_close_analogue |
| QX-7b | CHEMBL4090330 | 0.1739 | no_close_analogue |

## Could not be read

These rows never reached the gate.

| Compound | Nearest analogue | Tanimoto | Reason |
| --- | --- | ---: | --- |
| BAD-01 | — | — | unparseable |
| BLANK-01 | — | — | empty |
| REF-OSI | — | — | looks_like_a_name |

---

Ligand estimates potency for a compound that belongs to a chemotype it holds, measured
under one assay protocol. For anything else it returns the measured analogues it does
have and gives no number. It never reports a compound as inactive.

[Full shortlist as CSV](egfr-shortlist.csv) · [What chemistry Ligand holds](egfr-coverage-map.md) · [Can it rank?](egfr-retrospective.md)
