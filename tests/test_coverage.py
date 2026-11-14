"""Checks for chemical coverage (Plan 04).

Two invariants matter here. A compound admitted on laboratory-protocol evidence must never reach
the source-reviewed training cohort, and the gate's threshold must stay outside the range that
cross-series pairs can reach, since that is what makes it a membership test rather than a grade.

    uv run --offline --python 3.12 --with rdkit==2026.9.1 --with pyyaml==6.0.3 \
        python -m unittest discover -s tests
"""

import csv
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

HAS_DEPS = all(find_spec(name) for name in ("rdkit", "yaml"))
REASON = "needs rdkit and pyyaml; see this module's docstring"
REVIEW = ROOT / "data" / "egfr-cohort" / "publication-review.csv"
ASSAYS = ROOT / "data" / "egfr-coverage" / "assay-review.csv"
LEDGER = ROOT / "reports" / "egfr-activity-ledger.csv"


def review_rows():
    with REVIEW.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


@unittest.skipUnless(HAS_DEPS, REASON)
class ProvenanceTests(unittest.TestCase):
    def test_chembl_only_rows_never_train(self):
        """The invariant behind admitting an assay on its laboratory's protocol."""
        for row in review_rows():
            if row["source_location"] == "ChEMBL activity":
                self.assertNotEqual(row["cohort_role"], "training", row["activity_id"])

    def test_a_publication_source_names_its_compound(self):
        for row in review_rows():
            if row["source_location"] != "ChEMBL activity":
                self.assertTrue(row["publication_compound"], row["activity_id"])

    def test_weaker_protocol_evidence_keeps_its_own_reason_code(self):
        with ASSAYS.open(encoding="utf-8", newline="") as stream:
            assays = {r["assay_id"]: r for r in csv.DictReader(stream)}
        admitted = [r for r in assays.values() if r["disposition"] == "include"]
        reasons = {r["reason"] for r in admitted}
        self.assertIn("lab_protocol_dissertation", reasons)
        self.assertIn("egfr_reference_protocol", reasons)
        # The two must stay distinguishable: the dissertation documents the laboratory's protocol,
        # not the admitting paper's own methods section.
        for row in admitted:
            self.assertIn(row["reason"], ("egfr_reference_protocol", "lab_protocol_dissertation"))

    def test_the_training_cohort_is_unchanged_by_the_new_assays(self):
        from egfr_gate import load_training

        train = load_training(LEDGER.read_bytes())
        self.assertEqual(len(train), 48)
        self.assertEqual({c.series for c in train}, {
            "Indazole analogues",
            "Pyrazolopyrimidine analogues",
            "Reversible aminopyrimidine analogues",
        })


@unittest.skipUnless(HAS_DEPS, REASON)
class MembershipTests(unittest.TestCase):
    def setUp(self):
        from egfr_baseline import read_compounds

        self.compounds = read_compounds(LEDGER.read_bytes())

    def test_the_cohort_holds_four_chemotypes(self):
        self.assertEqual(len({c.series for c in self.compounds}), 4)
        self.assertIn("Pyridinylimidazole analogues", {c.series for c in self.compounds})

    def test_a_panel_is_not_a_chemotype(self):
        """A diverse screen must not become a holdout fold just by sharing an assay."""
        from egfr_baseline import NON_SERIES, SERIES_COUNTS

        self.assertIn("Covalent screening panel", NON_SERIES)
        self.assertNotIn("Covalent screening panel", SERIES_COUNTS)
        self.assertFalse(set(NON_SERIES) & set(SERIES_COUNTS))

    def test_no_cross_series_pair_reaches_the_threshold(self):
        import yaml
        from rdkit import DataStructs

        from egfr_gate import THRESHOLDS

        threshold = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))["gate_a"][
            "analogue_similarity"
        ]
        worst = 0.0
        for i, a in enumerate(self.compounds):
            for b in self.compounds[i + 1 :]:
                if a.series != b.series:
                    worst = max(
                        worst, DataStructs.TanimotoSimilarity(a.fingerprint, b.fingerprint)
                    )
        self.assertLess(worst, threshold)


@unittest.skipUnless(HAS_DEPS, REASON)
class ReadmeTests(unittest.TestCase):
    """The README is the live entry point, not a dated record, so its figures must stay true.

    They had drifted twice before this test existed: a cohort that grew from 48 to 82 and a
    training set that grew from 43 to 48 left stale numbers in prose that nothing checked.
    """

    def test_the_readme_states_the_real_cohort_sizes(self):
        import re

        from egfr_baseline import read_compounds
        from egfr_gate import load_training

        ledger = LEDGER.read_bytes()
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        claimed = re.search(r"cohort now holds (\d+) analogues", text)
        self.assertIsNotNone(claimed, "the README should state the cohort size")
        self.assertEqual(int(claimed.group(1)), len(read_compounds(ledger)))
        training = re.search(r"the (\d+) source-reviewed training analogues", text)
        self.assertIsNotNone(training, "the README should state the training cohort size")
        self.assertEqual(int(training.group(1)), len(load_training(ledger)))

    def test_the_readme_states_the_real_test_count(self):
        """Counting the suite in prose invites the same drift as counting the cohort did."""
        import re

        written = sum(
            len(re.findall(r"\n    def test_", path.read_text(encoding="utf-8")))
            for path in sorted((ROOT / "tests").glob("test_*.py"))
        )
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        claimed = re.search(r"runs all (\d+) Python tests", text)
        self.assertIsNotNone(claimed, "the README should state how many tests there are")
        self.assertEqual(int(claimed.group(1)), written)


@unittest.skipUnless(HAS_DEPS, REASON)
class PromiseTests(unittest.TestCase):
    """Decision D11, clause by clause. Each one is pinned to the artefact that holds it up."""

    def setUp(self):
        with (ROOT / "reports" / "egfr-gate-decisions.csv").open(encoding="utf-8") as stream:
            self.decisions = list(csv.DictReader(stream))
        self.coverage = (ROOT / "reports" / "egfr-coverage-map.md").read_text(encoding="utf-8")

    def test_an_answer_names_the_chemotype_it_came_from(self):
        for row in self.decisions:
            answered = "estimate" in (row["median_outcome"], row["neighbor_outcome"])
            self.assertEqual(bool(row["matched_chemotype"]), answered, row["publication_compound"])

    def test_the_naming_rule_itself(self):
        """The decisions file currently declines everything, so test the rule directly too."""
        import yaml

        from egfr_gate import THRESHOLDS, matched_chemotype

        gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
        above = {"similarity": 0.95, "neighbor_chemotype": "Indazole analogues"}
        below = {"similarity": 0.20, "neighbor_chemotype": "Indazole analogues"}
        self.assertEqual(matched_chemotype(above, gate), "Indazole analogues")
        self.assertEqual(matched_chemotype(below, gate), "")
        flat = {**gate, "gate_a": {**gate["gate_a"], "analogue_similarity": None}}
        self.assertEqual(matched_chemotype(above, flat), "")

    def test_a_refusal_carries_analogues_and_no_number(self):
        for row in self.decisions:
            for baseline in ("median", "neighbor"):
                if row[f"{baseline}_outcome"] != "estimate":
                    self.assertEqual(row[f"{baseline}_prediction_nm"], "")
                    self.assertTrue(row[f"{baseline}_reason"])
                    self.assertTrue(row["neighbor_parent_id"])

    def test_the_promise_is_published_where_it_is_checked(self):
        for text in (self.coverage, (ROOT / "README.md").read_text(encoding="utf-8")):
            self.assertIn("never reports a compound as inactive", text)
        self.assertIn("What Ligand promises", self.coverage)

    def test_the_cohort_is_a_single_protocol_group(self):
        """The promise says "under one assay protocol", so a second one must not appear quietly."""
        with ASSAYS.open(encoding="utf-8", newline="") as stream:
            admitted = [r for r in csv.DictReader(stream) if r["disposition"] == "include"]
        self.assertTrue(admitted)
        # Both admitting codes describe the same settings; they differ only in how we learned them.
        self.assertTrue(
            {r["reason"] for r in admitted}
            <= {"egfr_reference_protocol", "lab_protocol_dissertation"}
        )


if __name__ == "__main__":
    unittest.main()
