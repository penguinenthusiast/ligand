# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1", "pyyaml==6.0.3", "openai==1.109.1"]
# ///
"""Produce a research shortlist, with the agent or the fixed workflow (Plan 05).

    uv run --python 3.12 --script scripts/egfr_shortlist.py --request data/requests/<name>.yaml
    uv run --python 3.12 --script scripts/egfr_shortlist.py --request ... --workflow agent

Both read the same frozen snapshot through the same three tools, so any difference comes from how
they are called. The fixed workflow needs no model and no key.
"""

import argparse
import json
import sys
from pathlib import Path

import yaml
from agent.answer import check
from agent.tools import ToolContext
from egfr_baseline import REPORTS, read_compounds  # noqa: F401  (import proves the cohort loads)
from egfr_gate import THRESHOLDS, load_training

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "egfr-coverage"
REQUESTS = ROOT / "data" / "requests"


def load_documents() -> dict:
    manifest = json.loads((SNAPSHOT / "manifest.json").read_text(encoding="utf-8"))
    path = SNAPSHOT / manifest["files"]["candidate-documents"]["path"]
    documents = json.loads(path.read_text(encoding="utf-8"))["documents"]
    return {d["document_chembl_id"]: d for d in documents}


def context() -> ToolContext:
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
    return ToolContext.load(load_training(ledger), gate, load_documents())


def load_request(path: Path) -> dict:
    request = yaml.safe_load(path.read_text(encoding="utf-8"))
    for row in request["rows"]:
        if not {"id", "text"} <= set(row):
            raise ValueError(f"{path.name}: every row needs an id and text")
    return request


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--workflow", choices=("fixed", "agent"), default="fixed")
    parser.add_argument("--out", type=Path, help="write the shortlist as JSON here")
    args = parser.parse_args()

    request = load_request(args.request)
    ctx = context()
    rows = [{"id": r["id"], "text": r["text"]} for r in request["rows"]]

    if args.workflow == "fixed":
        from agent.fixed import run

        shortlist, calls = run(ctx, rows)
    else:
        from agent.loop import run_agent

        shortlist, calls = run_agent(
            ctx, request, rows, traces=ROOT / "runs" / "traces"
        )

    check(shortlist, calls["validated"], calls["scored"], calls["evidence"])
    payload = shortlist.as_dict()
    if args.out:
        args.out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    print(shortlist.summary)
    for entry in shortlist.entries:
        value = f"{entry.value_nm:g} nM" if entry.value_nm is not None else "—"
        print(f"  {entry.id:<10} {entry.outcome:<22} {value:>10}  {entry.reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
