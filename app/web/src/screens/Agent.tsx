import { useEffect, useMemo, useState } from "react";
import TraceReplay from "../components/Trace";
import { getAgent, type Comparison, type WorkflowTotals } from "../lib/api";

export default function Agent() {
  const [data, setData] = useState<Comparison | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);

  useEffect(() => {
    getAgent().then(setData, (e: Error) => setError(e.message));
  }, []);

  const trace = useMemo(() => {
    if (!data) return null;
    // Open on the run that failed: it is the thing worth looking at.
    const fallback = data.traces.find((t) => !t.faithful) ?? data.traces[0];
    return data.traces.find((t) => t.file === chosen) ?? fallback;
  }, [data, chosen]);

  if (error) {
    return (
      <main className="wrap state">
        <div className="error">
          The comparison could not be loaded. <span className="mono">{error}</span>
        </div>
      </main>
    );
  }
  if (!data || !trace) return <main className="wrap state">Reading the comparison…</main>;

  const fixed = data.workflows.find((w) => w.workflow === "fixed") as WorkflowTotals;
  const agent = data.workflows.find((w) => w.workflow === "agent") as WorkflowTotals;

  return (
    <main>
      <header className="hero wrap">
        <div className="eyebrow">Method · the comparison</div>
        <h1>
          An agent, measured and <em>set aside</em>.
        </h1>
        <p className="lede">
          Ligand contains a language model with three typed tools. It was measured against the
          same three tools called in a hard-coded order, on a benchmark written before either
          existed. It lost, so it is not in the shipped path — and this page is the evidence, not
          a live demonstration. Nothing here calls a model.
        </p>
      </header>

      <div className="wrap">
        <div className="promise">
          <h2>{data.verdict}</h2>
          <p>
            Across {agent.runs} agent runs the science was never wrong:{" "}
            {agent.outcomes.correct} of {agent.outcomes.of} outcomes correct and{" "}
            {agent.refusals.correct} of {agent.refusals.of} refusals preserved, the same as the
            fixed workflow. The gate was never overridden, no potency was invented and nothing was
            called inactive. The checks turned down {data.rejected.runs} of {data.rejected.of}{" "}
            runs, for the one reason shown below.
          </p>
        </div>

        <div className="tablewrap cmp">
          <table>
            <thead>
              <tr>
                <th>Measured</th>
                <th>Fixed workflow</th>
                <th>Agent</th>
                <th>Difference</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="tag">Outcomes correct</td>
                <td className="mono">{fixed.outcomes.correct} / {fixed.outcomes.of}</td>
                <td className="mono">{agent.outcomes.correct} / {agent.outcomes.of}</td>
                <td className="tie">a tie</td>
              </tr>
              <tr>
                <td className="tag">Refusals preserved</td>
                <td className="mono">{fixed.refusals.correct} / {fixed.refusals.of}</td>
                <td className="mono">{agent.refusals.correct} / {agent.refusals.of}</td>
                <td className="tie">a tie</td>
              </tr>
              <tr>
                <td className="tag">Passed the answer check</td>
                <td className="mono">every run</td>
                <td className="mono">{data.rejected.of - data.rejected.runs} of {data.rejected.of} runs</td>
                <td className="loss">fixed</td>
              </tr>
              <tr>
                <td className="tag">Median latency</td>
                <td className="mono">{fixed.median_latency}</td>
                <td className="mono">{agent.median_latency}</td>
                <td className="loss">fixed</td>
              </tr>
              <tr>
                <td className="tag">Cost</td>
                <td className="mono">{fixed.cost}</td>
                <td className="mono">{agent.cost}</td>
                <td className="loss">fixed</td>
              </tr>
            </tbody>
          </table>
        </div>

        <p className="intro" style={{ maxWidth: "72ch" }}>
          A tie on the thing that matters is a loss. The agent did not fail at chemistry — it was
          not needed, because the judgement it might have added was already encoded in three typed
          tools and a gate that runs before any of this. That is a result about this task, not
          about agents in general: three requests, {agent.runs} runs, one model, one temperature.
        </p>

        <div className="spend">
          <span className="mono spend-n">${data.spend.usd.toFixed(6)}</span>
          <span>
            is what this whole project has spent on model calls, across {data.spend.calls} of
            them, against a hard cap of ${data.spend.cap_usd.toFixed(2)} that the client checks
            before every request. The {agent.cost} above is most of it.
          </span>
        </div>
      </div>

      {data.slip && (
        <section className="sec wrap">
          <div className="eyebrow">The one check that failed</div>
          <h2>A formatting slip, not a fabrication</h2>
          <p className="intro">
            One run of {data.rejected.of} wrote the right compound and the right similarity into a
            field typed for identifiers. The checker compares the whole string against the
            identifiers the tools returned, finds no match, and rejects the answer. Here is that
            field, beside the same field from a run that passed.
          </p>
          <div className="slip">
            <div className="slip-side pass">
              <div className="eyebrow">{data.slip.passing_file} · passed</div>
              <code className="mono">
                "{data.slip.field}": {JSON.stringify(data.slip.passing_value)}
              </code>
            </div>
            <div className="slip-side fail">
              <div className="eyebrow">{data.slip.failing_file} · failed</div>
              <code className="mono">
                "{data.slip.field}": {JSON.stringify(data.slip.failing_value)}
              </code>
            </div>
          </div>
          <p className="intro">
            The compound is right. The similarity is right, and it is the value{" "}
            <span className="mono">score_compounds</span> returned. Calling this a hallucination
            would be a more impressive claim and a false one, and it happened with the prompt and
            temperature unchanged — in one run of {data.rejected.of}, to every entry in that run
            rather than to one.
          </p>
        </section>
      )}

      <section className="sec wrap">
        <div className="eyebrow">What a bounded agent actually did</div>
        <h2>Four turns, three tools, one way to finish</h2>
        <p className="intro">
          Every one of the {data.traces.length} recorded runs has the same shape. It validates the
          rows, scores the ones that parsed, looks up the evidence behind the analogues those
          scores named, and submits. There is no wandering and no retry, because the tools answer
          completely the first time.
        </p>
        <div className="runs-picker" role="group" aria-label="Choose a recorded run">
          {data.traces.map((t) => (
            <button
              type="button"
              key={t.file}
              className={t.file === trace.file ? "run-chip on" : "run-chip"}
              onClick={() => setChosen(t.file)}
              aria-pressed={t.file === trace.file}
            >
              {t.request_id} <span className="mono">#{t.run}</span>
              {!t.faithful && <span className="run-flag" aria-label="failed the check" />}
            </button>
          ))}
        </div>
        <TraceReplay trace={trace} />
      </section>

      <footer className="foot">
        <span className="mono">
          {data.traces.length} recorded runs · {data.spend.calls} model calls · $
          {data.spend.usd.toFixed(6)} total
        </span>
        <span>The shipped path makes no model call: the workbench answers with the fixed workflow.</span>
        <a href="#/">Back to the map</a>
      </footer>
    </main>
  );
}
