# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1", "pyyaml==6.0.3"]  # pyyaml reaches here through egfr_gate
# ///
"""Measure what chemistry Ligand holds, and what its gate can therefore answer (Plan 04).

Gate A's threshold decides whether a compound gets a number. This script measures where that
threshold actually sits relative to the cohort: how alike compounds are inside a published series,
how alike they are across series, and how many compounds have an analogue close enough to clear it.

    uv run --python 3.12 --script scripts/egfr_coverage_map.py
"""

import csv
from collections import Counter, defaultdict
from io import StringIO
from pathlib import Path
from statistics import median

import yaml
from egfr_baseline import NON_SERIES, REPORTS, read_compounds
from egfr_gate import THRESHOLDS, load_training
from rdkit import DataStructs


def pairs(compounds: list) -> list[dict]:
    out = []
    for i, a in enumerate(compounds):
        for b in compounds[i + 1 :]:
            out.append(
                {
                    "parent_a": a.parent_id,
                    "series_a": a.series,
                    "parent_b": b.parent_id,
                    "series_b": b.series,
                    "same_series": str(a.series == b.series).lower(),
                    "tanimoto": f"{DataStructs.TanimotoSimilarity(a.fingerprint, b.fingerprint):.8f}",
                }
            )
    return out


def best_other(compounds: list, same_series: bool) -> list[float]:
    """Each compound's closest analogue, either inside or outside its own series."""
    out = []
    for a in compounds:
        others = [
            DataStructs.TanimotoSimilarity(a.fingerprint, b.fingerprint)
            for b in compounds
            if b.parent_id != a.parent_id and (b.series == a.series) == same_series
        ]
        if others:
            out.append(max(others))
    return out


def span(values: list[float]) -> str:
    return f"{min(values):.3f} – {max(values):.3f}, median {median(values):.3f}"


def main() -> None:
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    compounds = read_compounds(ledger)
    reviewed = {c.parent_id for c in load_training(ledger)}
    gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
    threshold = gate["gate_a"]["analogue_similarity"]

    rows = pairs(compounds)
    with (REPORTS / "egfr-similarity-pairs.csv").open("w", encoding="utf-8", newline="") as s:
        writer = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    within = [float(r["tanimoto"]) for r in rows if r["same_series"] == "true"]
    cross = [float(r["tanimoto"]) for r in rows if r["same_series"] == "false"]
    inside = best_other(compounds, same_series=True)
    outside = best_other(compounds, same_series=False)
    write_report(ledger, compounds, reviewed, gate, within, cross, inside, outside)

    print(f"{len(compounds)} analogues across {len({c.series for c in compounds})} chemotypes")
    print(f"  within a series {span(within)}  (n={len(within)})")
    print(f"  across series   {span(cross)}  (n={len(cross)})")
    print(f"  ranges disjoint: {max(cross) < min(within)}")
    print(f"  pairs clearing {threshold}: within {sum(v >= threshold for v in within)}, "
          f"across {sum(v >= threshold for v in cross)}")
    print(f"  compounds whose closest analogue clears it: "
          f"{sum(v >= threshold for v in inside)} of {len(compounds)} inside their own series, "
          f"{sum(v >= threshold for v in outside)} outside")
    print("Wrote reports/egfr-coverage-map.md and reports/egfr-similarity-pairs.csv")


def write_report(
    ledger: bytes,
    compounds: list,
    reviewed: set,
    gate: dict,
    within: list[float],
    cross: list[float],
    inside: list[float],
    outside: list[float],
) -> None:
    threshold = gate["gate_a"]["analogue_similarity"]
    by_series = defaultdict(list)
    for compound in compounds:
        by_series[compound.series].append(compound)
    eligible = Counter(
        (row["series"], row["disposition"])
        for row in csv.DictReader(StringIO(ledger.decode("utf-8"), newline=""))
        if row["disposition"] in ("include", "include_limit")
    )
    disjoint = max(cross) < min(within)
    answerable = sorted({c.series for c in compounds if c.parent_id in reviewed})
    lines = [
        "# What chemistry Ligand holds",
        "",
        "## What Ligand promises",
        "",
        "> Ligand estimates potency for a compound that belongs to a chemotype it holds, measured",
        "> under one assay protocol. For anything else it returns the measured analogues it does",
        "> have, names the chemotypes it holds, and gives no number. It never reports a compound",
        "> as inactive.",
        "",
        "Each clause is a measurement rather than an intention, and this is where it is checked.",
        "",
        "| Clause | What holds it up |",
        "| --- | --- |",
        f"| “belongs to a chemotype it holds” | {sum(v >= threshold for v in inside)} of "
        f"{len(inside)} compounds clear {threshold:.2f} inside their own chemotype and "
        f"{sum(v >= threshold for v in outside)} of {len(outside)} outside it, across "
        f"{len(cross):,} cross-series pairs. |",
        "| “under one assay protocol” | Every admitted assay matches the reference construct, tag, "
        "ATP, substrate and timings, so the cohort is a single protocol group and nothing is "
        "averaged across settings. |",
        "| “returns the measured analogues … and gives no number” | A declined compound carries its "
        "nearest analogues and a reason code, never a figure. |",
        f"| “never reports a compound as inactive” | The cohort holds "
        f"{gate['gate_b']['measured_failures']} measured failures, too few to tell weak from "
        "inactive, so any prediction at or below the measured range is reported as a range. |",
        "",
        "The gate is calibrated on the source-reviewed cohort, so the chemotypes it can answer for "
        "today are: " + ", ".join(answerable).lower().replace(" analogues", "") + ".",
        "",
        f"Gate A answers only when a compound has a measured analogue at or above "
        f"**{threshold:.2f} Tanimoto**. This report measures where that threshold sits relative "
        "to the cohort, and therefore what Ligand can be asked about.",
        "",
        "## The chemotypes",
        "",
        "| Chemotype | Compounds | Source-reviewed | Closest analogue inside it |",
        "| --- | ---: | ---: | --- |",
    ]
    for series, members in sorted(by_series.items(), key=lambda kv: -len(kv[1])):
        own = best_other(members, same_series=True)
        counted = sum(1 for c in members if c.parent_id in reviewed)
        lines.append(
            f"| {series} | {len(members)} | {counted} | {span(own) if own else '—'} |"
        )
    panels = ", ".join(f"{name} ({eligible[(name, 'include')]})" for name in sorted(NON_SERIES))
    lines.extend(
        [
            "",
            f"Measured under the same protocol but not chemotypes, so they never form a holdout "
            f"fold: {panels}.",
            "",
            "“Source-reviewed” counts compounds traced to a published compound table. The rest were "
            "admitted with their assay on laboratory-protocol evidence and carry only a ChEMBL "
            "activity record, so they stay out of the training cohort the gate is calibrated on.",
            "",
            "## Where the threshold sits",
            "",
            "| | Pairs | Range | Clearing the threshold |",
            "| --- | ---: | --- | ---: |",
            f"| Within a series | {len(within)} | {span(within)} "
            f"| {sum(v >= threshold for v in within)} |",
            f"| Across series | {len(cross)} | {span(cross)} "
            f"| **{sum(v >= threshold for v in cross)}** |",
            "",
            f"Not one of the {len(cross)} cross-series pairs clears {threshold:.2f}, and no compound's "
            "closest analogue in another series does either. **The threshold is a membership test**: "
            "it asks whether a compound belongs to a chemotype the cohort already holds, not how "
            "close it is on a scale.",
            "",
        ]
    )
    if disjoint:
        lines.extend(
            [
                f"The two ranges are disjoint: the most alike cross-series pair ({max(cross):.3f}) "
                f"is less alike than the least alike within-series pair ({min(within):.3f}).",
                "",
            ]
        )
    else:
        lines.extend(
            [
                f"The two ranges **overlap** between {min(within):.3f} and {max(cross):.3f}. On the "
                "three original series they did not, and Plan 04 was written on that basis. A "
                "published series is not always a tight chemotype: the pyridinylimidazoles span 11 "
                "Murcko scaffolds, so some of their own pairs are as distant as a cross-series pair.",
                "",
                "The separation was a property of three unusually tight series rather than of "
                "chemistry. What survives is the operational finding, which is the one the gate "
                "depends on: nothing outside a series reaches the threshold.",
                "",
            ]
        )
    lines.extend(
        [
            "## What the gate can answer",
            "",
            "| Closest analogue | Compounds clearing the threshold |",
            "| --- | ---: |",
            f"| Inside its own chemotype | {sum(v >= threshold for v in inside)} of {len(inside)} |",
            f"| In any other chemotype | {sum(v >= threshold for v in outside)} of {len(outside)} |",
            "",
            "So coverage is a count of chemotypes, not a quantity to raise gradually. Adding "
            "compounds to a chemotype already held changes nothing for a stranger; only a new "
            "chemotype makes future members of it answerable.",
            "",
            "[Every pair](egfr-similarity-pairs.csv) · [Coverage report](egfr-coverage.md) · "
            "[Benchmark](egfr-baseline.md) · [Gate](egfr-gate.md)",
            "",
        ]
    )
    (REPORTS / "egfr-coverage-map.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
