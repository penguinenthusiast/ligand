// The replay has to render four different kinds of event correctly. A tool answer and a model
// request look similar and mean different things, so the union is checked here the same way the
// shortlist's four outcomes are.

import { render, screen as dom } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import TraceReplay from "./Trace";
import type { Trace } from "../lib/api";

const TRACE: Trace = {
  file: "mixed-run1.jsonl",
  request_id: "mixed",
  run: 1,
  model: "deepseek/deepseek-v4.1-flash-1017",
  cost_usd: 0.001384,
  latency_ms: 10944.4,
  tool_calls: 4,
  faithful: false,
  note: "M-1: lists analogue 'CHEMBL4103121 (Tanimoto 0.8125)' that was never returned",
  events: [
    { kind: "run", step: 0, detail: "" },
    {
      kind: "model",
      step: 0,
      name: "validate_structures",
      arguments: '{\n "rows": []\n}',
      detail: "",
    },
    {
      kind: "tool",
      step: 1,
      name: "validate_structures",
      arguments: '{\n "rows": []\n}',
      result: '{\n "ok": [],\n "failed": []\n}',
      detail: "",
    },
    { kind: "submit", step: 7, detail: "" },
  ],
};

const PASSING: Trace = { ...TRACE, file: "mixed.jsonl", run: 0, faithful: true, note: "" };

describe("the trace replay", () => {
  it("names each kind of event for what it is", () => {
    render(<TraceReplay trace={TRACE} />);
    expect(dom.getByText("The run")).toBeInTheDocument();
    expect(dom.getByText("The model asks")).toBeInTheDocument();
    expect(dom.getByText("The tool answers")).toBeInTheDocument();
    expect(dom.getByText("The model submits")).toBeInTheDocument();
  });

  it("shows the model's call on the turn that made it", () => {
    render(<TraceReplay trace={TRACE} />);
    expect(dom.getByText("the call it made")).toBeInTheDocument();
  });

  it("shows only the result on a tool answer, not the request again", () => {
    render(<TraceReplay trace={TRACE} />);
    // the arguments belong to the model turn above; repeating them here was just noise
    expect(dom.getAllByText("what came back")).toHaveLength(1);
    expect(dom.queryByText("what it was asked for")).toBeNull();
  });

  it("quotes the checker when a run failed", () => {
    render(<TraceReplay trace={TRACE} />);
    expect(dom.getByText(/that was never returned/)).toBeInTheDocument();
    expect(dom.getByText("failed the check")).toBeInTheDocument();
  });

  it("says nothing about a check that passed, beyond that it did", () => {
    render(<TraceReplay trace={PASSING} />);
    expect(dom.getByText("passed the check")).toBeInTheDocument();
    expect(dom.queryByText(/What the checker said/)).toBeNull();
  });

  it("states the run's own cost and latency rather than rounding them away", () => {
    render(<TraceReplay trace={TRACE} />);
    expect(dom.getByText(/10,944 ms/)).toBeInTheDocument();
    expect(dom.getByText(/\$0\.001384/)).toBeInTheDocument();
  });
});
