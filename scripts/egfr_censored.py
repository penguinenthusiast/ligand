# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1", "pyyaml==6.0.3"]  # pyyaml reaches here through egfr_gate
# ///
"""Compare the cohort before and after the measured failures, and measure their reach (Plan 03).

Adding a failure to the training set only changes a prediction when that failure turns out to be
some compound's nearest measured analogue. This script answers how often that happens, for the
training cohort itself and for the held quinoxaline series, and writes the comparison.

    uv run --python 3.12 --script scripts/egfr_censored.py
"""

import csv
from collections import Counter
from io import StringIO
from pathlib import Path

from egfr_baseline import MORGAN_GENERATOR, REPORTS, predict_potency, read_compounds
from egfr_gate import load_training
from egfr_quinoxaline_holdout import DATA, HOLDOUT_DOI
from rdkit import Chem


def nearest(train: list, fingerprint) -> tuple:
    """The closest measured analogue in one cohort, and how close it is."""
    ((_, neighbor, similarity),) = predict_potency(train, [fingerprint])
    return neighbor, similarity


def holdout_fingerprints() -> list[tuple[str, str, object]]:
    with (DATA / "quinoxaline-table1.csv").open(encoding="utf-8", newline="") as stream:
        table = [row for row in csv.DictReader(stream) if row["role"] == "holdout"]
    if len(table) != 13 or {row["publication_doi"] for row in table} != {HOLDOUT_DOI}:
        raise ValueError("expected the 13 quinoxalines of the frozen holdout")
    out = []
    for row in table:
        molecule = Chem.MolFromSmiles(row["structure_smiles"])
        if molecule is None:
            raise ValueError(f"invalid structure for {row['publication_compound']}")
        label = f"{row['relation']} {float(row['ic50_nm']):,.0f} nM"
        out.append((row["publication_compound"], label, MORGAN_GENERATOR.GetFingerprint(molecule)))
    return out


def main() -> None:
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    after = load_training(ledger)
    before = [compound for compound in after if not compound.censored]
    failures = [compound for compound in after if compound.censored]
    if not failures:
        raise ValueError("the cohort holds no measured failure; nothing to compare")

    rows = []
    # Each training compound is hidden in turn, so it cannot be its own nearest analogue.
    for compound in before:
        others = [c for c in before if c.parent_id != compound.parent_id]
        with_limits = [c for c in after if c.parent_id != compound.parent_id]
        old, old_similarity = nearest(others, compound.fingerprint)
        new, new_similarity = nearest(with_limits, compound.fingerprint)
        rows.append(
            {
                "set": "training (leave-one-out)",
                "compound": compound.parent_id,
                "label": f"= {compound.ic50_nm} nM",
                "nearest_before": old.parent_id,
                "tanimoto_before": f"{old_similarity:.8f}",
                "nearest_after": new.parent_id,
                "tanimoto_after": f"{new_similarity:.8f}",
                "nearest_after_is_failure": str(new.censored).lower(),
                "changed": str(old.parent_id != new.parent_id).lower(),
            }
        )
    for name, label, fingerprint in holdout_fingerprints():
        old, old_similarity = nearest(before, fingerprint)
        new, new_similarity = nearest(after, fingerprint)
        rows.append(
            {
                "set": "quinoxaline holdout",
                "compound": name,
                "label": label,
                "nearest_before": old.parent_id,
                "tanimoto_before": f"{old_similarity:.8f}",
                "nearest_after": new.parent_id,
                "tanimoto_after": f"{new_similarity:.8f}",
                "nearest_after_is_failure": str(new.censored).lower(),
                "changed": str(old.parent_id != new.parent_id).lower(),
            }
        )

    with (REPORTS / "egfr-censored-reach.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    write_report(ledger, before, after, failures, rows)
    for group in ("training (leave-one-out)", "quinoxaline holdout"):
        selected = [row for row in rows if row["set"] == group]
        reached = sum(row["nearest_after_is_failure"] == "true" for row in selected)
        changed = sum(row["changed"] == "true" for row in selected)
        print(
            f"{group:<26} {len(selected):>3} compounds, nearest analogue changed for {changed}, "
            f"is a measured failure for {reached}"
        )
    print("Wrote reports/egfr-censored-cohort.md and reports/egfr-censored-reach.csv")


def write_report(ledger: bytes, before: list, after: list, failures: list, rows: list[dict]) -> None:
    eligible = Counter(
        row["disposition"]
        for row in csv.DictReader(StringIO(ledger.decode("utf-8"), newline=""))
    )
    lines = [
        "# Measured failures in the cohort",
        "",
        "Plan 03 kept the censored measurements the audit used to discard. This report compares the",
        "cohort before and after, and measures the only route by which a failure can change a",
        "prediction: becoming some compound's nearest measured analogue.",
        "",
        "## The cohort",
        "",
        "| | Before | After |",
        "| --- | ---: | ---: |",
        f"| Training compounds | {len(before)} | {len(after)} |",
        f"| Exact values | {len(before)} | {len(before)} |",
        f"| Measured failures | 0 | {len(failures)} |",
        "",
        f"The audit now classes **{eligible['include_limit']} rows** as measured limits across the",
        "whole snapshot. Five of them are failures that passed the source review and train; one",
        "failure is in ChEMBL but absent from its paper's table, and one result below the assay's",
        "floor is recorded but never trained on. Both are held out by their review role.",
        "",
        "## Reach",
        "",
        "A failure changes nothing unless it is the closest thing to some compound.",
        "",
        "| Query set | Compounds | Nearest analogue changed | Nearest is a failure |",
        "| --- | ---: | ---: | ---: |",
    ]
    for group in ("training (leave-one-out)", "quinoxaline holdout"):
        selected = [row for row in rows if row["set"] == group]
        lines.append(
            f"| {group} | {len(selected)} "
            f"| {sum(row['changed'] == 'true' for row in selected)} "
            f"| {sum(row['nearest_after_is_failure'] == 'true' for row in selected)} |"
        )
    quinoxaline = [row for row in rows if row["set"] == "quinoxaline holdout"]
    reached = sum(row["nearest_after_is_failure"] == "true" for row in quinoxaline)
    lines.extend(
        [
            "",
            f"On the held series the five failures reach **{reached} of {len(quinoxaline)}**",
            "compounds, against 2 of 43 inside the training cohort. Plan 03 predicted they would",
            "reach almost nothing. That was right where real analogues exist and wrong where they",
            "do not, and the gap between the two numbers is the finding.",
            "",
            "Inside the cohort every compound already has a close relative, around 0.83 Tanimoto, so",
            "five distant additions change almost nothing. The quinoxalines have no close relative",
            "at all: their nearest analogue sits near 0.2 either way. At that distance which",
            "compound happens to rank first is close to arbitrary, and adding five of them flipped",
            "twelve of the thirteen. Reach is not a property of the failures; it is a symptom of",
            "having nothing similar to compare against.",
            "",
            "## What it bought",
            "",
            "The nearest-neighbor rule can now answer “inactive”, and on the held series it says so",
            "for nearly every compound. That turns all seven bound contradictions into agreements",
            "and simultaneously calls five of the six measurable compounds inactive, including one",
            "measured at 25 nM. The rule did not become better at the weak end; it moved its single",
            "guess there.",
            "",
            "The training median is unchanged, exactly as predicted: it averages exact values only,",
            "so five limits leave it where it was. One number cannot express a failure.",
            "",
            "The coverage gate still declines all thirteen quinoxalines, so none of this reaches a",
            "shortlist. The gate is what stands between a vocabulary for failure and its misuse.",
            "",
            "[Per-compound reach](egfr-censored-reach.csv) · [Benchmark](egfr-baseline.md) · "
            "[Fourth-series holdout](egfr-quinoxaline-holdout.md) · [Gate](egfr-gate.md)",
            "",
        ]
    )
    (REPORTS / "egfr-censored-cohort.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
