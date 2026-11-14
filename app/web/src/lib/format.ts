import type { Entry, Outcome } from "./api";

export const OUTCOME_LABEL: Record<Outcome, string> = {
  estimate: "Estimate",
  below_measured_range: "At or below the measured range",
  analogues_only: "Analogues only",
  failed: "Never became a compound",
};

export const OUTCOME_COLOR: Record<Outcome, string> = {
  estimate: "var(--amber)",
  below_measured_range: "var(--contour)",
  analogues_only: "var(--muted)",
  failed: "var(--fail)",
};

export const OUTCOME_NOTE: Record<Outcome, string> = {
  estimate:
    "A measured analogue inside a chemotype Ligand holds, above the threshold. The figure is that analogue's own measurement, and it is named.",
  below_measured_range:
    "The closest analogue was itself measured as inactive. Ligand reports the range and will not turn a bound into a value.",
  analogues_only:
    "Nothing is close enough. You get the nearest measured compounds and their distances, and you judge the gap.",
  failed:
    "A name, a truncated string, an empty cell. Each is reported with its own reason rather than dropped from the count.",
};

export const ORDER: Outcome[] = ["estimate", "below_measured_range", "analogues_only", "failed"];

/** nM at the precision the measurement justifies — never more digits than were measured. */
export function nanomolar(value: number): string {
  if (value >= 1000) return `${Math.round(value).toLocaleString("en-GB")} nM`;
  if (value >= 10) return `${Math.round(value)} nM`;
  return `${Number(value.toPrecision(2))} nM`;
}

export function headline(entry: Entry): string {
  switch (entry.outcome) {
    case "estimate":
      return nanomolar(entry.estimate_nm);
    case "below_measured_range":
      return "below range";
    case "analogues_only":
      return "no number";
    case "failed":
      return "unreadable";
  }
}

/** The one-line reason, written for a person rather than a log. */
export function plainReason(entry: Entry): string {
  if (entry.outcome === "failed") {
    const reasons: Record<string, string> = {
      looks_like_a_name: "looks like a compound name; Ligand does not resolve names",
      unparseable: "not valid SMILES, InChI or a ChEMBL id",
      empty: "no structure was given for this row",
    };
    return reasons[entry.reason] ?? entry.reason.replace(/_/g, " ");
  }
  if (entry.outcome === "estimate") {
    return `borrowed from ${entry.nearest_analogue}${entry.chemotype ? `, ${entry.chemotype.toLowerCase()}` : ""}`;
  }
  if (entry.outcome === "below_measured_range") {
    return `${entry.nearest_analogue} was itself measured as inactive`;
  }
  return `nearest measured compound is ${entry.nearest_analogue}`;
}
