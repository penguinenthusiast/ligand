"""Checks for the workbench API (Plan 07).

Two of these are unusual and are the reason the others exist. `MatchesTheReports` re-reads the
committed coverage map with its own parser and compares every figure the endpoint serves, and
`MatchesTheShortlist` compares the screening response with `reports/egfr-shortlist.csv` row for
row. Together they fail the moment the interface and the measurements disagree, which is the one
failure this project has actually suffered: a true number, correctly computed, then retyped and
left behind when the data moved.

    uv run python -m unittest discover -s tests
"""

import csv
import json
import re
import sys
import tempfile
import unittest
from importlib.util import find_spec
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

HAS_DEPS = all(find_spec(name) for name in ("fastapi", "rdkit", "yaml"))
REASON = "needs fastapi, rdkit and pyyaml; see this module's docstring"
COVERAGE_MAP = ROOT / "reports" / "egfr-coverage-map.md"
SHORTLIST = ROOT / "reports" / "egfr-shortlist.csv"
EXAMPLE = ROOT / "data" / "screens" / "example-screen.csv"
THRESHOLDS = ROOT / "data" / "egfr-cohort" / "gate-thresholds.yaml"


def client():
    from fastapi.testclient import TestClient

    from app.api.main import app

    return TestClient(app)


def post_csv(api, text, name="screen.csv"):
    return api.post("/api/screen", files={"file": (name, text.encode("utf-8"), "text/csv")})


@unittest.skipUnless(HAS_DEPS, REASON)
class MatchesTheShortlist(unittest.TestCase):
    """The API and the command line must describe the same screen identically."""

    @classmethod
    def setUpClass(cls):
        cls.api = client()
        cls.body = post_csv(cls.api, EXAMPLE.read_text(encoding="utf-8")).json()
        with SHORTLIST.open(encoding="utf-8", newline="") as stream:
            cls.committed = list(csv.DictReader(stream))

    def test_same_rows_in_the_same_order(self):
        self.assertEqual(
            [entry["id"] for entry in self.body["entries"]],
            [row["id"] for row in self.committed],
        )

    def test_same_outcome_and_figure_for_every_row(self):
        for entry, row in zip(self.body["entries"], self.committed):
            with self.subTest(id=row["id"]):
                self.assertEqual(entry["outcome"], row["outcome"])
                if row["estimate_nm"]:
                    self.assertAlmostEqual(entry["estimate_nm"], float(row["estimate_nm"]), 6)
                if row["tanimoto"]:
                    self.assertAlmostEqual(entry["tanimoto"], float(row["tanimoto"]), 6)
                if row["rank"]:
                    self.assertEqual(entry["rank"], int(row["rank"]))

    def test_every_row_survives(self):
        self.assertEqual(self.body["rows"], len(self.committed))
        self.assertEqual(sum(self.body["counts"].values()), len(self.committed))

    def test_the_detected_columns_are_named(self):
        self.assertEqual(self.body["columns"]["structure"], "Structure (SMILES)")
        self.assertEqual(self.body["columns"]["identifier"], "Internal ID")


@unittest.skipUnless(HAS_DEPS, REASON)
class RefusalsCarryNoFigure(unittest.TestCase):
    """Only an estimate has a potency. A bound rendered as a value would be the central lie."""

    @classmethod
    def setUpClass(cls):
        cls.entries = post_csv(client(), EXAMPLE.read_text(encoding="utf-8")).json()["entries"]

    def test_no_potency_outside_an_estimate(self):
        for entry in self.entries:
            if entry["outcome"] != "estimate":
                with self.subTest(id=entry["id"]):
                    self.assertNotIn("estimate_nm", entry)
                    self.assertNotIn("rank", entry)

    def test_an_unreadable_row_claims_no_analogue(self):
        for entry in self.entries:
            if entry["outcome"] == "failed":
                with self.subTest(id=entry["id"]):
                    self.assertNotIn("nearest_analogue", entry)
                    self.assertNotIn("tanimoto", entry)
                    self.assertTrue(entry["reason"])

    def test_a_refusal_still_names_its_nearest_analogue(self):
        declined = [e for e in self.entries if e["outcome"] in
                    ("analogues_only", "below_measured_range")]
        self.assertTrue(declined)
        for entry in declined:
            with self.subTest(id=entry["id"]):
                self.assertTrue(entry["nearest_analogue"])
                self.assertIsInstance(entry["tanimoto"], float)


@unittest.skipUnless(HAS_DEPS, REASON)
class MatchesTheReports(unittest.TestCase):
    """Every coverage figure is re-read from the report here, with a parser of its own."""

    @classmethod
    def setUpClass(cls):
        cls.served = client().get("/api/coverage").json()
        cls.text = COVERAGE_MAP.read_text(encoding="utf-8")

    def _row(self, first_cell):
        for line in self.text.splitlines():
            cells = [c.strip().replace("**", "") for c in line.strip().strip("|").split("|")]
            if cells and cells[0] == first_cell:
                return cells
        self.fail(f"no row for {first_cell!r} in the coverage map")

    def test_chemotype_counts_match_the_report(self):
        for chemotype in self.served["chemotypes"]:
            cells = self._row(chemotype["name"])
            with self.subTest(chemotype=chemotype["name"]):
                self.assertEqual(chemotype["compounds"], int(cells[1]))
                self.assertEqual(chemotype["source_reviewed"], int(cells[2]))

    def test_the_split_adds_up(self):
        for chemotype in self.served["chemotypes"]:
            with self.subTest(chemotype=chemotype["name"]):
                self.assertEqual(
                    chemotype["exact"] + chemotype["censored"], chemotype["compounds"]
                )

    def test_pair_statistics_match_the_report(self):
        within, across = self._row("Within a series"), self._row("Across series")
        self.assertEqual(self.served["pairs"]["within"]["pairs"], int(within[1]))
        self.assertEqual(self.served["pairs"]["within"]["clearing"], int(within[3]))
        self.assertEqual(self.served["pairs"]["across"]["pairs"], int(across[1]))
        self.assertEqual(self.served["pairs"]["across"]["clearing"], int(across[3]))

    def test_nothing_crosses_a_chemotype(self):
        self.assertEqual(self.served["pairs"]["across"]["clearing"], 0)
        self.assertEqual(self.served["reach"]["outside"]["clearing"], 0)

    def test_reach_matches_the_report(self):
        inside = re.search(r"(\d+) of (\d+)", self._row("Inside its own chemotype")[1])
        self.assertEqual(self.served["reach"]["inside"]["clearing"], int(inside.group(1)))
        self.assertEqual(self.served["reach"]["inside"]["of"], int(inside.group(2)))

    def test_cohort_total_is_the_sum_of_its_chemotypes(self):
        self.assertEqual(
            self.served["cohort"]["compounds"],
            sum(c["compounds"] for c in self.served["chemotypes"]),
        )

    def test_the_promise_is_quoted_verbatim(self):
        quoted = " ".join(
            line.strip()[1:].strip()
            for line in self.text.splitlines()
            if line.strip().startswith(">")
        )
        self.assertEqual(self.served["promise"], quoted)
        self.assertIn("never reports a compound as inactive", self.served["promise"])

    def test_the_threshold_is_the_frozen_one(self):
        import yaml

        frozen = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
        self.assertEqual(
            self.served["threshold"]["analogue_similarity"],
            frozen["gate_a"]["analogue_similarity"],
        )
        self.assertEqual(
            self.served["threshold"]["measured_floor_pic50"],
            frozen["gate_b"]["measured_floor_pic50"],
        )

    def test_only_source_reviewed_chemotypes_are_answerable(self):
        for chemotype in self.served["chemotypes"]:
            with self.subTest(chemotype=chemotype["name"]):
                self.assertEqual(chemotype["answerable"], chemotype["source_reviewed"] > 0)


@unittest.skipUnless(HAS_DEPS, REASON)
class RefusesBadInput(unittest.TestCase):
    """Each of these must fail. A 200 with an empty list would be the wrong answer."""

    @classmethod
    def setUpClass(cls):
        cls.api = client()

    def test_no_structure_column_is_rejected_and_names_the_columns(self):
        response = post_csv(self.api, "Internal ID,Source,Notes\nA-1,in-house,something\n")
        self.assertEqual(response.status_code, 400)
        detail = response.json()["detail"]
        for column in ("Internal ID", "Source", "Notes"):
            self.assertIn(column, detail)
        self.assertIn("smiles", detail)

    def test_a_file_with_no_rows_is_rejected(self):
        response = post_csv(self.api, "Internal ID,Structure (SMILES)\n")
        self.assertEqual(response.status_code, 400)
        self.assertIn("no rows", response.json()["detail"])

    def test_an_empty_file_is_rejected(self):
        response = post_csv(self.api, "")
        self.assertEqual(response.status_code, 400)

    def test_bytes_that_are_not_text_are_rejected(self):
        response = self.api.post(
            "/api/screen", files={"file": ("x.csv", b"\xff\xfe\x00\x01", "text/csv")}
        )
        self.assertEqual(response.status_code, 400)

    def test_a_structure_column_is_enough_without_identifiers(self):
        response = post_csv(self.api, "smiles\nCCO\n")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["columns"]["identifier"], None)


@unittest.skipUnless(HAS_DEPS, REASON)
class KeepsNothing(unittest.TestCase):
    """An uploaded structure may be unpublished work. It is read and dropped."""

    def test_screening_writes_no_file(self):
        api = client()
        watched = [ROOT / "reports", ROOT / "data" / "screens", ROOT / "runs"]
        before = {d: set(d.rglob("*")) for d in watched if d.exists()}
        original = tempfile.tempdir
        with tempfile.TemporaryDirectory() as scratch:
            tempfile.tempdir = scratch
            try:
                response = post_csv(api, EXAMPLE.read_text(encoding="utf-8"))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(sorted(Path(scratch).iterdir()), [])
            finally:
                tempfile.tempdir = original
        for directory, snapshot in before.items():
            self.assertEqual(set(directory.rglob("*")), snapshot, f"{directory.name} changed")


@unittest.skipUnless(HAS_DEPS, REASON)
class TheExampleIsServed(unittest.TestCase):
    def test_the_example_is_the_committed_file(self):
        served = client().get("/api/example")
        self.assertEqual(served.status_code, 200)
        self.assertEqual(served.text, EXAMPLE.read_text(encoding="utf-8"))

    def test_the_served_example_screens_cleanly(self):
        api = client()
        text = api.get("/api/example").text
        self.assertEqual(len(list(csv.DictReader(StringIO(text)))), 14)
        self.assertEqual(post_csv(api, text).status_code, 200)


@unittest.skipUnless(HAS_DEPS, REASON)
class FixturesAreCurrent(unittest.TestCase):
    """The published copy serves frozen answers, so they must still be the API's own (D34).

    Without this the static build is the one artefact that can quietly fall behind the data,
    which is exactly the failure the rest of this file exists to prevent.
    """

    FIXTURES = ROOT / "app" / "web" / "src" / "fixtures"

    def _fixture(self, name):
        path = self.FIXTURES / f"{name}.json"
        if not path.exists():
            self.skipTest(f"{name}.json not built; run scripts/build_fixtures.py")
        return json.loads(path.read_text(encoding="utf-8"))

    def test_the_coverage_fixture_is_what_the_api_serves(self):
        self.assertEqual(self._fixture("coverage"), client().get("/api/coverage").json())

    def test_the_screen_fixture_is_what_the_api_serves(self):
        live = post_csv(client(), EXAMPLE.read_text(encoding="utf-8"), EXAMPLE.name).json()
        self.assertEqual(self._fixture("screen"), live)


if __name__ == "__main__":
    unittest.main()
