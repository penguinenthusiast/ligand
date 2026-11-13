"""Checks for the coverage gate (Plan 02).

The gate script pins rdkit and pyyaml in its own header, so these tests skip under the plain
project environment and run with the gate's dependencies:

    uv run --offline --python 3.12 --with rdkit==2026.9.1 --with pyyaml==6.0.3 \
        python -m unittest discover -s tests
"""

import re
import sys
import unittest
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

HAS_DEPS = all(find_spec(name) for name in ("rdkit", "yaml"))
REASON = "needs rdkit and pyyaml; see this module's docstring"

GATE = {
    "gate_a": {"analogue_similarity": 0.70, "decline_reason": "no_close_analogue"},
    "gate_b": {"measured_floor_pic50": 5.0, "decline_reason": "below_measured_range"},
}


def row(similarity, relation="=", reference=7.0, median=7.4, neighbor=7.4, neighbor_censored=False):
    return {
        "similarity": similarity,
        "relation": relation,
        "reference_pic50": reference,
        # Since Plan 03 either side of a comparison may be a limit rather than a value.
        "censored": relation != "=",
        "median_pic50": median,
        "median_censored": False,
        "neighbor_pic50": neighbor,
        "neighbor_censored": neighbor_censored,
    }


@unittest.skipUnless(HAS_DEPS, REASON)
class ThresholdTests(unittest.TestCase):
    def test_candidates_below_the_evidence_are_skipped(self):
        """The bug this rule was amended for: every training pair sits high, so a low threshold
        selects all of them and reports their error as if it were evidence about that level."""
        from egfr_gate import choose_threshold, sweep

        rows = [
            {"similarity": 0.70 + 0.004 * n, "neighbor_error": 0.5, "median_error": 0.9}
            for n in range(40)
        ]
        curve = sweep(rows)
        self.assertEqual(choose_threshold(curve, support_floor=0.0)["threshold"], 0.20)
        chosen = choose_threshold(curve, support_floor=0.70)
        self.assertEqual(chosen["threshold"], 0.70)
        self.assertEqual(chosen["n_above"], 40)

    def test_no_threshold_when_error_never_meets_the_bar(self):
        from egfr_gate import choose_threshold, sweep

        rows = [
            {"similarity": 0.70 + 0.004 * n, "neighbor_error": 2.5, "median_error": 2.5}
            for n in range(40)
        ]
        self.assertIsNone(choose_threshold(sweep(rows), support_floor=0.70))

    def test_a_threshold_needs_enough_compounds_above_it(self):
        from egfr_gate import choose_threshold, sweep

        rows = [
            {"similarity": 0.88, "neighbor_error": 0.1, "median_error": 0.1} for _ in range(4)
        ]
        self.assertIsNone(choose_threshold(sweep(rows), support_floor=0.70))


@unittest.skipUnless(HAS_DEPS, REASON)
class DecisionTests(unittest.TestCase):
    def test_boundaries(self):
        from egfr_gate import decide

        self.assertEqual(decide(row(0.6999), "median", GATE)[0], "analogues_only")
        self.assertEqual(decide(row(0.70), "median", GATE)[0], "estimate")
        self.assertEqual(decide(row(0.7001), "median", GATE)[0], "estimate")

    def test_a_declined_compound_carries_a_reason_and_no_number(self):
        from egfr_gate import decide

        outcome, reason = decide(row(0.2), "neighbor", GATE)
        self.assertEqual((outcome, reason), ("analogues_only", "no_close_analogue"))

    def test_gate_b_holds_an_estimate_at_or_below_the_measured_floor(self):
        from egfr_gate import decide

        self.assertEqual(decide(row(0.9, median=5.0), "median", GATE)[0], "below_measured_range")
        self.assertEqual(decide(row(0.9, median=4.2), "median", GATE)[0], "below_measured_range")
        self.assertEqual(decide(row(0.9, median=5.01), "median", GATE)[0], "estimate")

    def test_a_null_threshold_declines_everything(self):
        """Decision D8: if the curve supports no level, Ligand gives no numeric potency."""
        from egfr_gate import decide

        flat = {**GATE, "gate_a": {**GATE["gate_a"], "analogue_similarity": None}}
        self.assertEqual(decide(row(0.99), "median", flat)[0], "analogues_only")


@unittest.skipUnless(HAS_DEPS, REASON)
class ScoringTests(unittest.TestCase):
    def test_bounds_count_as_contradictions_and_never_in_the_error(self):
        from egfr_gate import score

        rows = [
            row(0.9, "=", reference=7.0, median=7.4),  # answered, exact, error 0.4
            row(0.9, ">", reference=5.0, median=7.4),  # answered, bound, contradicted
            row(0.9, ">", reference=8.0, median=7.4),  # answered, bound, consistent
            row(0.1, ">", reference=5.0, median=7.4),  # declined, must not count
        ]
        result = score(rows, "median", GATE)
        self.assertEqual(result["answered"], 3)
        self.assertEqual(result["bounds_answered"], 2)
        self.assertEqual(result["contradictions"], 1)
        self.assertEqual(result["exact_answered"], 1)
        self.assertAlmostEqual(result["mae"], 0.4)

    def test_no_error_is_reported_when_nothing_exact_is_answered(self):
        from egfr_gate import score

        self.assertIsNone(score([row(0.1)], "median", GATE)["mae"])

    def test_degeneracy_guard_catches_both_extremes(self):
        from egfr_gate import degenerate_baselines

        scores = {
            "silent": {"answered": 0, "total": 13},
            "always": {"answered": 13, "total": 13},
            "useful": {"answered": 7, "total": 13},
        }
        self.assertEqual(degenerate_baselines(scores), ["silent", "always"])


@unittest.skipUnless(HAS_DEPS, REASON)
class FrozenFileTests(unittest.TestCase):
    def setUp(self):
        import yaml

        from egfr_gate import THRESHOLDS

        self.gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))

    def test_thresholds_were_fitted_from_the_committed_ledger(self):
        ledger = (ROOT / "reports" / "egfr-activity-ledger.csv").read_bytes()
        self.assertEqual(
            self.gate["fitted_from"]["ledger_sha256"], sha256(ledger).hexdigest()
        )

    def test_the_frozen_threshold_sits_inside_the_observed_range(self):
        """Guards the amendment: a threshold below the calibration support is unevidenced."""
        low, high = self.gate["fitted_from"]["observed_similarity_range"]
        threshold = self.gate["gate_a"]["analogue_similarity"]
        if threshold is not None:
            self.assertGreaterEqual(threshold, low)
            self.assertLessEqual(threshold, high)

    def test_the_measured_range_matches_the_training_cohort(self):
        from egfr_baseline import REPORTS
        from egfr_gate import load_training

        train = load_training((REPORTS / "egfr-activity-ledger.csv").read_bytes())
        # The range describes measured values. A limit lies below its bound, so it cannot set an
        # end of the range (Plan 03, decision D12).
        exact = [compound for compound in train if not compound.censored]
        self.assertAlmostEqual(
            self.gate["gate_b"]["measured_floor_pic50"], min(c.pic50 for c in exact)
        )
        self.assertAlmostEqual(
            self.gate["gate_b"]["measured_ceiling_pic50"], max(c.pic50 for c in exact)
        )


@unittest.skipUnless(HAS_DEPS, REASON)
class ReportTests(unittest.TestCase):
    def test_the_reports_do_not_hardcode_a_cohort_size(self):
        """Both gate reports once said 43 while the cohort held 48, which no test would catch."""
        from egfr_baseline import REPORTS
        from egfr_gate import load_training

        size = len(load_training((REPORTS / "egfr-activity-ledger.csv").read_bytes()))
        for name in ("egfr-gate.md", "egfr-gate-calibration.md"):
            text = (REPORTS / name).read_text(encoding="utf-8")
            for claimed in re.findall(r"the (\d+) (?:training|measured) analogues", text):
                self.assertEqual(int(claimed), size, f"{name} states {claimed}")


@unittest.skipUnless(HAS_DEPS, REASON)
class CalibrationTests(unittest.TestCase):
    def test_leave_one_out_is_deterministic_and_never_sees_the_hidden_compound(self):
        from egfr_baseline import REPORTS
        from egfr_gate import leave_one_out, load_training

        train = load_training((REPORTS / "egfr-activity-ledger.csv").read_bytes())
        rows = leave_one_out(train)
        # 43 exact values and the five measured failures Plan 03 added.
        self.assertEqual(len(rows), 48)
        self.assertEqual(rows, leave_one_out(train))
        for record in rows:
            self.assertNotEqual(record["parent_id"], record["neighbor_parent_id"])


if __name__ == "__main__":
    unittest.main()
