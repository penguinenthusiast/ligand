# Ligand research brief

## Research decision

A discovery scientist needs to choose which compounds to test against a specific human kinase construct. Ligand will eventually produce a shortlist with predicted potency, measured analogs, citations and reliability notes. The first milestone asks whether public measurements can support one scientifically coherent shortlist.

## Three-target feasibility pilot

| Target | Initial scope | Question for review |
| --- | --- | --- |
| EGFR · CHEMBL203 | Wild-type human EGFR cytoplasmic domain, residues 669–1210, with a GST tag and the HTRF protocol in CHEMBL4009506 as the pilot reference | Do independent sources use a comparable construct, substrate and protocol? |
| BRAF · CHEMBL5145 | Wild-type human BRAF enzyme assays, with exact construct to be determined | The paper resolves the protein form for CHEMBL1786946. Can we confirm the construct and assay conditions for its wild-type values? |
| CDK2 · CHEMBL301 | Human CDK2 with the experimental partner and ATP conditions documented | Do the records support a consistent single-protein assay, or would a specified cyclin complex need its own scope? |

The endpoint is exact, finite positive IC50 in nM. The benchmark converts it to pIC50 as `9 − log10(IC50 in nM)`. A bound stays in the audit with its original qualifier. Each included row requires a reported structure, source provenance, direct single-protein assignment and an assay that fits the reviewed context. The pilot puts flagged quality values outside the eligible set and sends possible duplicate citations to review when they otherwise pass.

The live activity queries counted all standardized IC50 rows and then applied the exact, positive and nM gates. For assay review, we chose four EGFR, four BRAF and six CDK2 assays to inspect different constructs, assay formats and known edge cases. We kept the first eight activities per assay in activity-ID order, or the whole assay when fewer were available. The sample includes other endpoints and bounds to exercise the audit rules. The snapshot stores the activity records with ChEMBL molecule IDs and reported structures, the assay records and their source documents. It also keeps the target and assay discovery queries.

## Source review

The BRAF review resolved a protein-form conflict. The EGFR review found a close match on several assay settings, with eligibility still pending. The pilot still has seven eligible rows, all from CHEMBL4009506. [Generated assay audit](../reports/assay-audit.md)

### BRAF · Match the measured value to the paper

| ChEMBL activity | ChEMBL molecule | Compound in Blackburn et al. | Wild-type IC50 |
| --- | --- | --- | ---: |
| 6230435 | CHEMBL1782352 | 42 (Table 2) | 18 nM |
| 6230436 | CHEMBL1782188 | 20 (Table 1) | 17 nM |

Note 15 explicitly assigns these two values to wild-type BRAF. ChEMBL's description agrees, while its structured mutation field says `V600E`. The detailed enzyme method in note 8 specifies V600E. The audit records the paper's wild-type assignment and holds the rows for review of the wild-type construct and assay conditions. The frozen ChEMBL fields retain the original conflict. [Blackburn et al., notes 8 and 15](https://www.lookchem.com/FreePDFArticle/1244694-64-1.htm)

### EGFR · Compare what the experiments measured

| Protocol detail | Tomassi et al. (2017), pilot reference | Fassunke et al. (2018), follow-up |
| --- | --- | --- |
| Wild-type enzyme | Carna lot `13CBS-0005K`, 0.67 nM | Same lot and concentration |
| Readout and reaction time | HTRF KinEASE-TK peptide phosphorylation, 25 min | Same readout and reaction time |
| ATP and peptide concentrations | 9.5 µM ATP and 1 µM peptide | Unspecified in the fixed-endpoint methods |
| Inhibitor preincubation | 30 min for fixed-endpoint IC50 | Unspecified for the fixed endpoint. The kinetic experiments varied incubation time. |

Fassunke et al. report a close protocol match and show wild-type results for afatinib and osimertinib in Figure 5c. The studies share authors, and the missing fixed-endpoint settings and measurement provenance need checking before adding rows or counting independent coverage. [Tomassi et al., experimental section](https://www.lookchem.com/FreePDFArticle_1380917-35-0_70919618.htm) · [Fassunke et al., methods and Figure 5](https://www.nature.com/articles/s41467-018-07078-0)

The existing ChEMBL candidate CHEMBL944276 still needs measurement-level tracing. La Motta et al. compiled published activities for the QSAR study and describe a separate Omnia continuous fluorescence assay for compounds they screened. That prospective protocol used 100 µM ATP and a 30 min fluorescence time course. We have yet to verify the original protocols for the eight sampled pIC50 records. [La Motta et al., data set and experimental section](https://www.academia.edu/871192/Computational_Studies_of_Epidermal_Growth_Factor_Receptor_Docking_Reliability_Three_Dimensional_Quantitative_Structure_Activity_Relationship_Analysis_and_)

## Expanded EGFR audit · 8 November 2026

Three ChEMBL description searches for `HTRF`, `KinEASE` and `669` returned 503 distinct human EGFR target assay records. We selected 13 assays whose descriptions combined an HTRF method with the reference construct or timing, including nearby protocols for comparison. We retrieved every activity for those assays and reviewed all 245 rows. The targeted search can miss experiments whose descriptions omit these terms. [Query manifest](../data/egfr-coverage/manifest.json) · [Coverage report](../reports/egfr-coverage.md)

| Compatible primary source | Assay | Eligible compounds | Main chemistry series |
| --- | --- | ---: | --- |
| Tomassi et al. (2017) | CHEMBL4009506 | 16 | Indazoles |
| Engel et al. (2017) | CHEMBL4041412 | 25 | Pyrazolopyrimidines |
| Grabe et al. (2023) | CHEMBL5260455 | 13 | Reversible aminopyrimidines |

The papers match on the wild-type HTRF readout, 9.5 µM ATP, 1 µM peptide, 30 min inhibitor preincubation and 25 min reaction. Grabe used the same Carna enzyme lot as Tomassi. ChEMBL identifies Engel’s assay as an N-terminal GST-fused human wild-type EGFR cytoplasmic domain assay. All three papers share the Rauh research group. They establish coverage across three compound series within a shared protocol, while independent lab coverage remains unconfirmed. [Tomassi methods](https://www.lookchem.com/FreePDFArticle_1380917-35-0_70919618.htm) · [Engel methods](https://www.lookchem.com/FreePDFArticle/1407966-49-7.htm) · [Grabe supplement, page S6](https://ndownloader.figshare.com/files/40210128)

The 54 eligible rows have 54 distinct ChEMBL parent IDs and 54 distinct reported SMILES. The manual series tally is 15 indazoles, 23 pyrazolopyrimidines and 10 reversible aminopyrimidines, plus six reference controls. We held possible repeat citations and kept the existing quality gates. For example, the audit excludes the flagged 0.008 nM Grabe row even though the value and nM unit appear in Table S2. That leaves the measurement available for a later quality review. [Activity ledger](../reports/egfr-activity-ledger.csv) · [Grabe supplement, Table S2](https://ndownloader.figshare.com/files/40210128)

Günther’s assay has 29 otherwise eligible rows, but the original wild-type ATP and peptide concentrations are still unconfirmed. Yang’s study offers a separate source with the same construct and a 20-minute reaction. Fassunke remains a methods lead. Keul’s dissertation gives matching wild-type settings for the lab protocol, but we have yet to link individual results to the fixed-endpoint cohort and rule out repeated measurements. A DOI search found no Fassunke document in the frozen ChEMBL query. [Günther paper](https://pubmed.ncbi.nlm.nih.gov/28603991/) · [Yang paper](https://doi.org/10.1016/j.ejmech.2019.111966) · [Keul dissertation, Table 4-9 and §4.6.2](https://eldorado.tu-dortmund.de/bitstream/2003/39178/1/20190901_Dissertation_Keul.pdf)

## Independent assay check · 8 November 2026

Keep wild-type EGFR as the working target. Yang and Zhao provide independent measurements with different assay settings. The matched osimertinib values are 2.0 nM in our reference, 33.7 nM in Yang, and 9.6 nM in Zhao. Mobocertinib shifts from 0.025 nM in the reference to 4.4 nM in Zhao. In a separate mobility shift study, Melis et al. measured four compounds under two ATP conditions. Their IC50 ratios ranged from 8.5-fold to 121-fold. The evidence supports keeping the protocol groups separate. [Protocol comparison and sources](../reports/egfr-protocol-comparison.md)

Yang's six other compounds are candidates for a later stress test under a different protocol. The approved exploratory benchmark uses the 48 reference analogues and reserves the six reference controls for assay checks. [Plan 01 decision log](plans/plan-01-scope-audit.html#decisions)

## Exploratory baseline · 8 November 2026

The training median had a pooled MAE of 1.400 pIC50 across the three series holdouts. The Morgan fingerprint nearest neighbor had a pooled MAE of 1.801 and improved on the median only for reversible aminopyrimidines. The median of the 48 nearest-neighbor similarities was 0.226 on the Tanimoto scale. Each series is tied to one paper, so this run combines series and publication effects within one research group. [Benchmark report](../reports/egfr-baseline.md) · [Per-compound predictions](../reports/egfr-baseline-predictions.csv)

### Publication and error review

Publication data supported 46 of the 48 analogue records after resolving structure discrepancies in two supplements. Two Engel wild-type potency values still differ between ChEMBL and the authors’ CSV. Three Grabe IC50 values also fall below half the reported nominal enzyme concentration. Holding all five rows from training and test left pooled MAEs of 1.146 for the median and 1.503 for the nearest neighbor. The original run remains a dated exploratory result. [Benchmark review](../reports/egfr-baseline-review.md)

### Fourth-series holdout · 12 November 2026

The source-reviewed cohort trains on 43 analogues with publication compound numbers and source locations. The two Engel discrepancies remain held, and three low Grabe values remain available for sensitivity analysis. On the do Amaral quinoxalines, the training median scored 0.905 pIC50 MAE across six exact values and the nearest neighbor scored 1.988. Both contradicted all seven `>10,000 nM` bounds. The authors used matching wild-type assay settings and share investigators with the reference group. [Holdout report](../reports/egfr-quinoxaline-holdout.md) · [Publication review](../data/egfr-cohort/publication-review.csv) · [Do Amaral et al., Table 1 and methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC6327040/)

### Measured failures · 13 November 2026

The audit had been discarding censored measurements, so the cohort contained no compound that failed. Plan 03 kept them. Of the 245 reviewed rows, 38 report a limit; seven passed every other check, and the source review traced six to their papers' tables. Five are failures that now train, one is a failure ChEMBL records but Engel's supplementary table does not list, and one is a result below the assay's floor that is recorded but never trained on. The training cohort went from 43 exact values to 43 plus five failures. No query was re-run and no new paper was read. [Cohort comparison](../reports/egfr-censored-cohort.md) · [Coverage report](../reports/egfr-coverage.md)

A label now carries its relation everywhere, and a limit never enters a mean: against a bound a prediction can only agree or contradict. That exposed a difference between the two baselines that no earlier run could show. The training median averages exact values only, so five limits leave it exactly where it was, and one number can never express a failure. The nearest neighbor copies its closest analogue, so it gained the vocabulary immediately.

It then over-used it. On the already-used quinoxaline series, twelve of thirteen compounds now have a measured failure as their nearest analogue, so the rule calls almost the whole series inactive: all seven bound contradictions become agreements, and five of the six measurable compounds are wrongly called inactive, including one at 25 nM. Inside the training cohort, where every compound has a relative at about 0.83 Tanimoto, the same five failures are nearest for only 2 of 43. The quinoxalines sit near 0.2 from anything either way, and at that distance the ranking is close to arbitrary. The coverage gate declines all thirteen regardless, so none of it reaches a shortlist. That rerun is a disclosed second look under decision D14, not a held-out result. [Disclosed second look](../reports/egfr-quinoxaline-holdout.md)

### Chemical coverage · 13 November 2026

Plan 03 ended with chemical coverage as the binding constraint. Measuring it first showed that Gate A's 0.70 threshold is a membership test rather than a grade: of 2,420 cross-series pairs in the enlarged cohort none reaches it, and no compound's closest analogue outside its own chemotype does either, while 79 of 82 clear it inside their own. Coverage is therefore a count of chemotypes, not a quantity to raise gradually. [Coverage map](../reports/egfr-coverage-map.md)

One claim from that first measurement did not survive. On the three original series the within- and cross-series similarity ranges were disjoint. With a fourth series they overlap between 0.126 and 0.468, because a published series is not always a tight chemotype: Günther's 29 compounds span 11 Murcko scaffolds. The separation was a property of three unusually tight series. The operational finding the gate depends on is unaffected.

Two assays held since 8 November only for unconfirmed ATP and substrate concentrations were settled. Both match the reference on construct, GST tag, baculovirus expression, TK substrate, 30-minute preincubation and 25-minute reaction. Neither paper's methods section is reachable, so the evidence is the laboratory's own documented protocol: Keul's dissertation, Table 4-9, records one established EGFR-WT HTRF KinEASE system at 9.5 µM ATP, 1 µM substrate, a 25-minute reaction and Carna lot 13CBS-0005K, which is the reference setting and the same lot Tomassi and Grabe used. The admitting reason code is `lab_protocol_dissertation`, distinct from `egfr_reference_protocol`, so the weaker provenance stays visible. The project owner confirmed the substitution on 13 November (decision D20); it is recorded in the assay review and reversible from one line there. [Keul dissertation, Table 4-9 and §4.6.2](https://eldorado.tu-dortmund.de/bitstream/2003/39178/1/20190901_Dissertation_Keul.pdf)

That admitted 28 trisubstituted pyridinylimidazoles as a fourth chemotype, 14 results below the assay floor, and a six-compound panel of diverse known inhibitors which is recorded but is not a chemotype. None of them carries a publication compound number, because both papers are paywalled, so all are held out of the source-reviewed training cohort. The gate and the quinoxaline holdout are therefore unchanged, and the new chemistry appears only in the exploratory benchmark. Moving it further needs the compound tables.

The benchmark gained a fourth holdout fold and both baselines improved: pooled MAE went from 1.400 to 0.949 for the training median and from 1.738 to 0.987 for the nearest neighbor. They have nearly converged, which fits what Plan 03 found about this distance range. With no analogue above 0.47 to borrow from, the nearest compound is close to a random draw from the training set, so copying it approaches predicting the centre. [Benchmark](../reports/egfr-baseline.md)

### What Ligand promises · 13 November 2026

Decision D11 is settled, and the promise is stated where it can be checked rather than in a plan: Ligand estimates potency for a compound that belongs to a chemotype it holds, measured under one assay protocol; for anything else it returns the measured analogues it does have, names the chemotypes it holds, and gives no number; and it never reports a compound as inactive.

Each clause maps to a measurement. Membership rests on 79 of 82 compounds clearing 0.70 inside their own chemotype against 0 of 82 outside it. The single protocol group rests on every admitted assay matching the reference construct, tag, ATP, substrate and timings. The refusal clause rests on the gate's decision file, where a declined compound carries its nearest analogues and a reason code but never a figure. The inactivity clause rests on there being only five measured failures, too few to tell weak from inactive, so a prediction at or below the measured range is reported as a range.

The gate now names the chemotype an answer came from, since that membership is the whole reason it allowed a number. Today it can answer for three: indazoles, pyrazolopyrimidines and reversible aminopyrimidines. The fourth is in the cohort but has no publication compound numbers, so the promise says three. [Coverage map](../reports/egfr-coverage-map.md) · [Gate report](../reports/egfr-gate.md)

### A bounded agent, and the thing it has to beat · 13 November 2026

M3 gives the shortlist three typed tools against the frozen snapshot: `validate_structures`, `score_compounds` and `lookup_evidence`. The gate runs inside the scoring tool, upstream of the agent, so a refusal arrives already decided and no wording can turn it into a number. Structures are read as SMILES, InChI or a ChEMBL identifier and salts are stripped; a compound name is a reported failure, because a structure guessed from memory would leave everything downstream correct about the wrong compound.

A fixed workflow calls the same tools in a fixed order with no model, and was written first so the tools were proven before a model was pointed at them. On three requests written in advance, each recording the correct outcome for every row, it scores 18 of 18 outcomes, preserves all 9 refusals, runs in about 2 ms and costs nothing. That is the bar.

The submitted shortlist is checked against the tool results and the run fails, with its trace kept, if a potency was never scored, a citation was never looked up, the gate's outcome was overridden, an unreadable row was dropped or given a potency, or a sentence claims inactivity without naming a compound measured as inactive. Fifteen tests drive the loop with a scripted model and assert each refusal, so the guards are exercised offline.

Writing the requests corrected the plan that proposed them. Two expected answers were wrong and the system right: a compound whose nearest analogue is itself a measured failure comes back as a range rather than a figure, because the prediction is a limit. Of the 34 cohort compounds that are not training data, five yield an estimate and one a range.

The agent has not been run. It needs an OpenRouter key in `ligand/.env`, which decision D22 leaves to the project owner, and the comparison report states the gap rather than presenting the fixed workflow's numbers as a result. [Comparison](../reports/agent-vs-fixed.md) · [Requests](../data/requests)

### The comparison, run · 13 November 2026

The agent ran against the fixed workflow on the three requests, three times each, for $0.036 of the $5 cap. Across nine runs it never got the science wrong: 54 of 54 outcomes matched the gate and all 27 refusals survived. It never invented a potency, never overrode a decline and never called a compound inactive.

The checks rejected one run of nine. The failure is always the same shape, a similarity written into a field typed for identifiers, `'CHEMBL4103121 (Tanimoto 0.8125)'` rather than the bare identifier: the compound is right and the number is right, and it is a formatting slip rather than a fabrication. It appeared in some runs and not others with the prompt and temperature unchanged, which is why each request is now run three times rather than once.

One of the first comparison's two failures was the check's fault, not the agent's. It cited a ChEMBL assay identifier that `lookup_evidence` had returned, and the check refused it because its list of citable fields omitted `assay_id`. The check now accepts every identifier a record carries, with a test for each. A guard that rejects correct work is worth fixing quickly, and it was visible only because the trace recorded what the tool had returned.

The fixed workflow answers in 3 ms for nothing and is right every time; the agent takes about 11 seconds and costs about $0.0014 a run. On these requests it added nothing the tools were not already doing, because the chemistry in input handling is deterministic and sits inside `validate_structures`. **On this task the fixed workflow wins**, which Plan 05 pre-registered as a legitimate outcome. The prompt has not been tuned to clear the remaining slip, because doing so would not change that conclusion. [Comparison](../reports/agent-vs-fixed.md)

### Can it rank, and the demonstration · 13 November 2026

Five plans measured error. M4 measured order, which is the only thing a prioritisation tool really claims. Leave-one-out over the source-reviewed cohort, keeping the 39 compounds the gate answers for: inside each chemotype the rank correlation is +0.412 for the pyrazolopyrimidines, +0.302 for the indazoles and +0.441 for the reversible aminopyrimidines. Pooled across all three it is +0.601, and that figure flatters by about a third, because part of the agreement in a pooled list comes from placing a family correctly rather than a compound. A researcher is always already inside one family, so the per-chemotype figures are the ones reported first.

They are weak to moderate: the order is informative rather than reliable. Enrichment tells the same story once the ceiling is shown beside it. Two thirds of the cohort is already potent, so at ≤100 nM no ranking can beat chance by more than 1.50× and the measured 1.50× proves little. At ≤10 nM the base rate falls to 31%, the ceiling rises to 3.25×, and the top five come in at 1.95×. [Retrospective](../reports/egfr-retrospective.md)

The demonstration is a CSV in and a ranked shortlist out, through the fixed workflow. On a deliberately messy example of 14 rows, 5 receive an estimate; the rest appear below them as ranges, refusals with their nearest analogue named, or rows that could not be read. Nothing is dropped, and the command stops rather than guessing when it cannot identify the structure column. [Shortlist](../reports/egfr-shortlist.md)

`docs/case-study.html` covers the project end to end for a reader with ten minutes, including a section on what was got wrong. A test reads its stated figures back out of the page and compares them with the data, because prose is where this project's numbers have drifted twice.
