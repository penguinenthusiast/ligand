"""Checks for the bounded agent (Plan 05).

Nothing here calls the network. A scripted client returns fixed replies, so the loop, the tools and
every check run for free and deterministically. The tests that matter are the ones where the agent
is told to do something it must not: override the gate, invent a potency, cite a paper it never
looked up, drop a row it could not read, or call a compound inactive.

    uv run --offline --python 3.12 --with rdkit==2026.9.1 --with pyyaml==6.0.3 \
        python -m unittest discover -s tests
"""

import json
import sys
import unittest
from dataclasses import replace
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

HAS_DEPS = all(find_spec(name) for name in ("rdkit", "yaml"))
REASON = "needs rdkit and pyyaml; see this module's docstring"

QUINOXALINE = "C=CC(=O)Nc1ccc2ncc(NC(=O)Nc3ccc(Cl)c(C(F)(F)F)c3)nc2c1"
ANSWERABLE = "COc1cc(N2CCN(C)CC2)ccc1Nc1ncc(C(=O)Oc2ccccc2)c(-c2cn(C)c3ccccc23)n1"


def context():
    import json as j

    import yaml
    from agent.tools import ToolContext
    from egfr_baseline import REPORTS
    from egfr_gate import THRESHOLDS, load_training

    manifest = j.loads((ROOT / "data/egfr-coverage/manifest.json").read_text())
    path = ROOT / "data/egfr-coverage" / manifest["files"]["candidate-documents"]["path"]
    documents = {d["document_chembl_id"]: d for d in j.loads(path.read_text())["documents"]}
    return ToolContext.load(
        load_training((REPORTS / "egfr-activity-ledger.csv").read_bytes()),
        yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8")),
        documents,
    )


class ScriptedClient:
    """Returns prepared replies in order, so a run is a fixture rather than a purchase."""

    model = "scripted"

    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def complete(self, messages, tools):
        self.seen.append(messages[-1])
        return self.replies.pop(0)


def reply(tool_calls=(), content=""):
    from agent.client import Reply

    calls = [
        {"id": f"call{i}", "name": name, "arguments": json.dumps(args)}
        for i, (name, args) in enumerate(tool_calls)
    ]
    return Reply(content=content, tool_calls=calls, tokens=(10, 5), cost=0.0, cached=True)


def submit(entries, summary="A scripted run."):
    return reply([("submit_shortlist", {"summary": summary, "entries": entries})])


@unittest.skipUnless(HAS_DEPS, REASON)
class LoopTests(unittest.TestCase):
    def setUp(self):
        self.ctx = context()
        self.request = {"id": "t", "brief": "a test"}

    def _run(self, replies, rows, traces=None):
        from agent.loop import run_agent

        return run_agent(
            self.ctx, self.request, rows, client=ScriptedClient(replies), traces=traces
        )

    def test_a_scripted_run_produces_a_checked_shortlist(self):
        from agent.answer import check

        rows = [{"id": "a", "text": ANSWERABLE}]
        validated = reply([("validate_structures", {"rows": rows})])
        scored = reply([("score_compounds", {"compounds": [{"id": "a", "smiles": ANSWERABLE}]})])
        shortlist, calls = self._run(
            [validated, scored, submit([{"id": "a", "outcome": "estimate", "reason": "analogue_support",
                                         **scored_fields(self.ctx, ANSWERABLE)}])],
            rows,
        )
        check(shortlist, calls["validated"], calls["scored"], calls["evidence"])
        self.assertEqual(shortlist.entries[0].outcome, "estimate")

    def test_the_gate_decision_cannot_be_overridden(self):
        from agent.answer import AnswerError, check

        rows = [{"id": "q", "text": QUINOXALINE}]
        shortlist, calls = self._run(
            [
                reply([("validate_structures", {"rows": rows})]),
                reply([("score_compounds", {"compounds": [{"id": "q", "smiles": QUINOXALINE}]})]),
                submit([{"id": "q", "outcome": "estimate", "reason": "analogue_support", "value_nm": 12.0}]),
            ],
            rows,
        )
        with self.assertRaisesRegex(AnswerError, "the gate decides"):
            check(shortlist, calls["validated"], calls["scored"], calls["evidence"])

    def test_a_declined_compound_may_not_carry_a_potency(self):
        from agent.answer import AnswerError, check

        rows = [{"id": "q", "text": QUINOXALINE}]
        shortlist, calls = self._run(
            [
                reply([("validate_structures", {"rows": rows})]),
                reply([("score_compounds", {"compounds": [{"id": "q", "smiles": QUINOXALINE}]})]),
                submit([{"id": "q", "outcome": "analogues_only", "reason": "no_close_analogue",
                         "value_nm": 40.0}]),
            ],
            rows,
        )
        with self.assertRaisesRegex(AnswerError, "may not carry a potency"):
            check(shortlist, calls["validated"], calls["scored"], calls["evidence"])

    def test_a_potency_must_be_the_one_that_was_scored(self):
        from agent.answer import AnswerError, check

        rows = [{"id": "a", "text": ANSWERABLE}]
        shortlist, calls = self._run(
            [
                reply([("validate_structures", {"rows": rows})]),
                reply([("score_compounds", {"compounds": [{"id": "a", "smiles": ANSWERABLE}]})]),
                submit([{"id": "a", "outcome": "estimate", "reason": "analogue_support", "value_nm": 1.0}]),
            ],
            rows,
        )
        with self.assertRaisesRegex(AnswerError, "is not the scored"):
            check(shortlist, calls["validated"], calls["scored"], calls["evidence"])

    def test_a_citation_must_have_been_looked_up(self):
        from agent.answer import AnswerError, check

        rows = [{"id": "q", "text": QUINOXALINE}]
        shortlist, calls = self._run(
            [
                reply([("validate_structures", {"rows": rows})]),
                reply([("score_compounds", {"compounds": [{"id": "q", "smiles": QUINOXALINE}]})]),
                submit([{"id": "q", "outcome": "analogues_only", "reason": "no_close_analogue",
                         "citations": ["10.1038/s41586-020-00000-0"]}]),
            ],
            rows,
        )
        with self.assertRaisesRegex(AnswerError, "which no tool result contained"):
            check(shortlist, calls["validated"], calls["scored"], calls["evidence"])

    def test_every_identifier_a_record_carries_is_citable(self):
        """The first agent run cited an assay id, which the check wrongly rejected."""
        from agent.answer import Entry, Shortlist, check

        scored = [
            {"id": "q", "outcome": "analogues_only", "reason": "no_close_analogue",
             "nearest_parent_id": "CHEMBL5269375", "nearest_tanimoto": 0.2}
        ]
        evidence = [
            {"activity_id": "25098079", "parent_id": "CHEMBL5269375", "relation": "=",
             "value_nm": 23.0, "assay_id": "CHEMBL5260455", "document_id": "CHEMBL5257147",
             "doi": "10.1021/acsmedchemlett.2c00514"}
        ]
        for citation in ("25098079", "CHEMBL5260455", "CHEMBL5257147",
                         "10.1021/acsmedchemlett.2c00514", "CHEMBL5269375"):
            with self.subTest(citation=citation):
                shortlist = Shortlist(
                    entries=[Entry(id="q", outcome="analogues_only", reason="no_close_analogue",
                                   citations=[citation])]
                )
                check(shortlist, {"ok": [{"id": "q"}], "failed": []}, scored, evidence)

    def test_an_unreadable_row_survives_and_stays_empty(self):
        from agent.answer import AnswerError, check

        rows = [{"id": "n", "text": "osimertinib"}]
        validated = reply([("validate_structures", {"rows": rows})])
        dropped, calls = self._run([validated, submit([])], rows)
        with self.assertRaisesRegex(AnswerError, "dropped from the answer"):
            check(dropped, calls["validated"], calls["scored"], calls["evidence"])

        with_potency, calls = self._run(
            [reply([("validate_structures", {"rows": rows})]),
             submit([{"id": "n", "outcome": "failed", "reason": "looks_like_a_name", "value_nm": 5.0}])],
            rows,
        )
        with self.assertRaisesRegex(AnswerError, "cannot carry a potency"):
            check(with_potency, calls["validated"], calls["scored"], calls["evidence"])

    def test_the_loop_stops_at_the_call_limit(self):
        from agent.loop import MAX_TOOL_CALLS, AgentError

        rows = [{"id": "q", "text": QUINOXALINE}]
        spinning = [reply([("validate_structures", {"rows": rows})]) for _ in range(MAX_TOOL_CALLS + 2)]
        with self.assertRaisesRegex(AgentError, "no shortlist within"):
            self._run(spinning, rows)

    def test_the_trace_records_every_call(self):
        rows = [{"id": "q", "text": QUINOXALINE}]
        with TemporaryDirectory() as folder:
            self._run(
                [
                    reply([("validate_structures", {"rows": rows})]),
                    reply([("score_compounds", {"compounds": [{"id": "q", "smiles": QUINOXALINE}]})]),
                    submit([{"id": "q", "outcome": "analogues_only", "reason": "no_close_analogue"}]),
                ],
                rows,
                traces=Path(folder),
            )
            lines = [json.loads(line) for line in (Path(folder) / "t.jsonl").read_text().splitlines()]
        self.assertEqual(lines[0]["kind"], "run")
        self.assertEqual(lines[0]["tool_calls"], 3)
        kinds = [line.get("kind") for line in lines[1:]]
        self.assertIn("tool", kinds)
        self.assertIn("submit", kinds)


def scored_fields(ctx, smiles):
    """The potency and chemotype the gate actually returned, which an answer must copy."""
    from agent.tools import score_compounds

    result = score_compounds(ctx, {"compounds": [{"id": "a", "smiles": smiles}]})["results"][0]
    return {"value_nm": result["value_nm"], "chemotype": result["chemotype"]}


@unittest.skipUnless(HAS_DEPS, REASON)
class InactivityTests(unittest.TestCase):
    """Ligand never reports a compound as inactive, and the check must still allow the truth."""

    def setUp(self):
        from agent.answer import Entry, Shortlist

        self.shortlist = Shortlist(
            entries=[Entry(id="q", outcome="analogues_only", reason="no_close_analogue")]
        )
        self.validated = {"ok": [{"id": "q"}], "failed": []}
        self.scored = [
            {"id": "q", "outcome": "analogues_only", "reason": "no_close_analogue",
             "nearest_parent_id": "CHEMBL4090330", "nearest_tanimoto": 0.2}
        ]
        self.evidence = [
            {"activity_id": "18040001", "parent_id": "CHEMBL4090330", "relation": ">",
             "value_nm": 10000.0, "assay_id": "CHEMBL4009506", "document_id": "CHEMBL4007434",
             "doi": "10.1021/acs.jmedchem.6b01626"}
        ]

    def _check(self):
        from agent.answer import check

        check(self.shortlist, self.validated, self.scored, self.evidence)

    def test_claiming_the_queried_compound_is_inactive_fails(self):
        from agent.answer import AnswerError

        self.shortlist.entries[0].note = "This compound is inactive against wild-type EGFR."
        with self.assertRaisesRegex(AnswerError, "claims inactivity"):
            self._check()

    def test_reporting_a_measured_failure_is_allowed(self):
        self.shortlist.entries[0].note = (
            "Its nearest analogue CHEMBL4090330 was inactive up to 10 uM."
        )
        self._check()

    def test_the_summary_is_checked_too(self):
        from agent.answer import AnswerError

        self.shortlist.summary = "None of these show any activity."
        with self.assertRaisesRegex(AnswerError, "claims inactivity"):
            self._check()


@unittest.skipUnless(HAS_DEPS, REASON)
class BudgetTests(unittest.TestCase):
    def test_the_cap_refuses_to_start_a_run(self):
        from agent.client import BudgetError, Ledger

        with TemporaryDirectory() as folder:
            ledger = Ledger(Path(folder) / "ledger.json", spent_usd=5.0, limit_usd=5.0)
            with self.assertRaisesRegex(BudgetError, "raise BUDGET_USD"):
                ledger.check()

    def test_spending_is_recorded(self):
        from agent.client import Ledger

        with TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            ledger = Ledger(path, limit_usd=5.0)
            ledger.record(0.002)
            ledger.record(0.003)
            self.assertEqual(json.loads(path.read_text())["calls"], 2)
            self.assertAlmostEqual(json.loads(path.read_text())["spent_usd"], 0.005)

    def test_a_missing_key_is_a_clear_error_not_a_crash(self):
        from agent.client import Client

        client = replace(Client(), api_key="")
        with self.assertRaisesRegex(RuntimeError, "ligand/.env"):
            client.complete([{"role": "user", "content": "hi"}], [])


if __name__ == "__main__":
    unittest.main()
