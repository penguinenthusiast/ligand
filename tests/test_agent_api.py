"""Checks for the agent comparison endpoint (Plan 08).

The page is read-only and re-runs nothing, which is exactly why it needs these. A read-only page
is where a stale claim survives longest: nobody re-runs it, so nobody notices it drifted. If the
comparison is ever re-measured, these fail rather than leaving a screen describing runs that no
longer exist.

    uv run python -m unittest discover -s tests
"""

import json
import re
import subprocess
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

HAS_DEPS = all(find_spec(name) for name in ("fastapi", "rdkit", "yaml"))
REASON = "needs fastapi, rdkit and pyyaml; see this module's docstring"
REPORT = ROOT / "reports" / "agent-vs-fixed.md"
TRACES = ROOT / "runs" / "traces"
LEDGER = ROOT / "runs" / "ledger.json"


def served():
    from fastapi.testclient import TestClient

    from app.api.main import app

    return TestClient(app).get("/api/agent").json()


@unittest.skipUnless(HAS_DEPS, REASON)
class MatchesTheReport(unittest.TestCase):
    """Every figure served is the committed report's own. The API recounts nothing."""

    @classmethod
    def setUpClass(cls):
        cls.body = served()
        cls.text = REPORT.read_text(encoding="utf-8")

    def _row(self, first_cell):
        for line in self.text.splitlines():
            cells = [c.strip().replace("**", "") for c in line.strip().strip("|").split("|")]
            if cells and cells[0] == first_cell:
                return cells
        self.fail(f"no row starting {first_cell!r} in the comparison report")

    def test_the_totals_match_the_results_table(self):
        for workflow in self.body["workflows"]:
            cells = self._row(workflow["workflow"].capitalize())
            with self.subTest(workflow=workflow["workflow"]):
                self.assertEqual(workflow["runs"], int(cells[1]))
                self.assertEqual(
                    f"{workflow['outcomes']['correct']} / {workflow['outcomes']['of']}", cells[2]
                )
                self.assertEqual(
                    f"{workflow['refusals']['correct']} / {workflow['refusals']['of']}", cells[3]
                )
                self.assertEqual(workflow["median_latency"], cells[5])
                self.assertEqual(workflow["cost"], cells[6])

    def test_the_science_was_never_wrong(self):
        for workflow in self.body["workflows"]:
            with self.subTest(workflow=workflow["workflow"]):
                self.assertEqual(workflow["outcomes"]["correct"], workflow["outcomes"]["of"])
                self.assertEqual(workflow["refusals"]["correct"], workflow["refusals"]["of"])

    def test_the_verdict_is_quoted_from_the_report(self):
        self.assertIn(self.body["verdict"], self.text)
        self.assertIn("fixed workflow wins", self.body["verdict"])

    def test_the_rejected_count_matches_the_report(self):
        stated = re.search(r"checks still rejected (\d+) of (\d+) runs", self.text)
        self.assertIsNotNone(stated)
        self.assertEqual(self.body["rejected"]["runs"], int(stated.group(1)))
        self.assertEqual(self.body["rejected"]["of"], int(stated.group(2)))

    def test_both_workflows_are_present(self):
        self.assertEqual(
            sorted(w["workflow"] for w in self.body["workflows"]), ["agent", "fixed"]
        )


@unittest.skipUnless(HAS_DEPS, REASON)
class TracesMatchTheReport(unittest.TestCase):
    """The recording and the measurement must still describe the same nine runs."""

    @classmethod
    def setUpClass(cls):
        cls.body = served()

    def test_one_trace_per_agent_run(self):
        agent_rows = [r for r in self.body["runs"] if r["workflow"] == "agent"]
        self.assertEqual(len(self.body["traces"]), len(agent_rows))
        self.assertEqual(len(self.body["traces"]), len(list(TRACES.glob("*.jsonl"))))

    def test_the_requests_agree(self):
        from_rows = {r["request"] for r in self.body["runs"] if r["workflow"] == "agent"}
        from_traces = {t["request_id"] for t in self.body["traces"]}
        self.assertEqual(from_rows, from_traces)

    def test_every_trace_has_the_same_bounded_shape(self):
        for trace in self.body["traces"]:
            kinds = [e["kind"] for e in trace["events"]]
            with self.subTest(trace=trace["file"]):
                self.assertEqual(kinds[0], "run")
                self.assertEqual(kinds[-1], "submit")
                self.assertEqual(kinds.count("tool"), 3)
                self.assertEqual(kinds.count("model"), 4)

    def test_exactly_one_run_is_marked_unfaithful(self):
        failed = [t for t in self.body["traces"] if not t["faithful"]]
        self.assertEqual(len(failed), self.body["rejected"]["runs"])
        self.assertTrue(failed[0]["note"], "a failing run must carry the checker's words")

    def test_a_tool_event_keeps_its_arguments_and_result(self):
        tools = [e for e in self.body["traces"][0]["events"] if e["kind"] == "tool"]
        self.assertTrue(tools)
        for event in tools:
            with self.subTest(tool=event["name"]):
                self.assertTrue(event["arguments"].strip())
                self.assertTrue(event["result"].strip())


@unittest.skipUnless(HAS_DEPS, REASON)
class TheSlipIsStillThere(unittest.TestCase):
    """The screen points at one specific field. If the traces change, say so loudly."""

    @classmethod
    def setUpClass(cls):
        cls.slip = served()["slip"]

    def test_the_failing_field_still_carries_a_similarity(self):
        self.assertIsNotNone(self.slip, "no failing run to show")
        self.assertEqual(len(self.slip["failing_value"]), 1)
        self.assertRegex(self.slip["failing_value"][0], r"\(Tanimoto [\d.]+\)")

    def test_the_passing_field_is_a_bare_identifier(self):
        self.assertEqual(len(self.slip["passing_value"]), 1)
        self.assertNotIn("(", self.slip["passing_value"][0])

    def test_both_name_the_same_compound(self):
        """The point of the section: the compound is right, the field is wrong."""
        self.assertTrue(self.slip["failing_value"][0].startswith(self.slip["passing_value"][0]))

    def test_the_two_runs_are_the_same_request(self):
        self.assertNotEqual(self.slip["failing_file"], self.slip["passing_file"])
        for name in (self.slip["failing_file"], self.slip["passing_file"]):
            with self.subTest(file=name):
                self.assertTrue((TRACES / name).exists())


@unittest.skipUnless(HAS_DEPS, REASON)
class CostsNothingToShow(unittest.TestCase):
    def test_the_spend_matches_the_ledger_and_is_under_the_cap(self):
        body = served()
        ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
        self.assertAlmostEqual(body["spend"]["usd"], ledger["spent_usd"], 9)
        self.assertEqual(body["spend"]["calls"], ledger["calls"])
        self.assertLess(body["spend"]["usd"], body["spend"]["cap_usd"])

    def test_the_api_cannot_reach_a_model_client(self):
        """Serving this page must not make it possible to start spending money by accident."""
        probe = (
            "import sys; import app.api.main;"
            "print(any(m == 'openai' or m.endswith('agent.client') for m in sys.modules))"
        )
        result = subprocess.run(
            [sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True, timeout=180
        )
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertEqual(result.stdout.strip().splitlines()[-1], "False")


if __name__ == "__main__":
    unittest.main()
