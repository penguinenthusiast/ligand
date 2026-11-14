"""Checks for the screening command, the ranking statistics and the case study (Plan 06).

The last class is the unusual one. The case study is the most-read and least-rerun document in the
project, and prose is where figures have drifted twice already, so its numbers are read back out of
the page and compared with the data rather than trusted.

    uv run --offline --python 3.12 --with rdkit==2026.9.1 --with pyyaml==6.0.3 \
        python -m unittest discover -s tests
"""

import csv
import re
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

HAS_DEPS = all(find_spec(name) for name in ("rdkit", "yaml"))
REASON = "needs rdkit and pyyaml; see this module's docstring"
CASE_STUDY = ROOT / "docs" / "case-study.html"
SHORTLIST = ROOT / "reports" / "egfr-shortlist.csv"
SCREEN = ROOT / "data" / "screens" / "example-screen.csv"


@unittest.skipUnless(HAS_DEPS, REASON)
class StatisticsTests(unittest.TestCase):
    def test_spearman_on_known_orderings(self):
        from egfr_retrospective import spearman

        self.assertAlmostEqual(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)
        # Ranking is about order, not distance: a wild outlier must not change a perfect order.
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [10, 20, 30, 4000]), 1.0)

    def test_spearman_averages_ties(self):
        from egfr_retrospective import spearman

        self.assertAlmostEqual(spearman([1, 1, 2, 2], [1, 1, 2, 2]), 1.0)

    def test_enrichment_is_reported_against_its_ceiling(self):
        from egfr_retrospective import enrichment

        # Four compounds, two active. A perfect top-2 is 2x, which is exactly the ceiling.
        rows = [
            {"observed_pic50": p, "neighbor_pic50": q}
            for p, q in ((9.0, 9.0), (8.5, 8.5), (5.0, 5.0), (4.0, 4.0))
        ]
        value, ceiling, hits = enrichment(rows, cut=8.0, top=2)
        self.assertAlmostEqual(ceiling, 2.0)
        self.assertAlmostEqual(value, 2.0)
        self.assertEqual(hits, 2)
        # Ordering them backwards must lose the enrichment entirely.
        for row in rows:
            row["neighbor_pic50"] = -row["observed_pic50"]
        self.assertAlmostEqual(enrichment(rows, cut=8.0, top=2)[0], 0.0)


@unittest.skipUnless(HAS_DEPS, REASON)
class ColumnTests(unittest.TestCase):
    def _write(self, text: str) -> Path:
        folder = Path(self.enterContext(TemporaryDirectory()))
        path = folder / "screen.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def test_a_hinted_header_is_used(self):
        from egfr_screen import read_screen

        path = self._write("Internal ID,Structure (SMILES)\nA-1,CCO\n")
        rows, structure, identifier = read_screen(path)
        self.assertEqual(structure, "Structure (SMILES)")
        self.assertEqual(identifier, "Internal ID")
        self.assertEqual(rows[0], {"id": "A-1", "text": "CCO"})

    def test_values_are_used_when_no_header_hints(self):
        from egfr_screen import read_screen

        path = self._write("alpha,beta\nnot a structure,CCO\nalso not,c1ccccc1\n")
        _rows, structure, _identifier = read_screen(path)
        self.assertEqual(structure, "beta")

    def test_it_stops_rather_than_guessing(self):
        from egfr_screen import ColumnError, read_screen

        path = self._write("alpha,beta\nhello,world\nmore,prose\n")
        with self.assertRaises(ColumnError) as caught:
            read_screen(path)
        # The message has to name what it did find, or the user cannot act on it.
        self.assertIn("alpha", str(caught.exception))
        self.assertIn("beta", str(caught.exception))

    def test_duplicate_labels_are_kept_distinct(self):
        from egfr_screen import read_screen

        path = self._write("id,smiles\nA,CCO\nA,c1ccccc1\n")
        rows, _structure, _identifier = read_screen(path)
        self.assertEqual(len({row["id"] for row in rows}), 2)


@unittest.skipUnless(HAS_DEPS, REASON)
class ShortlistTests(unittest.TestCase):
    def setUp(self):
        with SHORTLIST.open(encoding="utf-8", newline="") as stream:
            self.rows = list(csv.DictReader(stream))
        with SCREEN.open(encoding="utf-8-sig", newline="") as stream:
            self.screened = list(csv.DictReader(stream))

    def test_no_input_row_is_dropped(self):
        self.assertEqual(len(self.rows), len(self.screened))

    def test_the_order_is_estimates_then_refusals_then_failures(self):
        from egfr_screen import ORDER

        ranks = [ORDER[row["outcome"]] for row in self.rows]
        self.assertEqual(ranks, sorted(ranks))

    def test_estimates_are_ordered_most_potent_first(self):
        values = [float(r["estimate_nm"]) for r in self.rows if r["outcome"] == "estimate"]
        self.assertEqual(values, sorted(values))

    def test_only_an_estimate_carries_a_potency(self):
        for row in self.rows:
            if row["outcome"] != "estimate":
                self.assertEqual(row["estimate_nm"], "", row["id"])
                self.assertEqual(row["chemotype"], "", row["id"])

    def test_a_declined_compound_still_names_its_nearest_analogue(self):
        declined = [r for r in self.rows if r["outcome"] in ("analogues_only", "below_measured_range")]
        self.assertTrue(declined)
        for row in declined:
            self.assertTrue(row["nearest_analogue"], row["id"])
            self.assertTrue(row["reason"], row["id"])


@unittest.skipUnless(HAS_DEPS, REASON)
class CaseStudyTests(unittest.TestCase):
    """The case study states figures in prose. Prose is where this project's numbers have drifted."""

    def setUp(self):
        self.text = CASE_STUDY.read_text(encoding="utf-8")
        self.retrospective = (ROOT / "reports" / "egfr-retrospective.md").read_text(encoding="utf-8")

    def _claim(self, pattern: str) -> str:
        found = re.search(pattern, self.text)
        self.assertIsNotNone(found, f"the case study no longer states: {pattern}")
        return found.group(1)

    def test_the_cohort_sizes_match_the_data(self):
        from egfr_baseline import REPORTS, read_compounds
        from egfr_gate import load_training

        ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
        self.assertEqual(
            int(self._claim(r"<td class=\"num\">(\d+)</td><td>analogues across four chemotypes")),
            len(read_compounds(ledger)),
        )
        self.assertEqual(
            int(self._claim(r"<td class=\"num\">(\d+)</td><td>traced to a published compound table")),
            len(load_training(ledger)),
        )

    def test_the_per_chemotype_rankings_match_the_report(self):
        for chemotype in ("Pyrazolopyrimidines", "Indazoles", "Reversible aminopyrimidines"):
            stated = self._claim(
                rf"{chemotype}</td><td class=\"num\">\d+</td><td class=\"num\">([+-][\d.]+)</td>"
            )
            key = chemotype.rstrip("s").replace("Pyrazolopyrimidine", "Pyrazolopyrimidine")
            row = re.search(rf"\| {key} \| \d+ \| ([+-][\d.]+) \|", self.retrospective)
            self.assertIsNotNone(row, f"{chemotype} missing from the retrospective report")
            self.assertEqual(stated, row.group(1), chemotype)

    def test_the_gate_threshold_matches_the_frozen_file(self):
        import yaml

        from egfr_gate import THRESHOLDS

        gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
        stated = float(self._claim(r"Clearing the ([\d.]+) threshold"))
        self.assertAlmostEqual(stated, gate["gate_a"]["analogue_similarity"])

    def test_it_states_that_nothing_crosses_the_threshold(self):
        from egfr_baseline import REPORTS

        pairs = (REPORTS / "egfr-similarity-pairs.csv").read_text(encoding="utf-8").splitlines()
        with (REPORTS / "egfr-similarity-pairs.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        cross = [r for r in rows if r["same_series"] == "false"]
        self.assertEqual(len(pairs) - 1, len(rows))
        stated = int(self._claim(r"Across chemotypes</td><td class=\"num\">([\d,]+)</td>").replace(",", ""))
        self.assertEqual(stated, len(cross))
        # and the claim that none of them clears it must still hold
        import yaml

        from egfr_gate import THRESHOLDS

        threshold = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))["gate_a"][
            "analogue_similarity"
        ]
        self.assertEqual(sum(1 for r in cross if float(r["tanimoto"]) >= threshold), 0)

    def test_the_stated_test_counts_match_the_suites(self):
        """A count in prose is exactly the kind of figure that goes stale here."""
        python = sum(
            len(re.findall(r"\n    def test_", path.read_text(encoding="utf-8")))
            for path in sorted((ROOT / "tests").glob("test_*.py"))
        )
        self.assertEqual(int(self._claim(r"<b>(\d+)</b> Python tests")), python)

        web = sorted((ROOT / "app" / "web" / "src").rglob("*.test.tsx"))
        if not web:
            self.skipTest("the interface tests are not installed")
        cases = sum(len(re.findall(r"\n  it\(", path.read_text(encoding="utf-8"))) for path in web)
        self.assertEqual(int(self._claim(r"<b>(\d+)</b> interface tests")), cases)

    def test_it_states_the_workbench_rule(self):
        """The architectural claim is the point of the section; it must survive edits."""
        self.assertIn("No chemistry in the API", self.text)
        self.assertIn('id="workbench"', self.text)

    def test_the_promise_is_restated(self):
        self.assertIn("never reports a compound as inactive", self.text)


if __name__ == "__main__":
    unittest.main()
