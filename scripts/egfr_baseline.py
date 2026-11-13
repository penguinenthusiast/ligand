# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1"]
# ///
"""Evaluate two baselines on the audited wild-type EGFR series."""

import csv
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
from math import isfinite, log10
from pathlib import Path
from statistics import mean, median

from rdkit import Chem, DataStructs, rdBase
from rdkit.Chem import rdFingerprintGenerator

REPORTS = Path(__file__).resolve().parents[1] / "reports"
# Exact values and measured limits per series (Plan 03). A limit is an upper bound on potency:
# "IC50 > 10,000 nM" means the pIC50 is below 5.0, so it is a measured failure, not a value.
SERIES_COUNTS = {
    "Indazole analogues": (15, 3),
    "Pyrazolopyrimidine analogues": (23, 3),
    "Reversible aminopyrimidine analogues": (10, 0),
    "Pyridinylimidazole analogues": (28, 0),
}
# Measured under the same protocol but not chemotypes, so they never form a holdout fold: the six
# named controls, and a focused screen of diverse known inhibitors (Plan 04).
NON_SERIES = {"Reference controls": (7, 0), "Covalent screening panel": (6, 0)}
# An assay admitted on the laboratory's documented protocol rather than its own methods section
# carries the weaker reason code, so the difference stays visible downstream.
PROTOCOL_REASONS = ("egfr_reference_protocol", "lab_protocol_dissertation")
MORGAN_GENERATOR = rdFingerprintGenerator.GetMorganGenerator(
    radius=2, fpSize=2048, includeChirality=True
)


@dataclass(frozen=True)
class Compound:
    parent_id: str
    activity_id: str
    assay_id: str
    document_id: str
    series: str
    ic50_nm: str
    pic50: float
    fingerprint: DataStructs.ExplicitBitVect
    # "=" for an exact value, ">" for a measured failure, where pic50 is the bound rather than a
    # measurement and the true pIC50 lies below it. A limit is never averaged with exact values.
    relation: str = "="

    @property
    def censored(self) -> bool:
        return self.relation != "="


def compare(
    predicted: float, predicted_censored: bool, observed: float, observed_censored: bool
) -> tuple[str, float | None]:
    """Score a prediction against a label when either may be a limit rather than a value.

    A censored quantity asserts that the true pIC50 lies strictly below its bound. Only two exact
    numbers produce an absolute error; every other pairing can agree or contradict, and never
    contributes to a mean (Plan 03).
    """
    if not predicted_censored and not observed_censored:
        return "error", abs(predicted - observed)
    if predicted_censored and observed_censored:
        return "agrees", None
    if observed_censored:
        return ("agrees" if predicted < observed else "contradicts"), None
    return ("agrees" if observed < predicted else "contradicts"), None


@dataclass(frozen=True)
class Prediction:
    compound: Compound
    training_median: float
    neighbor: Compound
    similarity: float

    @property
    def median_outcome(self) -> tuple[str, float | None]:
        return compare(
            self.training_median, False, self.compound.pic50, self.compound.censored
        )

    @property
    def neighbor_outcome(self) -> tuple[str, float | None]:
        return compare(
            self.neighbor.pic50,
            self.neighbor.censored,
            self.compound.pic50,
            self.compound.censored,
        )


def read_compounds(ledger: bytes) -> list[Compound]:
    rows = [
        row
        for row in csv.DictReader(StringIO(ledger.decode("utf-8"), newline=""))
        if row["disposition"] in ("include", "include_limit")
        # A "<" row says the compound is more potent than the assay can resolve. That is neither a
        # value to average nor a failure to learn from, so it is recorded but not modelled.
        and row["relation"] != "<"
    ]
    counts = Counter(
        (row["series"], "limit" if row["relation"] == ">" else "exact") for row in rows
    )
    expected = {
        (series, kind): n
        for series, pair in {**SERIES_COUNTS, **NON_SERIES}.items()
        for kind, n in zip(("exact", "limit"), pair, strict=True)
        if n
    }
    if counts != expected:
        raise ValueError(f"cohort differs from the approved one: {dict(counts)}")

    parents, structures = set(), set()
    compounds = []
    for row in rows:
        if row["series"] in NON_SERIES:
            continue
        activity_id = row["activity_id"]
        parent = row["parent_id"]
        ic50 = float(row["value"])
        prefix = "non_exact_relation;" if row["relation"] == ">" else ""
        if (
            (row["standard_type"], row["units"]) != ("IC50", "nM")
            or row["relation"] not in ("=", ">")
            or not isfinite(ic50)
            or ic50 <= 0
            or row["reason_codes"] not in [prefix + r for r in PROTOCOL_REASONS]
        ):
            raise ValueError(f"invalid reference label for activity {activity_id}")
        molecule = Chem.MolFromSmiles(row["reported_smiles"])
        if (
            molecule is None
            or molecule.GetNumAtoms() == 0
            or len(Chem.GetMolFrags(molecule)) != 1
        ):
            raise ValueError(
                f"expected one valid molecular component for activity {activity_id}"
            )
        canonical = Chem.MolToSmiles(molecule, isomericSmiles=True)
        if not parent or parent in parents or canonical in structures:
            raise ValueError(
                f"missing or duplicate compound identity for activity {activity_id}"
            )
        parents.add(parent)
        structures.add(canonical)
        compounds.append(
            Compound(
                parent,
                activity_id,
                row["assay_id"],
                row["document_id"],
                row["series"],
                row["value"],
                9 - log10(ic50),
                MORGAN_GENERATOR.GetFingerprint(molecule),
                row["relation"],
            )
        )
    return sorted(compounds, key=lambda compound: compound.parent_id)


def predict_potency(
    train: list[Compound], fingerprints: Iterable[DataStructs.ExplicitBitVect]
) -> Iterator[tuple[float, Compound, float]]:
    # Sorting makes the lexicographically first training ID win similarity ties.
    ordered = sorted(train, key=lambda compound: compound.parent_id)
    # The median is taken over exact values only. A limit has no position on the scale to average,
    # and the median rule emits one number, so it can never express a failure (decision D13).
    training_median = median(c.pic50 for c in ordered if not c.censored)
    train_fingerprints = [compound.fingerprint for compound in ordered]
    for fingerprint in fingerprints:
        similarities = DataStructs.BulkTanimotoSimilarity(
            fingerprint, train_fingerprints
        )
        best_index = max(range(len(ordered)), key=similarities.__getitem__)
        yield training_median, ordered[best_index], similarities[best_index]


def evaluate(compounds: list[Compound]) -> dict[str, list[Prediction]]:
    folds = {}
    for series in SERIES_COUNTS:
        train = [compound for compound in compounds if compound.series != series]
        test = [compound for compound in compounds if compound.series == series]
        test_documents = {compound.document_id for compound in test}
        if len(test_documents) != 1 or test_documents & {
            row.document_id for row in train
        }:
            raise ValueError(f"expected one distinct publication for {series}")
        estimates = predict_potency(train, (compound.fingerprint for compound in test))
        folds[series] = [
            Prediction(compound, *estimate)
            for compound, estimate in zip(test, estimates, strict=True)
        ]
    return folds


def write_predictions(predictions: list[Prediction]) -> None:
    with (REPORTS / "egfr-baseline-predictions.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            (
                "held_out_series",
                "activity_id",
                "assay_id",
                "document_id",
                "parent_id",
                "relation",
                "ic50_nm",
                "observed_pic50",
                "training_median_pic50",
                "median_outcome",
                "median_abs_error",
                "neighbor_parent_id",
                "neighbor_series",
                "neighbor_relation",
                "neighbor_pic50",
                "neighbor_tanimoto",
                "neighbor_outcome",
                "neighbor_abs_error",
            )
        )
        for p in predictions:
            c = p.compound
            median_outcome, median_error = p.median_outcome
            neighbor_outcome, neighbor_error = p.neighbor_outcome
            writer.writerow(
                (
                    c.series,
                    c.activity_id,
                    c.assay_id,
                    c.document_id,
                    c.parent_id,
                    c.relation,
                    c.ic50_nm,
                    f"{c.pic50:.8f}",
                    f"{p.training_median:.8f}",
                    median_outcome,
                    "" if median_error is None else f"{median_error:.8f}",
                    p.neighbor.parent_id,
                    p.neighbor.series,
                    p.neighbor.relation,
                    f"{p.neighbor.pic50:.8f}",
                    f"{p.similarity:.8f}",
                    neighbor_outcome,
                    "" if neighbor_error is None else f"{neighbor_error:.8f}",
                )
            )


def split(predictions: list[Prediction], which: str) -> tuple[list[float], Counter]:
    """Absolute errors from exact-against-exact pairs, and a tally of every outcome."""
    outcomes = [getattr(p, f"{which}_outcome") for p in predictions]
    return (
        [value for outcome, value in outcomes if outcome == "error"],
        Counter(outcome for outcome, _ in outcomes),
    )


def write_report(ledger: bytes, folds: dict[str, list[Prediction]]) -> None:
    all_predictions = [p for fold in folds.values() for p in fold]
    lines = [
        "# Exploratory wild-type EGFR baseline",
        "",
        "## Method",
        "",
        "Each fold holds out one reviewed chemical series and trains on the other two. The 48",
        "analogues come from three publications that share a research group and use the same",
        "reviewed wild-type EGFR protocol. Six reference controls stay in the assay audit.",
        "",
        "Both baselines use `pIC50 = 9 − log10(IC50 in nM)`. The median assigns every test",
        "compound the median training pIC50. The nearest-neighbor baseline copies the pIC50 of",
        "the training compound with the highest Tanimoto similarity (shared fingerprint bits",
        "divided by the union). Ties go to the lexicographically first ChEMBL parent ID.",
        "",
        f"RDKit {rdBase.rdkitVersion} parses the reported SMILES and computes 2,048-bit Morgan",
        "fingerprints with radius 2 and chirality enabled. The run checks parent IDs and",
        "canonical isomeric SMILES for duplicates. The settings are fixed across folds.",
        "",
        "## Holdout errors",
        "",
        "Mean absolute error (MAE) is in pIC50 units. An absolute error of 1.0 corresponds",
        "to a tenfold difference in IC50 for an individual compound.",
        "",
        "A limit never enters a mean. Where the label or the prediction is a bound, the pair can",
        "only agree or contradict, and those counts are reported separately below.",
        "",
        "| Held-out series | Train | Test | Exact pairs | Median MAE | Neighbor MAE | Median Tanimoto |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for series, predictions in folds.items():
        median_errors, _ = split(predictions, "median")
        neighbor_errors, _ = split(predictions, "neighbor")
        lines.append(
            f"| {series} | {len(all_predictions) - len(predictions)} | {len(predictions)} | "
            f"{len(median_errors)} | "
            f"{mean(median_errors):.3f} | "
            f"{mean(neighbor_errors):.3f} | "
            f"{median(p.similarity for p in predictions):.3f} |"
        )
    pooled_median, median_tally = split(all_predictions, "median")
    pooled_neighbor, neighbor_tally = split(all_predictions, "neighbor")
    lines.extend(
        [
            f"| Pooled | — | {len(all_predictions)} | {len(pooled_median)} | "
            f"{mean(pooled_median):.3f} | "
            f"{mean(pooled_neighbor):.3f} | "
            f"{median(p.similarity for p in all_predictions):.3f} |",
            "",
            "### Measured failures",
            "",
            "Pairs where the label, the prediction or both is a limit. The median rule emits one",
            "number and so can never predict a failure; the nearest-neighbor rule predicts one",
            "whenever its closest measured analogue is itself a failure.",
            "",
            "| Baseline | Exact pairs | Agrees | Contradicts |",
            "| --- | ---: | ---: | ---: |",
            f"| Training median | {median_tally['error']} | {median_tally['agrees']} "
            f"| {median_tally['contradicts']} |",
            f"| Nearest neighbor | {neighbor_tally['error']} | {neighbor_tally['agrees']} "
            f"| {neighbor_tally['contradicts']} |",
            "",
            "### Largest nearest-neighbor miss per series",
            "",
            "| Held-out parent | Measured IC50 (nM) | Neighbor parent | Neighbor IC50 (nM) "
            "| Tanimoto | Absolute pIC50 error |",
            "| --- | ---: | --- | ---: | ---: | ---: |",
        ]
    )
    for predictions in folds.values():
        scored = [p for p in predictions if p.neighbor_outcome[0] == "error"]
        if not scored:
            continue
        p = max(scored, key=lambda prediction: prediction.neighbor_outcome[1])
        lines.append(
            f"| {p.compound.parent_id} | {p.compound.ic50_nm} | {p.neighbor.parent_id} | "
            f"{p.neighbor.ic50_nm} | {p.similarity:.3f} | {p.neighbor_outcome[1]:.3f} |"
        )
    lines.extend(
        [
            "",
            "Each series also identifies its source publication in this dataset, so the results",
            "combine chemistry and study effects. Performance in an independent lab remains",
            "untested.",
            "",
            "[Audit ledger](egfr-activity-ledger.csv) · "
            "[Per-compound predictions](egfr-baseline-predictions.csv) · "
            "[Benchmark script](../scripts/egfr_baseline.py)",
            "",
            f"Input ledger SHA-256 `{sha256(ledger).hexdigest()}`",
            "",
        ]
    )
    (REPORTS / "egfr-baseline.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    folds = evaluate(read_compounds(ledger))
    write_predictions([p for fold in folds.values() for p in fold])
    write_report(ledger, folds)


if __name__ == "__main__":
    main()
