# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1", "pyyaml==6.0.3"]
# ///
"""Can Ligand rank? The retrospective exercise (Plan 06).

Five plans measured error. A scientist choosing compounds does not need an accurate number, they
need the right compounds at the top of the list, so this measures order instead: rank correlation
and enrichment, pooled and inside each chemotype.

Two rules about how the numbers are reported, both decided in Plan 06 before they were computed:

  - Every enrichment is printed beside its ceiling. If two thirds of a set is already potent, no
    ranking can do better than one and a half times chance, and quoting the figure alone would
    make a modest result sound strong (decision D26).
  - The per-chemotype correlations lead and the pooled one follows with its explanation. Pooling
    inflates the agreement, because part of it comes from placing a family rather than a compound,
    and a researcher is always already inside one family (decision D27).

    uv run --python 3.12 --script scripts/egfr_retrospective.py
"""

from collections import defaultdict
from statistics import mean, pstdev

import yaml
from egfr_baseline import REPORTS
from egfr_gate import THRESHOLDS, leave_one_out, load_training

# Definitions of "active", loosest first. The loosest is the conventional one and is also the least
# informative here, which is why all three are reported.
CUTS = ((7.0, "100 nM"), (7.5, "32 nM"), (8.0, "10 nM"))
TOPS = (5, 10, 20)


def pearson(xs: list[float], ys: list[float]) -> float:
    mx, my = mean(xs), mean(ys)
    numerator = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    denominator = (
        sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)
    ) ** 0.5
    return numerator / denominator if denominator else float("nan")


def spearman(xs: list[float], ys: list[float]) -> float:
    """Agreement between two orderings, with ties averaged."""

    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        out = [0.0] * len(values)
        start = 0
        while start < len(values):
            stop = start
            while stop + 1 < len(values) and values[order[stop + 1]] == values[order[start]]:
                stop += 1
            for position in range(start, stop + 1):
                out[order[position]] = (start + stop) / 2
            start = stop + 1
        return out

    return pearson(ranks(xs), ranks(ys))


def enrichment(rows: list[dict], cut: float, top: int) -> tuple[float, float, int]:
    """Hits in the top `top` by prediction, the ceiling the base rate allows, and the hit count."""
    observed = [row["observed_pic50"] for row in rows]
    base = sum(1 for value in observed if value >= cut) / len(observed)
    if not base:
        return float("nan"), float("nan"), 0
    ranked = sorted(rows, key=lambda row: -row["neighbor_pic50"])[:top]
    hits = sum(1 for row in ranked if row["observed_pic50"] >= cut)
    return (hits / len(ranked)) / base, 1 / base, hits


def main() -> None:
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
    threshold = gate["gate_a"]["analogue_similarity"]
    train = load_training(ledger)
    everything = leave_one_out(train)
    # Only exact-against-exact pairs can be ranked, and only where the gate would speak at all.
    rows = [
        row
        for row in everything
        if row["neighbor_error"] is not None and row["similarity"] >= threshold
    ]

    by_series = defaultdict(list)
    for row in rows:
        by_series[row["series"]].append(row)

    write_report(everything, rows, by_series, threshold)
    print(f"leave-one-out: {len(everything)} compounds, {len(rows)} the gate answers and can rank")
    for series, group in sorted(by_series.items(), key=lambda kv: -len(kv[1])):
        observed = [r["observed_pic50"] for r in group]
        predicted = [r["neighbor_pic50"] for r in group]
        print(
            f"  {series.replace(' analogues', ''):<28} n={len(group):>2}  "
            f"Spearman {spearman(predicted, observed):+.3f}  "
            f"MAE {mean(r['neighbor_error'] for r in group):.3f}"
        )
    print(
        f"  {'pooled (flattered, see report)':<28} n={len(rows):>2}  "
        f"Spearman {spearman([r['neighbor_pic50'] for r in rows], [r['observed_pic50'] for r in rows]):+.3f}"
    )
    print("Wrote reports/egfr-retrospective.md")


def write_report(everything: list[dict], rows: list[dict], by_series: dict, threshold: float) -> None:
    observed = [row["observed_pic50"] for row in rows]
    predicted = [row["neighbor_pic50"] for row in rows]
    pooled = spearman(predicted, observed)
    within = {
        series: spearman(
            [r["neighbor_pic50"] for r in group], [r["observed_pic50"] for r in group]
        )
        for series, group in by_series.items()
    }
    ordered = sorted(by_series.items(), key=lambda kv: -len(kv[1]))

    lines = [
        "# Can Ligand rank?",
        "",
        "A scientist choosing compounds does not need an accurate potency, they need the right",
        "compounds at the top of the list. Five plans measured error; this measures order.",
        "",
        f"Leave-one-out over the {len(everything)} compounds of the source-reviewed cohort. A",
        "compound can be ranked only if its label and its prediction are both exact values, and",
        f"only if the gate would answer for it at all, which leaves **{len(rows)}**.",
        "",
        "## Inside a chemotype, which is where a researcher stands",
        "",
        "| Chemotype | Compounds | Spearman | Mean error (pIC50) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for series, group in ordered:
        lines.append(
            f"| {series.replace(' analogues', '')} | {len(group)} | {within[series]:+.3f} "
            f"| {mean(r['neighbor_error'] for r in group):.3f} |"
        )
    lines.extend(
        [
            "",
            f"**Pooled across all three: {pooled:+.3f}** — and that figure flatters by about a",
            "third. Part of the agreement in a pooled list comes from placing a *family* correctly",
            "rather than a *compound*, and families differ in average potency. A researcher is",
            "always already inside one family, so the per-chemotype figures above are the ones",
            "that describe what they would experience.",
            "",
            "The per-family correlations are weak to moderate. The order is informative rather than",
            "reliable, which is worth saying plainly: Ligand's value is mostly that it refuses what",
            "it cannot support and shows the measured analogues behind what it does say. The",
            "ranking is a modest bonus on top of that.",
            "",
            "## Enrichment, with the ceiling it is measured against",
            "",
            "If two thirds of a set is already potent, picking at random puts potent compounds on",
            "top two thirds of the time, and no ranking can beat chance by more than one and a",
            "half times. Every enrichment below is printed beside that ceiling.",
            "",
            "| Active means | Base rate | Ceiling | "
            + " | ".join(f"Top {top}" for top in TOPS)
            + " |",
            "| --- | ---: | ---: | " + " | ".join("---:" for _ in TOPS) + " |",
        ]
    )
    for cut, label in CUTS:
        base = sum(1 for value in observed if value >= cut) / len(observed)
        cells = []
        for top in TOPS:
            value, ceiling, hits = enrichment(rows, cut, top)
            cells.append(f"{value:.2f}× ({hits}/{min(top, len(rows))})")
        lines.append(
            f"| ≤ {label} | {base:.0%} | {1 / base:.2f}× | " + " | ".join(cells) + " |"
        )
    lines.extend(
        [
            "",
            "At ≤ 100 nM the ceiling is low and the result sits on it, which looks like a perfect",
            "score and proves little: the cohort is mostly potent compounds because published",
            "medicinal chemistry is mostly potent compounds. At ≤ 10 nM the base rate falls, the",
            "ceiling rises, and the result stays above chance with room to have failed. That is the",
            "one to quote.",
            "",
            "## Where the order goes wrong",
            "",
            "| Chemotype | Compound | Measured | Predicted from | Tanimoto | Error (pIC50) |",
            "| --- | --- | ---: | --- | ---: | ---: |",
        ]
    )
    for series, group in ordered:
        worst = sorted(group, key=lambda row: -row["neighbor_error"])[:2]
        for row in worst:
            lines.append(
                f"| {series.replace(' analogues', '')} | {row['parent_id']} "
                f"| {10 ** (9 - row['observed_pic50']):.4g} nM | {row['neighbor_parent_id']} "
                f"| {row['similarity']:.3f} | {row['neighbor_error']:.3f} |"
            )
    lines.extend(
        [
            "",
            f"Observed potency across these {len(rows)} compounds spans "
            f"{10 ** (9 - max(observed)):.3g} nM to {10 ** (9 - min(observed)):.0f} nM, with a "
            f"standard deviation of {pstdev(observed):.2f} pIC50. An error of 1.0 is a tenfold",
            "miss, so the largest misses above are real but not wild.",
            "",
            "## What this does and does not show",
            "",
            "Leave-one-out answers: given everything else the cohort has measured, could Ligand",
            "have called this compound? That is a fair question, and it is the one the gate's",
            "promise rests on, since the gate only answers when a close measured analogue exists.",
            "",
            "It is **not** a test of generalisation to new chemistry. That question was answered by",
            "the quinoxaline series, which the gate declined entirely, and by the measurement that",
            "no cross-chemotype pair in the cohort reaches the gate's threshold. Nothing here",
            "contradicts that, and no number on this page should be read as a claim about a",
            "chemotype Ligand does not hold.",
            "",
            f"Gate threshold {threshold:.2f} Tanimoto · "
            "[Coverage map](egfr-coverage-map.md) · [Benchmark](egfr-baseline.md) · "
            "[Gate](egfr-gate.md)",
            "",
        ]
    )
    (REPORTS / "egfr-retrospective.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
