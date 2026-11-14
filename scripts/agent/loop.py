"""The bounded tool loop, and the trace it leaves behind (Plan 05).

The loop is deliberately short. The model may call the three tools, and finishes by calling
`submit_shortlist`, which is the only way out other than running out of calls. Everything it asked
for and everything it was told is written to a JSON-lines trace, so a disagreement about what the
agent did is settled by reading rather than by guessing.

The loop enforces nothing about the content of the answer. That is `answer.check`, run afterwards
against the tool results, so a violation fails the run with the trace intact.
"""

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from .answer import Entry, Shortlist
from .tools import SCHEMAS, TOOLS

AGENT_VERSION = "v1"
MAX_TOOL_CALLS = 12
PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")

SUBMIT = {
    "type": "function",
    "function": {
        "name": "submit_shortlist",
        "description": (
            "Finish. Provide one entry for every row you were given, including rows that failed "
            "to validate. Copy outcomes, potencies and citations from the tool results."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "summary": {"type": "string", "description": "one or two sentences of plain fact"},
                "entries": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "outcome": {
                                "type": "string",
                                "enum": ["estimate", "analogues_only", "below_measured_range", "failed"],
                            },
                            "reason": {"type": "string", "description": "the reason the tool gave"},
                            "value_nm": {
                                "type": ["number", "null"],
                                "description": "only for an estimate, copied exactly",
                            },
                            "chemotype": {"type": ["string", "null"]},
                            "analogues": {"type": "array", "items": {"type": "string"}},
                            "citations": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "only identifiers lookup_evidence returned",
                            },
                            "note": {"type": "string"},
                        },
                        "required": ["id", "outcome", "reason"],
                    },
                },
            },
            "required": ["summary", "entries"],
        },
    },
}


class AgentError(RuntimeError):
    """The loop could not finish: no shortlist within the call limit, or a malformed submission."""


@dataclass
class AgentRun:
    request_id: str
    model: str
    steps: list = field(default_factory=list)
    tool_calls: int = 0
    tokens: tuple = (0, 0)
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    cached: bool = True
    run_index: int = 0
    error: str | None = None


def _rows_message(request: dict, rows: list[dict]) -> str:
    listed = "\n".join(f"- {row['id']}: {row['text']}" for row in rows)
    return f"Brief: {request.get('brief', '').strip()}\n\nRows:\n{listed}"


def run_agent(
    ctx, request: dict, rows: list[dict], client=None, traces: Path | None = None, run: int = 0
):
    """Run the loop and return the shortlist plus the tool results it was built from."""
    if client is None:
        from .client import load_client

        client = load_client(Path(__file__).resolve().parents[2])

    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": _rows_message(request, rows)},
    ]
    tools = [*SCHEMAS, SUBMIT]
    index = run
    run = AgentRun(request_id=request.get("id", "request"), model=client.model)
    run.run_index = index
    started = time.monotonic()
    collected = {"validated": {"ok": [], "failed": []}, "scored": [], "evidence": []}
    shortlist = None

    while run.tool_calls < MAX_TOOL_CALLS:
        reply = client.complete(messages, tools)
        run.tokens = (run.tokens[0] + reply.tokens[0], run.tokens[1] + reply.tokens[1])
        run.cost_usd += reply.cost
        run.cached = run.cached and reply.cached
        run.steps.append(
            {
                "kind": "model",
                "content": reply.content,
                "tool_calls": reply.tool_calls,
                "tokens": list(reply.tokens),
                "cached": reply.cached,
            }
        )
        if not reply.tool_calls:
            run.error = "the model stopped without submitting a shortlist"
            break

        messages.append(
            {
                "role": "assistant",
                "content": reply.content or None,
                "tool_calls": [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {"name": call["name"], "arguments": call["arguments"]},
                    }
                    for call in reply.tool_calls
                ],
            }
        )
        for call in reply.tool_calls:
            run.tool_calls += 1
            name = call["name"]
            try:
                args = json.loads(call["arguments"] or "{}")
            except json.JSONDecodeError as error:
                result = {"error": f"arguments were not valid JSON: {error}"}
                args = {}
            else:
                result = None
            if name == "submit_shortlist" and result is None:
                shortlist = _build(args)
                run.steps.append({"kind": "submit", "arguments": args})
                break
            if result is None:
                tool = TOOLS.get(name)
                if tool is None:
                    result = {"error": f"no tool named {name!r}"}
                else:
                    try:
                        result = tool(ctx, args)
                    except (ValueError, KeyError, TypeError) as error:
                        result = {"error": str(error)}
                    else:
                        _collect(collected, name, result)
            run.steps.append({"kind": "tool", "name": name, "arguments": args, "result": result})
            messages.append(
                {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)}
            )
        if shortlist is not None:
            break

    run.latency_ms = (time.monotonic() - started) * 1000
    if shortlist is None and run.error is None:
        run.error = f"no shortlist within {MAX_TOOL_CALLS} tool calls"
    if traces:
        write_trace(run, traces)
    if shortlist is None:
        raise AgentError(run.error)
    return shortlist, collected


def _collect(collected: dict, name: str, result: dict) -> None:
    """Keep every tool result, since the checks compare the answer against all of them."""
    if name == "validate_structures":
        collected["validated"]["ok"].extend(result.get("ok", []))
        collected["validated"]["failed"].extend(result.get("failed", []))
    elif name == "score_compounds":
        collected["scored"].extend(result.get("results", []))
    elif name == "lookup_evidence":
        collected["evidence"].extend(result.get("records", []))


def _build(args: dict) -> Shortlist:
    entries = []
    for raw in args.get("entries") or []:
        if "id" not in raw or "outcome" not in raw:
            raise AgentError(f"an entry is missing its id or outcome: {raw!r}")
        entries.append(
            Entry(
                id=str(raw["id"]),
                outcome=str(raw["outcome"]),
                reason=str(raw.get("reason", "")),
                value_nm=raw.get("value_nm"),
                chemotype=raw.get("chemotype"),
                analogues=[str(a) for a in (raw.get("analogues") or [])],
                citations=[str(c) for c in (raw.get("citations") or [])],
                note=str(raw.get("note", "")),
            )
        )
    return Shortlist(entries=entries, summary=str(args.get("summary", "")))


def write_trace(run: AgentRun, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    suffix = "" if run.run_index == 0 else f"-run{run.run_index}"
    path = folder / f"{run.request_id}{suffix}.jsonl"
    # A re-score served entirely from cache measures the cache. Overwriting the trace would throw
    # away the live timing and cost it was written to preserve, so leave the record alone.
    if run.cached and path.exists():
        return path
    header = {
        "kind": "run",
        "request_id": run.request_id,
        "run": run.run_index,
        "agent_version": AGENT_VERSION,
        "model": run.model,
        "tool_calls": run.tool_calls,
        "tokens": list(run.tokens),
        "cost_usd": round(run.cost_usd, 6),
        "latency_ms": round(run.latency_ms, 1),
        "cached": run.cached,
        "error": run.error,
    }
    lines = [json.dumps(header)] + [
        json.dumps({"step": i, **step}) for i, step in enumerate(run.steps)
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
