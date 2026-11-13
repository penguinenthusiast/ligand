"""Checks for censored labels (Plan 03).

A limit must never be read as a value. These tests pin the comparison rule, the cohort's shape and
the places a bound could leak into an average. They need the modelling dependencies:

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
LEDGER = ROOT / "reports" / "egfr-activity-ledger.csv"


@unittest.skipUnless(HAS_DEPS, REASON)
class CompareTests(unittest.TestCase):
    """A censored quantity asserts the true pIC50 is strictly below its bound."""

    def test_two_exact_values_give_an_error(self):
        from egfr_baseline import compare

        self.assertEqual(compare(7.0, False, 6.0, False), ("error", 1.0))

    def test_a_limit_never_produces_an_error(self):
        from egfr_baseline import compare

        for predicted_censored, observed_censored in ((True, False), (False, True), (True, True)):
            with self.subTest(predicted=predicted_censored, observed=observed_censored):
                outcome, value = compare(5.0, predicted_censored, 5.0, observed_censored)
                self.assertIn(outcome, ("agrees", "contradicts"))
                self.assertIsNone(value)

    def test_an_exact_prediction_against_a_limit(self):
        from egfr_baseline import compare

        # The label says "below 5.0". A prediction under it agrees; one at or above contradicts.
        self.assertEqual(compare(4.9, False, 5.0, True)[0], "agrees")
        self.assertEqual(compare(5.0, False, 5.0, True)[0], "contradicts")
        self.assertEqual(compare(7.4, False, 5.0, True)[0], "contradicts")

    def test_a_predicted_failure_against_an_exact_value(self):
        from egfr_baseline import compare

        # Predicting "below 5.0" is right for a weak compound and wrong for a potent one.
        self.assertEqual(compare(5.0, True, 4.2, False)[0], "agrees")
        self.assertEqual(compare(5.0, True, 7.6, False)[0], "contradicts")

    def test_two_limits_agree(self):
        from egfr_baseline import compare

        self.assertEqual(compare(5.0, True, 5.0, True), ("agrees", None))


@unittest.skipUnless(HAS_DEPS, REASON)
class CohortTests(unittest.TestCase):
    def setUp(self):
        from egfr_baseline import read_compounds

        self.ledger = LEDGER.read_bytes()
        self.compounds = read_compounds(self.ledger)

    def test_the_cohort_carries_exact_values_and_failures(self):
        censored = [c for c in self.compounds if c.censored]
        # 48 analogues from the three original series, plus the fourth chemotype Plan 04 admitted.
        self.assertEqual(len(self.compounds), 82)
        self.assertEqual(len(censored), 6)
        self.assertTrue(all(c.relation == ">" for c in censored))

    def test_results_below_the_assay_floor_are_not_modelled(self):
        """A "<" row says the compound beat the assay, which is neither a value nor a failure."""
        rows = list(csv.DictReader(LEDGER.read_text(encoding="utf-8").splitlines()))
        lower = [r for r in rows if r["relation"] == "<" and r["disposition"] == "include_limit"]
        self.assertTrue(lower, "expected the snapshot to hold a recorded lower limit")
        modelled = {c.activity_id for c in self.compounds}
        for row in lower:
            self.assertNotIn(row["activity_id"], modelled)

    def test_the_training_cohort_excludes_what_the_review_could_not_verify(self):
        from egfr_gate import load_training

        train = load_training(self.ledger)
        with REVIEW.open(encoding="utf-8", newline="") as stream:
            roles = {r["activity_id"]: r["cohort_role"] for r in csv.DictReader(stream)}
        self.assertEqual(len(train), 48)
        self.assertEqual(sum(1 for c in train if c.censored), 5)
        self.assertTrue(all(roles[c.activity_id] == "training" for c in train))
        unverified = [a for a, role in roles.items() if role.endswith("_unverified")]
        self.assertNotIn(unverified[0], {c.activity_id for c in train})

    def test_every_review_row_states_a_relation_with_its_value(self):
        with REVIEW.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            with self.subTest(activity=row["activity_id"]):
                self.assertEqual(bool(row["published_relation"]), bool(row["published_ic50_nm"]))
                if row["published_relation"]:
                    self.assertIn(row["published_relation"], ("=", ">", "<"))


@unittest.skipUnless(HAS_DEPS, REASON)
class LeakTests(unittest.TestCase):
    """The failure mode worth guarding: a bound reaching a mean."""

    def test_the_training_median_ignores_limits(self):
        from egfr_baseline import predict_potency, read_compounds

        compounds = read_compounds(LEDGER.read_bytes())
        exact = [c for c in compounds if not c.censored]
        ((with_limits, _, _),) = predict_potency(compounds, [compounds[0].fingerprint])
        ((without, _, _),) = predict_potency(exact, [compounds[0].fingerprint])
        self.assertEqual(with_limits, without)

    def test_gate_b_floor_is_the_weakest_exact_value_not_a_bound(self):
        import yaml

        from egfr_baseline import read_compounds
        from egfr_gate import THRESHOLDS

        gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
        exact = [c for c in read_compounds(LEDGER.read_bytes()) if not c.censored]
        self.assertAlmostEqual(
            gate["gate_b"]["measured_floor_pic50"], min(c.pic50 for c in exact)
        )
        # A limit sits below its bound, so the floor must not be the bound itself.
        self.assertGreater(
            gate["gate_b"]["measured_floor_pic50"], gate["gate_b"]["failure_bound_pic50"]
        )

    def test_a_predicted_failure_is_reported_as_a_range_not_a_number(self):
        import yaml

        from egfr_gate import THRESHOLDS, decide

        gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
        row = {"similarity": 0.95, "neighbor_pic50": 5.0, "neighbor_censored": True}
        self.assertEqual(decide(row, "neighbor", gate)[0], "below_measured_range")
        row["neighbor_censored"] = False
        row["neighbor_pic50"] = 7.4
        self.assertEqual(decide(row, "neighbor", gate)[0], "estimate")


if __name__ == "__main__":
    unittest.main()
