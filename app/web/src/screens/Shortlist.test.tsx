// The interface half of the project's central discipline: only an estimate carries a number.
// The server already refuses to attach one to a refusal; this checks the screen does not invent
// one either — no blank where a potency would go, and no zero standing in for "we don't know".

import { render, screen as dom, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Shortlist from "./Shortlist";
import type { Entry, Screen } from "../lib/api";

const ENTRIES: Entry[] = [
  {
    outcome: "estimate",
    id: "RAP-002",
    source_index: 0,
    input: "COc1cc(...)",
    rank: 1,
    estimate_nm: 23,
    chemotype: "Reversible aminopyrimidine analogues",
    nearest_analogue: "CHEMBL5269375",
    tanimoto: 0.8732,
    citations: ["10.1021/acsmedchemlett.2c00514"],
    reason: "analogue_support",
    note: "Estimated from the measured analogue CHEMBL5269375.",
  },
  {
    outcome: "below_measured_range",
    id: "PZP-014",
    source_index: 1,
    input: "CCC(=O)N1(...)",
    nearest_analogue: "CHEMBL4103121",
    tanimoto: 0.8125,
    citations: ["10.1021/acs.jmedchem.7b00515"],
    reason: "below_measured_range",
    note: "The closest analogue sits at or below the weakest measurement in the cohort.",
  },
  {
    outcome: "analogues_only",
    id: "QX-7a",
    source_index: 2,
    input: "C=CC(=O)Nc1(...)",
    nearest_analogue: "CHEMBL4090330",
    tanimoto: 0.2184,
    citations: ["10.1021/acs.jmedchem.6b01626"],
    reason: "no_close_analogue",
    note: "No measured analogue is close enough for an estimate.",
  },
  {
    outcome: "failed",
    id: "REF-OSI",
    source_index: 3,
    input: "osimertinib",
    reason: "looks_like_a_name",
    note: "Ligand does not resolve names.",
  },
];

const SCREEN: Screen = {
  filename: "example-screen.csv",
  rows: 4,
  columns: { structure: "Structure (SMILES)", identifier: "Internal ID" },
  counts: { estimate: 1, below_measured_range: 1, analogues_only: 1, failed: 1 },
  entries: ENTRIES,
  csv: "rank,id\n1,RAP-002\n",
};

function row(id: string) {
  return dom.getByText(id).closest("button") as HTMLElement;
}

describe("the shortlist", () => {
  it("shows the potency only on the estimate", () => {
    render(<Shortlist screen={SCREEN} />);
    expect(within(row("RAP-002")).getByText("23 nM")).toBeInTheDocument();
    for (const id of ["PZP-014", "QX-7a", "REF-OSI"]) {
      expect(within(row(id)).queryByText(/\bnM\b/)).toBeNull();
    }
  });

  it("says plainly what each refusal is, rather than leaving a gap", () => {
    render(<Shortlist screen={SCREEN} />);
    expect(within(row("PZP-014")).getByText("below range")).toBeInTheDocument();
    expect(within(row("QX-7a")).getByText("no number")).toBeInTheDocument();
    expect(within(row("REF-OSI")).getByText("unreadable")).toBeInTheDocument();
  });

  it("never shows a zero or a blank where a potency would be", () => {
    const { container } = render(<Shortlist screen={SCREEN} />);
    for (const id of ["PZP-014", "QX-7a", "REF-OSI"]) {
      const value = row(id).querySelector(".i-val");
      expect(value?.textContent?.trim()).not.toBe("");
      expect(value?.textContent).not.toMatch(/^0( nM)?$/);
    }
    expect(container.querySelectorAll(".i-val").length).toBe(ENTRIES.length);
  });

  it("keeps a nearest analogue on every refusal that has one, and none on the unreadable row", () => {
    render(<Shortlist screen={SCREEN} />);
    expect(within(row("PZP-014")).getByText(/Tanimoto 0\.81/)).toBeInTheDocument();
    expect(within(row("QX-7a")).getByText(/Tanimoto 0\.22/)).toBeInTheDocument();
    expect(within(row("REF-OSI")).queryByText(/Tanimoto/)).toBeNull();
  });

  it("ranks only the estimates", () => {
    render(<Shortlist screen={SCREEN} />);
    expect(within(row("RAP-002")).getByText("1")).toBeInTheDocument();
    for (const id of ["PZP-014", "QX-7a", "REF-OSI"]) {
      expect(within(row(id)).getByText("—")).toBeInTheDocument();
    }
  });

  it("groups every row under its outcome and loses none", () => {
    render(<Shortlist screen={SCREEN} />);
    expect(dom.getAllByRole("button", { pressed: false }).length).toBe(ENTRIES.length - 1);
    expect(dom.getByText(/1 number, and 3 reasons/)).toBeInTheDocument();
  });

  it("offers the screen's own CSV, not one rebuilt in the browser", () => {
    render(<Shortlist screen={SCREEN} />);
    expect(dom.getByRole("button", { name: /Download the shortlist CSV/ })).toBeInTheDocument();
  });

  it("says nothing has been screened rather than showing an empty table", () => {
    render(<Shortlist screen={null} />);
    expect(dom.getByText("Nothing screened yet")).toBeInTheDocument();
    expect(dom.queryByRole("button", { name: /Download/ })).toBeNull();
  });
});
