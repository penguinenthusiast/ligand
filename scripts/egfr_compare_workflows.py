# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1", "pyyaml==6.0.3", "openai==1.109.1"]
# ///
"""Run both workflows on the same requests and score them identically (Plan 05).

The fixed workflow needs no model and no key, so it always runs. The agent runs only when a key is
available, and its absence is reported rather than hidden: a comparison with one side missing is
stated as such.

    uv run --python 3.12 --script scripts/egfr_compare_workflows.py

Scoring is the same code for both, so it cannot tell which produced which. Every measure except
cost and latency is a property of the answer, not of how it was written.
"""

import time
from pathlib import Path

from agent.answer import AnswerError, check
from egfr_shortlist import REQUESTS, context, load_request

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "agent-vs-fixed.md"


def score(request: dict, shortlist, calls: dict) -> dict:
    """Everything the plan pre-registered, measured the same way for both workflows."""
    expected = {row["id"]: row.get("expect") for row in request["rows"]}
    by_id = {entry.id: entry for entry in shortlist.entries}
    gate = {result["id"]: result["outcome"] for result in calls["scored"]}
    result = {
        "rows": len(expected),
        "reported": len(by_id),
        "outcomes_correct": sum(
            1 for rid, want in expected.items() if rid in by_id and by_id[rid].outcome == want
        ),
        "refusals_preserved": sum(
            1
            for rid, outcome in gate.items()
            if outcome != "estimate" and rid in by_id and by_id[rid].outcome == outcome
        ),
        "refusals": sum(1 for outcome in gate.values() if outcome != "estimate"),
        "faithful": True,
        "error": None,
    }
    try:
        check(shortlist, calls["validated"], calls["scored"], calls["evidence"])
    except AnswerError as error:
        result["faithful"] = False
        result["error"] = str(error)
    return result


def run_fixed(ctx, request):
    from agent.fixed import run

    rows = [{"id": r["id"], "text": r["text"]} for r in request["rows"]]
    started = time.monotonic()
    shortlist, calls = run(ctx, rows)
    return shortlist, calls, (time.monotonic() - started) * 1000, 0.0


def run_agent_once(ctx, request):
    from agent.client import load_client
    from agent.loop import run_agent

    client = load_client(ROOT)
    rows = [{"id": r["id"], "text": r["text"]} for r in request["rows"]]
    started = time.monotonic()
    before = client.ledger.spent_usd if client.ledger else 0.0
    shortlist, calls = run_agent(
        ctx, request, rows, client=client, traces=ROOT / "runs" / "traces"
    )
    spent = (client.ledger.spent_usd - before) if client.ledger else 0.0
    return shortlist, calls, (time.monotonic() - started) * 1000, spent


def main() -> int:
    ctx = context()
    requests = [load_request(path) for path in sorted(REQUESTS.glob("*.yaml"))]
    rows, agent_error = [], None
    for request in requests:
        shortlist, calls, latency, cost = run_fixed(ctx, request)
        rows.append(("fixed", request, score(request, shortlist, calls), latency, cost))
        try:
            shortlist, calls, latency, cost = run_agent_once(ctx, request)
        except Exception as error:  # noqa: BLE001 - reported, not swallowed
            agent_error = f"{type(error).__name__}: {error}"
            continue
        rows.append(("agent", request, score(request, shortlist, calls), latency, cost))

    write_report(rows, agent_error, len(requests))
    for workflow, request, result, latency, cost in rows:
        print(
            f"{workflow:<6} {request['id']:<14} outcomes {result['outcomes_correct']}/"
            f"{result['rows']}  refusals {result['refusals_preserved']}/{result['refusals']}  "
            f"faithful {result['faithful']}  {latency:6.1f} ms  ${cost:.4f}"
        )
    if agent_error:
        print(f"\nagent did not run: {agent_error}")
    return 0


def write_report(rows: list, agent_error: str | None, requests: int) -> None:
    fixed = [r for r in rows if r[0] == "fixed"]
    agent = [r for r in rows if r[0] == "agent"]
    lines = [
        "# The agent against the fixed workflow",
        "",
        "Both call the same three tools against the same frozen snapshot, and both answers go",
        "through the same checks, so a difference between them comes from how the tools were",
        "called rather than from what was available.",
        "",
        f"{requests} requests, written before either workflow existed and recording the correct",
        "outcome for every row.",
        "",
        "## Results",
        "",
        "| Workflow | Requests | Outcomes correct | Refusals preserved | Faithful | Median latency | Cost |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, group in (("Fixed", fixed), ("Agent", agent)):
        if not group:
            lines.append(f"| {name} | — | — | — | — | — | — |")
            continue
        correct = sum(r[2]["outcomes_correct"] for r in group)
        total = sum(r[2]["rows"] for r in group)
        kept = sum(r[2]["refusals_preserved"] for r in group)
        refusals = sum(r[2]["refusals"] for r in group)
        faithful = all(r[2]["faithful"] for r in group)
        latencies = sorted(r[3] for r in group)
        cost = sum(r[4] for r in group)
        lines.append(
            f"| {name} | {len(group)} | {correct} / {total} | {kept} / {refusals} | "
            f"{'yes' if faithful else 'NO'} | {latencies[len(latencies) // 2]:.1f} ms | "
            f"${cost:.4f} |"
        )
    lines.extend(["", "## Per request", "", "| Workflow | Request | Outcomes | Refusals | Faithful |",
                  "| --- | --- | ---: | ---: | --- |"])
    for workflow, request, result, _latency, _cost in rows:
        lines.append(
            f"| {workflow} | {request['id']} | {result['outcomes_correct']} / {result['rows']} "
            f"| {result['refusals_preserved']} / {result['refusals']} "
            f"| {'yes' if result['faithful'] else result['error']} |"
        )
    if agent_error:
        lines.extend(
            [
                "",
                "## The agent did not run",
                "",
                f"`{agent_error}`",
                "",
                "The comparison is therefore one-sided, and this report says so rather than",
                "presenting the fixed workflow's numbers as a result. The agent needs an API key in",
                "`ligand/.env`, which decision D22 leaves to the project owner. Everything else is",
                "built and exercised offline by the tests, which drive the same loop with a",
                "scripted model.",
            ]
        )
    lines.extend(["", "[Requests](../data/requests) · [Traces](../runs/traces) · "
                  "[Plan 05](../docs/plans/plan-05-agent.html)", ""])
    REPORT.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
