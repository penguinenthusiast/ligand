"""The agent comparison, read out of the committed report and the recorded traces.

The totals here are parsed from ``reports/agent-vs-fixed.md``, never recounted from the traces.
Recounting would mean reimplementing the grading rules that ``egfr_compare_workflows.py``
already holds, which is the mistake M5 made once with a cohort count (Plan 08, decision D40).

The traces are used for what they actually are: a recording of what the agent did, step by step.
Nothing in this module calls a model.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

EVENT_KINDS = ("run", "model", "tool", "submit")
VERDICT = re.compile(r"\*\*(On this task[^*]+)\*\*")
REJECTED = re.compile(r"checks still rejected (\d+) of (\d+) runs")


class ComparisonError(RuntimeError):
    """A report or trace could not be read. Better to fail at startup than serve a blank page."""


def _cells(line: str) -> list[str] | None:
    stripped = line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|")):
        return None
    cells = [cell.strip().replace("**", "") for cell in stripped.strip("|").split("|")]
    if all(cell and set(cell) <= set("-: ") for cell in cells):
        return None  # a separator row
    return cells


def _table(text: str, *header: str) -> list[list[str]]:
    """The rows of the pipe table whose header cells are exactly `header`.

    Matching the whole header rather than keywords matters here: this report holds two tables
    that both start with "Workflow", and a loose match silently read the wrong one.
    """
    wanted = [cell.lower() for cell in header]
    rows: list[list[str]] = []
    found = False
    for line in text.splitlines():
        cells = _cells(line)
        if cells is None:
            if found and rows:
                break
            continue
        if not found:
            found = [cell.lower() for cell in cells] == wanted
            continue
        rows.append(cells)
    if not rows:
        raise ComparisonError(f"no table with the header {' | '.join(header)}")
    return rows


def _pair(cell: str) -> dict:
    found = re.match(r"(\d+)\s*/\s*(\d+)$", cell)
    if not found:
        raise ComparisonError(f"expected 'n / m', found {cell!r}")
    return {"correct": int(found.group(1)), "of": int(found.group(2))}


def _trace(path: Path) -> dict:
    events = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as error:
            raise ComparisonError(f"{path.name} line {number} is not JSON: {error}") from None
        if event.get("kind") not in EVENT_KINDS:
            raise ComparisonError(f"{path.name} line {number} has kind {event.get('kind')!r}")
        events.append(event)

    header = events[0] if events else {}
    if header.get("kind") != "run":
        raise ComparisonError(f"{path.name} does not begin with a run header")
    if events[-1].get("kind") != "submit":
        raise ComparisonError(f"{path.name} does not end with a submission")

    return {
        "file": path.name,
        "request_id": header["request_id"],
        "run": header["run"],
        "model": header["model"],
        "cost_usd": header["cost_usd"],
        "latency_ms": header["latency_ms"],
        "tool_calls": header["tool_calls"],
        "events": [_event(e) for e in events],
    }


def _event(event: dict) -> dict:
    """One trace line, flattened for display. Tool arguments are kept: they are the evidence."""
    kind = event["kind"]
    if kind == "run":
        return {"kind": "run", "step": 0, "detail": ""}
    if kind == "tool":
        return {
            "kind": "tool",
            "step": event.get("step", 0),
            "name": event.get("name", ""),
            "arguments": json.dumps(event.get("arguments", {}), indent=1, sort_keys=True),
            "result": json.dumps(event.get("result", {}), indent=1, sort_keys=True),
            "detail": "",
        }
    if kind == "submit":
        return {"kind": "submit", "step": event.get("step", 0), "detail": ""}

    # a model turn: either prose, or a request to call one of the tools
    asked = event.get("tool_calls") or []
    names = [call.get("name", "?") for call in asked]
    arguments = ""
    if asked:
        raw = asked[0].get("arguments")
        try:
            arguments = json.dumps(json.loads(raw), indent=1, sort_keys=True)
        except (TypeError, ValueError):
            arguments = str(raw or "")
    return {
        "kind": "model",
        "step": event.get("step", 0),
        "name": ", ".join(names),
        "arguments": arguments,
        "detail": (event.get("content") or "").strip(),
    }


def _submitted_entries(path: Path) -> list[dict]:
    """The entries from a run's submit_shortlist call, as the model wrote them."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        # Only a model turn carries a list of calls. On the run header the same field name holds
        # a count, which is a good reason to check the kind rather than the shape.
        if event.get("kind") != "model":
            continue
        for call in event.get("tool_calls") or []:
            if call.get("name") == "submit_shortlist":
                return json.loads(call["arguments"]).get("entries", [])
    return []


def _slip(traces_dir: Path, traces: list[dict]) -> dict | None:
    """The field that failed the check, beside the same field from a run that passed.

    Shown so a reader can judge it rather than take the summary on trust. The checker names the
    entry it objected to, which is what is looked up here.
    """
    failed = next((t for t in traces if not t["faithful"]), None)
    if failed is None:
        return None
    passed = next(
        (t for t in traces if t["faithful"] and t["request_id"] == failed["request_id"]), None
    )
    if passed is None:
        return None

    entry_id = failed["note"].split(":", 1)[0].strip()
    if not entry_id:
        return None

    def field(trace: dict) -> list[str]:
        for entry in _submitted_entries(traces_dir / trace["file"]):
            if entry.get("id") == entry_id:
                return list(entry.get("analogues", []))
        return []

    failing, passing = field(failed), field(passed)
    if not failing or not passing:
        return None
    return {
        "entry_id": entry_id,
        "field": "analogues",
        "request": failed["request_id"],
        "failing_file": failed["file"],
        "passing_file": passed["file"],
        "failing_value": failing,
        "passing_value": passing,
        "checker_said": failed["note"],
    }


def load_comparison(root: Path) -> dict:
    """Everything the agent screen shows. Raises rather than guessing."""
    report = root / "reports" / "agent-vs-fixed.md"
    traces_dir = root / "runs" / "traces"
    ledger_path = root / "runs" / "ledger.json"
    for path in (report, ledger_path):
        if not path.exists():
            raise ComparisonError(f"missing {path.relative_to(root)}")
    if not traces_dir.is_dir():
        raise ComparisonError("missing runs/traces")

    text = report.read_text(encoding="utf-8")

    workflows = []
    for row in _table(
        text, "Workflow", "Requests", "Outcomes correct", "Refusals preserved",
        "Faithful", "Median latency", "Cost",
    ):
        name, requests, outcomes, refusals, faithful, latency, cost = row[:7]
        workflows.append(
            {
                "workflow": name.lower(),
                "runs": int(requests),
                "outcomes": _pair(outcomes),
                "refusals": _pair(refusals),
                "faithful": faithful.strip().lower() == "yes",
                "median_latency": latency,
                "cost": cost,
            }
        )
    if {w["workflow"] for w in workflows} != {"fixed", "agent"}:
        raise ComparisonError("the results table needs a fixed row and an agent row")

    runs = []
    for row in _table(text, "Workflow", "Request", "Outcomes", "Refusals", "Faithful"):
        workflow, request, outcomes, refusals, faithful = row[:5]
        runs.append(
            {
                "workflow": workflow.lower(),
                "request": request,
                "outcomes": _pair(outcomes),
                "refusals": _pair(refusals),
                "faithful": faithful.strip().lower() == "yes",
                "note": "" if faithful.strip().lower() == "yes" else faithful,
            }
        )

    verdict = VERDICT.search(text)
    if not verdict:
        raise ComparisonError("the report no longer states a verdict in bold")
    rejected = REJECTED.search(text)
    if not rejected:
        raise ComparisonError("the report no longer says how many runs the checks rejected")

    traces = sorted(
        (_trace(path) for path in traces_dir.glob("*.jsonl")),
        key=lambda t: (t["request_id"], t["run"]),
    )
    if not traces:
        raise ComparisonError("no traces in runs/traces")

    agent_runs = [run for run in runs if run["workflow"] == "agent"]
    if len(agent_runs) != len(traces):
        raise ComparisonError(
            f"the report lists {len(agent_runs)} agent runs but there are {len(traces)} traces"
        )
    if {run["request"] for run in agent_runs} != {trace["request_id"] for trace in traces}:
        raise ComparisonError("the traces and the report disagree about which requests were run")

    # The report lists each request's agent runs in run order, which is how a trace is matched to
    # its verdict. Attaching it here keeps the screen from having to re-derive anything.
    by_request: dict[str, list[dict]] = {}
    for run in agent_runs:
        by_request.setdefault(run["request"], []).append(run)
    for trace in traces:
        ordered = by_request[trace["request_id"]]
        if trace["run"] >= len(ordered):
            raise ComparisonError(f"{trace['file']} has no matching row in the report")
        verdict_row = ordered[trace["run"]]
        trace["faithful"] = verdict_row["faithful"]
        trace["note"] = verdict_row["note"]

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    return {
        "slip": _slip(traces_dir, traces),
        "workflows": workflows,
        "runs": runs,
        "traces": traces,
        "verdict": verdict.group(1).strip(),
        "rejected": {"runs": int(rejected.group(1)), "of": int(rejected.group(2))},
        "spend": {
            "usd": float(ledger["spent_usd"]),
            "calls": int(ledger["calls"]),
            "cap_usd": 5.0,
        },
    }
