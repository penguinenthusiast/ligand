# Ligand three-target assay audit

Snapshot **ChEMBL_37**, retrieved 2026-11-08.

## Activity query counts

| Target | IC50 rows | Exact positive IC50 in nM |
| --- | ---: | ---: |
| EGFR (CHEMBL203) | 26,600 | 19,643 |
| BRAF (CHEMBL5145) | 11,017 | 9,105 |
| CDK2 (CHEMBL301) | 3,692 | 2,798 |

These counts cover the full activity queries before assay, protein form, quality and structure review. Each row is a reported measurement.

## Reviewed pilot

Assays were selected to probe comparability and failure cases. The snapshot keeps the first eight activity rows per selected assay by activity ID, or all rows if fewer. Sample counts describe these pages only.

| Target | Assays | Documents | Rows | Reported structures | Include | Limits | Exclude | Needs review |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EGFR | 4 | 4 | 25 | 25 | 7 | 1 | 9 | 8 |
| BRAF | 4 | 4 | 12 | 12 | 0 | 0 | 1 | 11 |
| CDK2 | 6 | 5 | 27 | 25 | 0 | 0 | 19 | 8 |

Reported structure counts use distinct source SMILES strings. Chemical identity and scaffold coverage are separate checks for the next stage.

### Assay review notes

**EGFR**

- Include. Wild-type human EGFR cytoplasmic domain (669–1210), GST tag and HTRF KinEASE-TK. Tomassi et al. report 9.5 µM ATP, 30 min inhibitor preincubation and a 25 min reaction. [CHEMBL4009506](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL4009506) · [CHEMBL4007434](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL4007434)
- Exclude. Description gives residues 695 to end, a different substrate and an ADP-Glo readout. ChEMBL labels the format cell-based, which needs source verification. [CHEMBL4024934](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL4024934) · [CHEMBL4024706](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL4024706)
- Exclude. EGFR phosphorylation in HepG2 cells measured by Western blot. [CHEMBL4274206](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL4274206) · [CHEMBL4270595](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL4270595)
- Needs review. La Motta et al. describe a different Omnia fluorescence assay for their prospective screen. The sampled pIC50 rows still need tracing to their original experiments before we can judge protocol compatibility. [CHEMBL944276](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL944276) · [CHEMBL1140899](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL1140899)

**BRAF**

- Needs review. Blackburn et al., note 15, assigns 18 nM (compound 42) and 17 nM (compound 20) to wild-type BRAF, resolving the V600E metadata conflict for these two values. The detailed method in note 8 names V600E. Verify the wild-type construct and conditions before pooling. [CHEMBL1786946](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL1786946) · [CHEMBL1781905](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL1781905)
- Needs review. The description specifies human wild-type BRAF and an N-terminal His tag. Check the construct boundaries, readout and whether the source is a repeat citation. [CHEMBL3239792](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL3239792) · [CHEMBL3232715](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL3232715)
- Needs review. The assay describes wild-type BRAF of unknown origin and a mutant MEK1 substrate. Check BRAF origin and construct separately from the substrate. [CHEMBL4050074](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL4050074) · [CHEMBL4049397](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL4049397)
- Exclude. BRAF V600E in cells with a downstream ERK phosphorylation readout. [CHEMBL5662545](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL5662545) · [CHEMBL5661971](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL5661971)

**CDK2**

- Exclude. Human CDK2 with cyclin E. Track this as a possible separate complex scope. [CHEMBL1035820](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL1035820) · [CHEMBL1154537](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL1154537)
- Exclude. Recombinant human CDK2 with cyclin A3 and a peptide phosphorylation readout. [CHEMBL3619459](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL3619459) · [CHEMBL3616388](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL3616388)
- Exclude. CDK2 R150A with cyclin A3. [CHEMBL3619465](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL3619465) · [CHEMBL3616388](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL3616388)
- Needs review. The description names two possible cyclin partners without identifying which one generated these values. [CHEMBL3705130](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL3705130) · [CHEMBL3639187](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL3639187)
- Exclude. Defined CDK2 and cyclin A complex. The first page contains lower bounds only. [CHEMBL3705366](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL3705366) · [CHEMBL3638874](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL3638874)
- Needs review. Confidence 8 and insufficient construct and cyclin details. [CHEMBL662525](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL662525) · [CHEMBL1135889](https://www.ebi.ac.uk/chembl/explore/document/CHEMBL1135889)

Source data by EMBL-EBI ChEMBL, [CC BY-SA 3.0](https://chembl.gitbook.io/chembl-interface-documentation/frequently-asked-questions/general-questions).
