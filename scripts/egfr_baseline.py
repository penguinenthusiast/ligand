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
SERIES_COUNTS = {
    "Indazole analogues": 15,
    "Pyrazolopyrimidine analogues": 23,
    "Reversible aminopyrimidine analogues": 10,
}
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


@dataclass(frozen=True)
class Prediction:
    compound: Compound
    training_median: float
    neighbor: Compound
    similarity: float

    @property
    def median_error(self) -> float:
        return abs(self.compound.pic50 - self.training_median)

    @property
    def neighbor_error(self) -> float:
        return abs(self.compound.pic50 - self.neighbor.pic50)


def read_compounds(ledger: bytes) -> list[Compound]:
    rows = [
        row
        for row in csv.DictReader(StringIO(ledger.decode("utf-8"), newline=""))
        if row["disposition"] == "include"
    ]
    if Counter(row["series"] for row in rows) != {
        **SERIES_COUNTS,
        "Reference controls": 6,
    }:
        raise ValueError(
            "eligible rows differ from the approved 48 analogues and six controls"
        )

    parents, structures = set(), set()
    compounds = []
    for row in rows:
        if row["series"] == "Reference controls":
            continue
        activity_id = row["activity_id"]
        parent = row["parent_id"]
        ic50 = float(row["value"])
        if (
            (row["standard_type"], row["relation"], row["units"]) != ("IC50", "=", "nM")
            or not isfinite(ic50)
            or ic50 <= 0
            or row["reason_codes"] != "egfr_reference_protocol"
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
            )
        )
    return sorted(compounds, key=lambda compound: compound.parent_id)


def predict_potency(
    train: list[Compound], fingerprints: Iterable[DataStructs.ExplicitBitVect]
) -> Iterator[tuple[float, Compound, float]]:
    # Sorting makes the lexicographically first training ID win similarity ties.
    ordered = sorted(train, key=lambda compound: compound.parent_id)
    training_median = median(compound.pic50 for compound in ordered)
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
                "ic50_nm",
                "observed_pic50",
                "training_median_pic50",
                "neighbor_pic50",
                "median_abs_error",
                "neighbor_abs_error",
                "neighbor_parent_id",
                "neighbor_series",
                "neighbor_tanimoto",
            )
        )
        for p in predictions:
            c = p.compound
            writer.writerow(
                (
                    c.series,
                    c.activity_id,
                    c.assay_id,
                    c.document_id,
                    c.parent_id,
                    c.ic50_nm,
                    f"{c.pic50:.8f}",
                    f"{p.training_median:.8f}",
                    f"{p.neighbor.pic50:.8f}",
                    f"{p.median_error:.8f}",
                    f"{p.neighbor_error:.8f}",
                    p.neighbor.parent_id,
                    p.neighbor.series,
                    f"{p.similarity:.8f}",
                )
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
        "| Held-out series | Train | Test | Median MAE | Neighbor MAE | Median Tanimoto |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for series, predictions in folds.items():
        lines.append(
            f"| {series} | {len(all_predictions) - len(predictions)} | {len(predictions)} | "
            f"{mean(p.median_error for p in predictions):.3f} | "
            f"{mean(p.neighbor_error for p in predictions):.3f} | "
            f"{median(p.similarity for p in predictions):.3f} |"
        )
    lines.extend(
        [
            f"| Pooled | — | {len(all_predictions)} | "
            f"{mean(p.median_error for p in all_predictions):.3f} | "
            f"{mean(p.neighbor_error for p in all_predictions):.3f} | "
            f"{median(p.similarity for p in all_predictions):.3f} |",
            "",
            "### Largest nearest-neighbor miss per series",
            "",
            "| Held-out parent | Measured IC50 (nM) | Neighbor parent | Neighbor IC50 (nM) "
            "| Tanimoto | Absolute pIC50 error |",
            "| --- | ---: | --- | ---: | ---: | ---: |",
        ]
    )
    for predictions in folds.values():
        p = max(predictions, key=lambda prediction: prediction.neighbor_error)
        lines.append(
            f"| {p.compound.parent_id} | {p.compound.ic50_nm} | {p.neighbor.parent_id} | "
            f"{p.neighbor.ic50_nm} | {p.similarity:.3f} | {p.neighbor_error:.3f} |"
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
