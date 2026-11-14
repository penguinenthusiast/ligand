// One recorded agent run, stepped through. The tool arguments are shown rather than summarised:
// they are the part a sceptical reader cannot otherwise check, and seeing that the model asked
// for five specific structures and got five specific analogues back is what makes "the science
// was never wrong" verifiable instead of asserted.

import { hasArguments, type Trace, type TraceEvent } from "../lib/api";

const LABEL: Record<TraceEvent["kind"], string> = {
  run: "The run",
  model: "The model asks",
  tool: "The tool answers",
  submit: "The model submits",
};

export default function TraceReplay({ trace }: { trace: Trace }) {
  return (
    <div className="replay">
      <div className="replay-head">
        <div>
          <span className="mono replay-file">{trace.file}</span>
          <span className="replay-sub">
            {trace.model} · {Math.round(trace.latency_ms).toLocaleString("en-GB")} ms ·{" "}
            ${trace.cost_usd.toFixed(6)} · {trace.tool_calls} tool calls
          </span>
        </div>
        <span className={trace.faithful ? "verdict ok" : "verdict bad"}>
          {trace.faithful ? "passed the check" : "failed the check"}
        </span>
      </div>

      {!trace.faithful && trace.note && (
        <p className="replay-note">
          <b>What the checker said:</b> <span className="mono">{trace.note}</span>
        </p>
      )}

      <ol className="events">
        {trace.events.map((event, i) => (
          <li className={`event ${event.kind}`} key={`${event.kind}-${i}`}>
            <span className="event-rail">
              <span className="event-dot" />
              {i < trace.events.length - 1 && <span className="event-wire" />}
            </span>
            <div className="event-body">
              <div className="event-top">
                <span className="event-label">{LABEL[event.kind]}</span>
                {hasArguments(event) && event.name && (
                  <span className="mono event-name">{event.name}</span>
                )}
              </div>
              {event.detail && <p className="event-detail">{event.detail}</p>}
              {/* A tool's arguments are the model's request, shown on the turn above it, so
                  only the result is worth repeating here. */}
              {event.kind === "model" && event.arguments && (
                <details>
                  <summary>the call it made</summary>
                  <pre>{event.arguments}</pre>
                </details>
              )}
              {event.kind === "tool" && (
                <details>
                  <summary>what came back</summary>
                  <pre>{event.result}</pre>
                </details>
              )}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
