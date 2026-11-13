# Wild-type EGFR across assay protocols

8 November 2026 · M1 evaluation checkpoint

The targeted source review found independent wild-type EGFR measurements under different protocols. Across studies, the same compounds showed 4.8-fold to 176-fold differences in exact IC50. A separate experiment that varied ATP within one assay also showed different shifts for different compounds. Keep the 54 eligible reference measurements as one protocol group for the first baseline. [Reference coverage audit](egfr-coverage.md)

## Match the assay before comparing the compound

| Study | Wild-type construct | Readout | ATP | Preincubation / reaction |
| --- | --- | --- | --- | --- |
| Reference group | Human GST-fused EGFR 669–1210 | HTRF KinEASE-TK | 9.5 µM | 30 / 25 min |
| Yang et al. | Human GST-fused EGFR 669–1210 | HTRF with TK peptide | At Km per ChEMBL. Absolute concentration unconfirmed. | 30 / 20 min |
| Zhao et al. | Human EGFR 696–1022 kinase domain | HTRF KinEASE | 1,000 µM | 30 / 30 min |
| Melis et al. | Human EGFR 669–1210 | Mobility shift | Near Km and 1,000 µM | 60 min reaction |

Yang is the closest independent HTRF candidate among the reviewed sources. A protocol search also found a matching wild-type assay in do Amaral et al., which shares investigators and the same enzyme lot with the reference group. This is a lead for a further series within the reference protocol. [Yang assay and paper](https://www.ebi.ac.uk/chembl/explore/assay/CHEMBL4707739) · [Zhao methods](https://www.pnas.org/doi/10.1073/pnas.2417144121) · [Melis §2.2](https://www.frontiersin.org/journals/oncology/articles/10.3389/fonc.2026.1952701/full) · [Do Amaral methods and author contributions](https://pmc.ncbi.nlm.nih.gov/articles/PMC6327040/)

## Shared controls across studies

We joined Yang and the eligible reference rows by ChEMBL parent ID and checked the shared osimertinib structure. Both rows are exact positive wild-type biochemical IC50 values without a quality or possible duplicate flag. Two other Yang controls, gefitinib and erlotinib, have possible duplicate flags and stay outside the numeric comparison. Yang has seven unflagged exact measurements in total, including osimertinib and six compounds with parent IDs absent from the reference group. Zhao's two matched control values come from the wild-type column of Table 2. [Reference and Yang activity records](egfr-activity-ledger.csv) · [Yang paper](https://pubmed.ncbi.nlm.nih.gov/31869655/) · [Zhao Table 2](https://www.pnas.org/doi/10.1073/pnas.2417144121)

| Compound | Reference IC50 (nM) | Independent IC50 (nM) | Ratio to reference | ΔpIC50 |
| --- | ---: | ---: | ---: | ---: |
| Osimertinib · Yang | 2.0 | 33.7 | 16.9× | −1.23 |
| Osimertinib · Zhao | 2.0 | 9.6 ± 0.2 | 4.8× | −0.68 |
| Mobocertinib · Zhao | 0.025 | 4.4 ± 1.5 | 176× | −2.25 |

Reference activity IDs are `18189802` and `25098080`. The Yang osimertinib activity ID is `22782707`. The held Yang control IDs are `22782705` and `22782706`. Ratios divide the independent IC50 by the reference IC50 using the reported point estimates. ΔpIC50 is the negative base-10 logarithm of that ratio. These comparisons change several assay conditions at once, so the differences cannot be assigned to any single setting. [Frozen ChEMBL snapshot](../data/egfr-coverage/manifest.json)

## Change ATP within one study

Melis et al. used the same mobility shift setup to test four inhibitors against wild-type EGFR at ATP near Km and at 1 mM ATP. The ratio varies substantially by compound. That rules out treating the observed shift as one common multiplier for these four compounds. [Melis Table 2 and §2.2](https://www.frontiersin.org/journals/oncology/articles/10.3389/fonc.2026.1952701/full)

| Compound | Near Km IC50 (nM) | 1 mM ATP IC50 (nM) | Ratio |
| --- | ---: | ---: | ---: |
| Osimertinib | 12.5 | 1,510 | 121× |
| BLU-945 | 86.0 | 1,490 | 17.3× |
| JBJ-09-063 | 17.5 | 148 | 8.5× |
| Silevertinib | 0.265 | 10.7 | 40.4× |

## Exploratory baseline design

Use the 48 analogue measurements in the reference protocol. Keep the six named controls for assay checks. Hold out one entire chemical series per fold, giving test sets of 15 indazoles, 23 pyrazolopyrimidines and 10 reversible aminopyrimidines. Compare a training-set median with a molecular-similarity baseline on identical folds and report pIC50 error separately for each series. Each series corresponds to one publication in this set, so the result measures transfer across series and publications within a single research group. [Series counts and activity ledger](egfr-coverage.md)

Keep Yang, Zhao and Melis as separate assay checks. Yang could support a small cross-protocol stress test after standardizing and checking the identities of its six candidate compounds. The first benchmark answers whether the reference dataset supports prediction across its measured chemical series. A broader external evaluation requires more independent coverage.

The benchmark ran on this split. [Results and prediction ledger](egfr-baseline.md)
