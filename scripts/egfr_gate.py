# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1", "pyyaml==6.0.3"]
# ///
"""Fit and apply Ligand's coverage gate (Plan 02).

The gate decides whether Ligand reports a potency estimate at all. It has two parts:

  Gate A, analogue support. Report a number only when the compound has a measured analogue at or
  above a similarity threshold. The threshold is fitted by leave-one-out inside the training cohort,
  which spans close pairs as well as distant ones, unlike the series holdouts.

  Gate B, measured range. The cohort contains no measured inactive compound, so an estimate at or
  below the weakest measurement is reported as "at or below the measured range", never as a figure.

Two modes, deliberately separate so that the thresholds are frozen before any test set is scored:

    uv run --python 3.12 --script scripts/egfr_gate.py calibrate
    uv run --python 3.12 --script scripts/egfr_gate.py apply

`calibrate` reads the training cohort only and writes the error curve. The thresholds file is then
written by hand from that curve and committed. `apply` reads the frozen file and scores the held
quinoxaline series once; it never refits.
"""

import argparse
import csv
import sys
from hashlib import sha256
from io import StringIO
from math import isfinite, log10
from pathlib import Path
from statistics import mean

import yaml
from egfr_baseline import (
    MORGAN_GENERATOR,
    REPORTS,
    compare,
    predict_potency,
    read_compounds,
)
from egfr_quinoxaline_holdout import DATA, HOLDOUT_DOI
from rdkit import Chem

THRESHOLDS = DATA / "gate-thresholds.yaml"

# Pre-registered in Plan 02 before any threshold was computed, and not changed afterwards.
# A candidate threshold is accepted only if enough compounds sit above it for the error to mean
# anything, and if their error is small enough for the estimate to be worth reporting. An absolute
# error of 1.0 pIC50 is a tenfold error in IC50, which is the loosest bar worth calling useful.
GRID = [round(0.20 + 0.05 * step, 2) for step in range(16)]
MIN_SUPPORT = 10
TARGET_MAE = 1.0


def load_training(ledger: bytes) -> list:
    """The 43 analogues with publication provenance, as the fourth-series holdout defines them."""
    compounds = read_compounds(ledger)
    with (DATA / "publication-review.csv").open(encoding="utf-8", newline="") as stream:
        roles = {row["activity_id"]: row["cohort_role"] for row in csv.DictReader(stream)}
    missing = {compound.activity_id for compound in compounds} - roles.keys()
    if missing:
        raise ValueError(f"no publication review for {', '.join(sorted(missing))}")
    train = [c for c in compounds if roles[c.activity_id] == "training"]
    exact = sum(1 for compound in train if not compound.censored)
    if (len(train), exact) != (48, 43):
        raise ValueError(
            f"expected 43 exact analogues and 5 measured limits, found {exact} and "
            f"{len(train) - exact}"
        )
    return train


def leave_one_out(train: list) -> list[dict]:
    """Hide one compound at a time and predict it from the other 42."""
    rows = []
    for index, compound in enumerate(train):
        others = [c for position, c in enumerate(train) if position != index]
        ((training_median, neighbor, similarity),) = predict_potency(
            others, [compound.fingerprint]
        )
        median_outcome, median_error = compare(
            training_median, False, compound.pic50, compound.censored
        )
        neighbor_outcome, neighbor_error = compare(
            neighbor.pic50, neighbor.censored, compound.pic50, compound.censored
        )
        rows.append(
            {
                "parent_id": compound.parent_id,
                "series": compound.series,
                "censored": compound.censored,
                "observed_pic50": compound.pic50,
                "median_pic50": training_median,
                "neighbor_pic50": neighbor.pic50,
                "neighbor_parent_id": neighbor.parent_id,
                "neighbor_series": neighbor.series,
                "neighbor_censored": neighbor.censored,
                "similarity": similarity,
                "median_outcome": median_outcome,
                "neighbor_outcome": neighbor_outcome,
                "median_error": median_error,
                "neighbor_error": neighbor_error,
            }
        )
    return rows


def sweep(rows: list[dict]) -> list[dict]:
    """Error above and below each candidate threshold."""
    # Only pairs of exact values carry an error, so the curve is fitted on those. A limit in the
    # cohort can still become someone's nearest analogue, which removes that row from the curve.
    scored = [row for row in rows if row["neighbor_error"] is not None]
    results = []
    for threshold in GRID:
        above = [row for row in scored if row["similarity"] >= threshold]
        below = [row for row in scored if row["similarity"] < threshold]
        results.append(
            {
                "threshold": threshold,
                "n_above": len(above),
                "neighbor_mae_above": mean(r["neighbor_error"] for r in above) if above else None,
                "median_mae_above": (
                    mean(r["median_error"] for r in above if r["median_error"] is not None)
                    if any(r["median_error"] is not None for r in above)
                    else None
                ),
                "neighbor_mae_below": mean(r["neighbor_error"] for r in below) if below else None,
            }
        )
    return results


def choose_threshold(curve: list[dict], support_floor: float) -> dict | None:
    """The lowest admissible threshold meeting the pre-registered bars, or None.

    Amended after the first calibration run, using training data only. A candidate below the lowest
    similarity leave-one-out actually produced selects every compound and reports their error, which
    is evidence about close analogues rather than about that threshold. Only candidates inside the
    observed range can be supported by this cohort, so the others are skipped. The amendment changes
    no decision on the held series, where every compound sits below 0.3 either way.
    """
    for row in curve:
        if row["threshold"] < support_floor:
            continue
        if (
            row["n_above"] >= MIN_SUPPORT
            and row["neighbor_mae_above"] is not None
            and row["neighbor_mae_above"] <= TARGET_MAE
        ):
            return row
    return None


def write_calibration(ledger: bytes, train: list, rows: list[dict], curve: list[dict]) -> None:
    scored = [row for row in rows if row["neighbor_error"] is not None]
    support_floor = min(row["similarity"] for row in scored)
    chosen = choose_threshold(curve, support_floor)
    pooled_neighbor = mean(row["neighbor_error"] for row in scored)
    pooled_median = mean(
        row["median_error"] for row in rows if row["median_error"] is not None
    )
    # The floor is the weakest measured VALUE. A limit sits below its bound rather than at it,
    # so letting one set the floor would read "weaker than 10 uM" as "exactly 10 uM" (D12).
    exact = [compound for compound in train if not compound.censored]
    failures = [compound for compound in train if compound.censored]
    floor = min(compound.pic50 for compound in exact)
    ceiling = max(compound.pic50 for compound in exact)
    lines = [
        "# Coverage gate calibration",
        "",
        "## Method",
        "",
        f"Each of the {len(rows)} training analogues is hidden in turn and predicted from the "
        f"other {len(rows) - 1}, so the nearest measured analogue is often in the same chemical",
        "series. That spans a much wider range of similarity than the series holdouts, where every",
        "neighbor is in another series.",
        "",
        "The acceptance rule was fixed in Plan 02 before any threshold was computed: take the lowest",
        f"candidate with at least {MIN_SUPPORT} compounds above it whose nearest-neighbor mean",
        f"absolute error is at most {TARGET_MAE:.1f} pIC50. An error of 1.0 pIC50 is a tenfold error",
        "in IC50. The rule is allowed to select nothing.",
        "",
        "### One amendment, made on training data alone",
        "",
        f"Every training compound's nearest analogue is in its own series, at similarity",
        f"{support_floor:.3f} or above. Nothing in this cohort sits below that, so every candidate",
        "threshold under it selects all 43 compounds and reports the same error. That number is",
        "evidence about close analogues, not about the threshold wearing its label, and the original",
        "rule would have returned the lowest grid point on the strength of it.",
        "",
        "Candidates below the observed range are therefore skipped. The amendment reads only training",
        "data, and it changes no decision on the held series, where every compound falls below 0.3",
        "under either version. The rows it excludes are marked in the table.",
        "",
        "## Leave-one-out error against nearest-analogue similarity",
        "",
        "| Threshold | Within the evidence | Compounds above | Neighbor MAE above | Median MAE above | Neighbor MAE below |",
        "| ---: | :---: | ---: | ---: | ---: | ---: |",
    ]

    def cell(value: float | None) -> str:
        return "—" if value is None else f"{value:.3f}"

    for row in curve:
        lines.append(
            f"| {row['threshold']:.2f} | {'yes' if row['threshold'] >= support_floor else 'no'} "
            f"| {row['n_above']} | {cell(row['neighbor_mae_above'])} "
            f"| {cell(row['median_mae_above'])} | {cell(row['neighbor_mae_below'])} |"
        )
    lines.extend(
        [
            f"| none | — | {len(scored)} | {pooled_neighbor:.3f} | {pooled_median:.3f} | — |",
            "",
            "## Outcome",
            "",
        ]
    )
    if chosen:
        lines.extend(
            [
                f"**Gate A threshold: {chosen['threshold']:.2f}.** "
                f"{chosen['n_above']} of {len(rows)} leave-one-out compounds sit at or above it, "
                f"with a nearest-neighbor MAE of {chosen['neighbor_mae_above']:.3f} pIC50 against "
                f"{pooled_neighbor:.3f} for the whole cohort.",
                "",
                "This threshold is the edge of the evidence, not an optimum. Inside the range the",
                "cohort covers, error does not fall as similarity rises: it is flat and then slightly",
                "worse at the top, which agrees with the finding in Plan 02 that closeness does not",
                "predict accuracy. What the cohort does show is that compounds with an analogue this",
                "close are predicted to about 0.65 pIC50, and it shows nothing at all below.",
                "",
                "A compound whose nearest measured analogue falls below this similarity gets no",
                "numeric estimate. It is reported with its measured analogues instead.",
            ]
        )
    else:
        lines.extend(
            [
                "**No threshold met the rule.** No candidate had both enough support and a mean",
                f"absolute error at or below {TARGET_MAE:.1f} pIC50, so there is no similarity level",
                "at which this cohort supports a numeric estimate. Under decision D8, Ligand reports",
                "measured analogues and gives no potency figure.",
            ]
        )
    lines.extend(
        [
            "",
            "## Gate B, the measured range",
            "",
            f"The cohort's {len(exact)} exact values span pIC50 {floor:.2f} to {ceiling:.2f}, "
            f"that is {10 ** (9 - ceiling):.3g} nM to {10 ** (9 - floor):.0f} nM. Beneath them sit "
            f"**{len(failures)} compounds measured as inactive** up to 10 uM (Plan 03), which is "
            "all the evidence there is about the weak end.",
            "",
            "An estimate at or below the weakest exact measurement, and any prediction that is "
            "itself a limit, is reported as being at or below the measured range rather than as a "
            "figure. Five failures are too few to tell a weak compound from an inactive one, so "
            "the gate states the range rather than relaxing. This gate needs no fitting.",
            "",
            "## Every leave-one-out prediction",
            "",
            "| Parent | Series | Observed pIC50 | Nearest analogue | Its series | Tanimoto | Neighbor error | Median error |",
            "| --- | --- | ---: | --- | --- | ---: | ---: | ---: |",
        ]
    )
    for row in sorted(rows, key=lambda r: -r["similarity"]):
        observed = ("< " if row["censored"] else "") + f"{row['observed_pic50']:.2f}"
        neighbor = row["neighbor_parent_id"] + (" (limit)" if row["neighbor_censored"] else "")

        def cell(value: float | None, outcome: str) -> str:
            return f"{value:.3f}" if value is not None else outcome

        lines.append(
            f"| {row['parent_id']} | {row['series'].replace(' analogues', '')} "
            f"| {observed} | {neighbor} "
            f"| {row['neighbor_series'].replace(' analogues', '')} | {row['similarity']:.3f} "
            f"| {cell(row['neighbor_error'], row['neighbor_outcome'])} "
            f"| {cell(row['median_error'], row['median_outcome'])} |"
        )
    lines.extend(
        [
            "",
            "No system was re-run to produce this report, and no test compound was read.",
            "",
            "[Gate script](../scripts/egfr_gate.py) · [Frozen thresholds](../data/egfr-cohort/gate-thresholds.yaml)",
            "",
            f"Input ledger SHA-256 `{sha256(ledger).hexdigest()}`",
            "",
        ]
    )
    (REPORTS / "egfr-gate-calibration.md").write_text("\n".join(lines), encoding="utf-8")


def calibrate() -> int:
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    train = load_training(ledger)
    rows = leave_one_out(train)
    curve = sweep(rows)
    write_calibration(ledger, train, rows, curve)
    chosen = choose_threshold(
        curve,
        min(row["similarity"] for row in rows if row["neighbor_error"] is not None),
    )
    scored = [row for row in rows if row["neighbor_error"] is not None]
    print(f"Leave-one-out predictions: {len(rows)} ({len(scored)} scored as an error)")
    print(
        f"Similarity range: {min(r['similarity'] for r in scored):.3f} "
        f"to {max(r['similarity'] for r in scored):.3f}"
    )
    print(f"Pooled neighbor MAE: {mean(r['neighbor_error'] for r in scored):.3f}")
    if chosen:
        print(
            f"Proposed Gate A threshold: {chosen['threshold']:.2f} "
            f"({chosen['n_above']} compounds, MAE {chosen['neighbor_mae_above']:.3f})"
        )
    else:
        print("Proposed Gate A threshold: none met the pre-registered rule")
    exact = [compound for compound in train if not compound.censored]
    print(
        f"Measured range (exact values): pIC50 {min(c.pic50 for c in exact):.2f} to "
        f"{max(c.pic50 for c in exact):.2f}; "
        f"{len(train) - len(exact)} compounds measured as inactive below it"
    )
    print("Wrote reports/egfr-gate-calibration.md")
    return 0


def load_holdout(train: list) -> list[dict]:
    """The 13 quinoxalines, with predictions cross-checked against the committed holdout run."""
    with (DATA / "quinoxaline-table1.csv").open(encoding="utf-8", newline="") as stream:
        table = [row for row in csv.DictReader(stream) if row["role"] == "holdout"]
    if len(table) != 13 or {row["publication_doi"] for row in table} != {HOLDOUT_DOI}:
        raise ValueError("expected the 13 quinoxalines of the frozen holdout")
    fingerprints = []
    for row in table:
        molecule = Chem.MolFromSmiles(row["structure_smiles"])
        if molecule is None or len(Chem.GetMolFrags(molecule)) != 1:
            raise ValueError(f"invalid structure for {row['publication_compound']}")
        fingerprints.append(MORGAN_GENERATOR.GetFingerprint(molecule))

    with (REPORTS / "egfr-quinoxaline-predictions.csv").open(encoding="utf-8", newline="") as s:
        committed = {row["publication_compound"]: row for row in csv.DictReader(s)}
    rows = []
    for source, (training_median, neighbor, similarity) in zip(
        table, predict_potency(train, fingerprints), strict=True
    ):
        label = source["publication_compound"]
        reference = committed[label]
        if (
            reference["neighbor_parent_id"] != neighbor.parent_id
            or f"{similarity:.8f}" != reference["neighbor_tanimoto"]
        ):
            raise ValueError(f"predictions for {label} differ from the committed holdout run")
        reported = float(source["ic50_nm"])
        if not isfinite(reported) or reported <= 0:
            raise ValueError(f"invalid source concentration for {label}")
        rows.append(
            {
                "label": label,
                "relation": source["relation"],
                "reported_ic50_nm": source["ic50_nm"],
                "reference_pic50": 9 - log10(reported),
                "censored": source["relation"] != "=",
                "median_pic50": training_median,
                "median_censored": False,
                "neighbor_pic50": neighbor.pic50,
                "neighbor_censored": neighbor.censored,
                "neighbor_parent_id": neighbor.parent_id,
                "neighbor_chemotype": neighbor.series,
                "similarity": similarity,
            }
        )
    return rows


def decide(row: dict, baseline: str, gate: dict) -> tuple[str, str]:
    """One compound, one baseline: the outcome and the reason behind it."""
    threshold = gate["gate_a"]["analogue_similarity"]
    if threshold is None or row["similarity"] < threshold:
        return "analogues_only", gate["gate_a"]["decline_reason"]
    if (
        row.get(f"{baseline}_censored", False)
        or row[f"{baseline}_pic50"] <= gate["gate_b"]["measured_floor_pic50"]
    ):
        return "below_measured_range", gate["gate_b"]["decline_reason"]
    return "estimate", "analogue_support"


def score(rows: list[dict], baseline: str, gate: dict) -> dict:
    answered = [r for r in rows if decide(r, baseline, gate)[0] == "estimate"]
    outcomes = [
        compare(
            r[f"{baseline}_pic50"],
            r[f"{baseline}_censored"],
            r["reference_pic50"],
            r["censored"],
        )
        for r in answered
    ]
    errors = [value for outcome, value in outcomes if outcome == "error"]
    return {
        "answered": len(answered),
        "total": len(rows),
        "contradictions": sum(1 for outcome, _ in outcomes if outcome == "contradicts"),
        "bounds_answered": sum(1 for r in answered if r["censored"]),
        "mae": mean(errors) if errors else None,
        "exact_answered": len(errors),
    }


def matched_chemotype(row: dict, gate: dict) -> str:
    """The chemotype an answer came from, or empty when the gate declines.

    Membership is the whole reason Gate A allows a number, so an answer says which family it
    borrowed from and a refusal names none (decision D11).
    """
    threshold = gate["gate_a"]["analogue_similarity"]
    if threshold is None or row["similarity"] < threshold:
        return ""
    return row["neighbor_chemotype"]


def degenerate_baselines(scores: dict) -> list[str]:
    """Baselines that answered everything or nothing.

    Either extreme scores well while being useless: a gate that never speaks cannot contradict a
    bound, and one that always speaks is not a gate. Plan 02 pre-registered this as a check that
    fails the run rather than letting the zero look like a result.
    """
    return [name for name, s in scores.items() if s["answered"] in (0, s["total"])]


def apply_gate() -> int:
    gate = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    if gate["fitted_from"]["ledger_sha256"] != sha256(ledger).hexdigest():
        raise ValueError("the thresholds were fitted from a different activity ledger")
    train = load_training(ledger)
    rows = load_holdout(train)
    baselines = ("median", "neighbor")

    records = []
    for row in rows:
        record = {
            "publication_compound": row["label"],
            "relation": row["relation"],
            "reported_ic50_nm": row["reported_ic50_nm"],
            "neighbor_parent_id": row["neighbor_parent_id"],
            "neighbor_chemotype": row["neighbor_chemotype"],
            "neighbor_tanimoto": f"{row['similarity']:.8f}",
            "matched_chemotype": matched_chemotype(row, gate),
        }
        for baseline in baselines:
            outcome, reason = decide(row, baseline, gate)
            record[f"{baseline}_outcome"] = outcome
            record[f"{baseline}_reason"] = reason
            record[f"{baseline}_prediction_nm"] = (
                f"{10 ** (9 - row[f'{baseline}_pic50']):.8g}" if outcome == "estimate" else ""
            )
        records.append(record)
    with (REPORTS / "egfr-gate-decisions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

    scores = {baseline: score(rows, baseline, gate) for baseline in baselines}
    loo = leave_one_out(train)
    threshold = gate["gate_a"]["analogue_similarity"]
    train_cover = (
        sum(r["similarity"] >= threshold for r in loo) if threshold is not None else 0
    )
    degenerate = degenerate_baselines(scores)
    write_gate_report(gate, rows, scores, loo, train_cover, degenerate, train)

    for baseline in baselines:
        s = scores[baseline]
        mae = "—" if s["mae"] is None else f"{s['mae']:.3f}"
        print(
            f"{baseline:>8}: answered {s['answered']}/{s['total']}, "
            f"contradictions {s['contradictions']}/{s['bounds_answered']}, MAE {mae}"
        )
    print(f"Training coverage at the same threshold: {train_cover}/{len(loo)}")
    print("Wrote reports/egfr-gate-decisions.csv and reports/egfr-gate.md")
    if degenerate:
        print(
            f"DEGENERATE: {', '.join(degenerate)} answered all or none of the held series. "
            "The gate earns no credit on this set; see the report.",
            file=sys.stderr,
        )
        return 1
    return 0


def write_gate_report(
    gate: dict,
    rows: list[dict],
    scores: dict,
    loo: list[dict],
    train_cover: int,
    degenerate: list[str],
    train: list,
) -> None:
    threshold = gate["gate_a"]["analogue_similarity"]
    shown = "none" if threshold is None else f"{threshold:.2f}"
    held = sorted({compound.series for compound in train})
    lines = [
        "# Coverage gate on the held quinoxaline series",
        "",
        "## What Ligand promises",
        "",
        "Ligand estimates potency for a compound that belongs to a chemotype it holds, measured",
        "under one assay protocol. For anything else it returns the measured analogues it does",
        "have, names the chemotypes it holds, and gives no number. It never reports a compound as",
        "inactive.",
        "",
        f"The gate is calibrated on {len(train)} compounds in {len(held)} chemotypes: "
        + ", ".join(held).lower().replace(" analogues", "")
        + ". A fourth, the pyridinylimidazoles, is in the cohort but carries no publication "
        "compound number, so it does not train and the gate cannot answer for it.",
        "",
        f"Thresholds frozen on {gate['frozen_on']} from the training cohort alone, then applied once",
        "to the 13 quinoxalines. No threshold was refitted after seeing this series.",
        "",
        f"- Gate A, analogue support: **{shown}** Tanimoto against the {len(train)} measured "
        "analogues of the source-reviewed cohort.",
        f"- Gate B, measured range: floor pIC50 **{gate['gate_b']['measured_floor_pic50']:.2f}**.",
        f"- Nearest-analogue similarity across these 13 compounds: "
        f"{min(r['similarity'] for r in rows):.3f} to {max(r['similarity'] for r in rows):.3f}.",
        "",
        "## Results",
        "",
        "| Baseline | Answered | Bound contradictions | MAE when answering | Before the gate |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    before = {"median": ("7 / 7", "0.905"), "neighbor": ("7 / 7", "1.988")}
    for baseline, s in scores.items():
        mae = "—" if s["mae"] is None else f"{s['mae']:.3f}"
        was = before[baseline]
        lines.append(
            f"| {baseline} | {s['answered']} / {s['total']} | "
            f"{s['contradictions']} / {s['bounds_answered']} | {mae} | "
            f"{was[0]} contradictions, MAE {was[1]} |"
        )
    lines.extend(
        [
            "",
            f"At the same threshold, {train_cover} of {len(loo)} training compounds would have been",
            "answered on leave-one-out, so the gate is not silent everywhere; it is silent on this",
            "series, whose compounds have no close measured analogue.",
            "",
        ]
    )
    if degenerate:
        lines.extend(
            [
                "## Degeneracy check: not met",
                "",
                f"The {' and '.join(degenerate)} baseline{'s' if len(degenerate) > 1 else ''} "
                "answered all or none of the 13 compounds.",
                "A gate that never speaks cannot contradict a bound, so the zero above earns no",
                "credit on this series. The pre-registered check in Plan 02 fails the run for exactly",
                "this reason, and the script exits non-zero.",
                "",
            ]
        )
    else:
        lines.extend(["## Degeneracy check: met", "", "The gate answered some compounds and declined others.", ""])
    lines.extend(
        [
            "## Every decision",
            "",
            "| Compound | Reported | Tanimoto | Median | Nearest neighbor |",
            "| --- | ---: | ---: | --- | --- |",
        ]
    )
    for row in rows:
        cells = []
        for baseline in ("median", "neighbor"):
            outcome, _ = decide(row, baseline, gate)
            cells.append(
                f"{10 ** (9 - row[f'{baseline}_pic50']):.3g} nM"
                if outcome == "estimate"
                else outcome.replace("_", " ")
            )
        reported = (
            f"{row['relation']} {row['reported_ic50_nm']} nM"
            if row["relation"] != "="
            else f"{row['reported_ic50_nm']} nM"
        )
        lines.append(
            f"| {row['label']} | {reported} | {row['similarity']:.3f} | {cells[0]} | {cells[1]} |"
        )
    lines.extend(
        [
            "",
            "[Per-compound decisions](egfr-gate-decisions.csv) · "
            "[Calibration](egfr-gate-calibration.md) · "
            "[Fourth-series holdout](egfr-quinoxaline-holdout.md)",
            "",
        ]
    )
    (REPORTS / "egfr-gate.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("calibrate", "apply"))
    args = parser.parse_args()
    return calibrate() if args.mode == "calibrate" else apply_gate()


if __name__ == "__main__":
    raise SystemExit(main())
