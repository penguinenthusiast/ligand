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


if __name__ == "__main__":
    unittest.main()
