# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1"]
# ///
"""Score the do Amaral series using the source-reviewed EGFR cohort."""

import csv
from collections import Counter
from io import StringIO
from math import isfinite, log10
from statistics import mean, median

from egfr_baseline import MORGAN_GENERATOR, REPORTS, predict_potency, read_compounds
from rdkit import Chem
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem.rdMolDescriptors import CalcExactMolWt

DATA = REPORTS.parent / "data" / "egfr-cohort"
HOLDOUT_DOI = "10.1038/s41598-018-36846-7"
PROTON_MASS = 1.007276466621


def structure_key(molecule, uncharger, tautomers) -> str:
    parent = tautomers.Canonicalize(uncharger.uncharge(molecule))
    return Chem.MolToSmiles(parent, isomericSmiles=False)


def main() -> None:
    ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
    compounds = read_compounds(ledger)
    eligible = {
        row["activity_id"]: row
        for row in csv.DictReader(StringIO(ledger.decode("utf-8"), newline=""))
        if row["disposition"] == "include"
    }
    with (DATA / "publication-review.csv").open(encoding="utf-8", newline="") as stream:
        reviews = list(csv.DictReader(stream))
    by_activity = {row["activity_id"]: row for row in reviews}
    if by_activity.keys() != eligible.keys() or len(by_activity) != len(reviews):
        raise ValueError("publication review must cover every eligible activity once")
    if Counter(row["cohort_role"] for row in reviews) != {
        "training": 43,
        "hold_source_conflict": 2,
        "sensitivity_only": 3,
        "control": 4,
        "control_unverified": 2,
    }:
        raise ValueError("publication review differs from the frozen cohort")
    for activity_id, row in by_activity.items():
        record = eligible[activity_id]
        role = row["cohort_role"]
        if not all(
            row[key]
            for key in ("publication_compound", "source_location", "source_url")
        ):
            raise ValueError(
                f"incomplete publication provenance for activity {activity_id}"
            )
        if role.startswith("control") != (record["series"] == "Reference controls"):
            raise ValueError(f"inconsistent control role for activity {activity_id}")
        if role != "control_unverified":
            published = float(row["published_ic50_nm"])
            if not isfinite(published) or published <= 0:
                raise ValueError(
                    f"invalid publication value for activity {activity_id}"
                )
            if (published != float(record["value"])) != (
                role == "hold_source_conflict"
            ):
                raise ValueError(
                    f"inconsistent source disposition for activity {activity_id}"
                )
    train = [
        c for c in compounds if by_activity[c.activity_id]["cohort_role"] == "training"
    ]

    with (DATA / "quinoxaline-table1.csv").open(encoding="utf-8", newline="") as stream:
        source_table = list(csv.DictReader(stream))
    test = [row for row in source_table if row["role"] == "holdout"]
    if (
        Counter(row["role"] for row in source_table) != {"holdout": 13, "control": 3}
        or {row["publication_compound"] for row in test}
        != {f"7{suffix}" for suffix in "abcdefghijklm"}
        or Counter(row["relation"] for row in test) != {"=": 6, ">": 7}
        or {row["publication_doi"] for row in source_table} != {HOLDOUT_DOI}
        or any(not row["source_location"] for row in source_table)
    ):
        raise ValueError(
            "expected the six exact and seven bounded quinoxalines from Table 1"
        )

    uncharger = rdMolStandardize.Uncharger()
    tautomers = rdMolStandardize.TautomerEnumerator()
    structures = {
        structure_key(Chem.MolFromSmiles(row["reported_smiles"]), uncharger, tautomers)
        for row in eligible.values()
    }
    fingerprints = []
    for row in test:
        label = row["publication_compound"]
        molecule = Chem.MolFromSmiles(row["structure_smiles"])
        if (
            molecule is None
            or molecule.GetNumAtoms() == 0
            or len(Chem.GetMolFrags(molecule)) != 1
        ):
            raise ValueError(f"expected one valid molecular component for {label}")
        mz = float(row["reported_mh_minus_mz"])
        if not abs(CalcExactMolWt(molecule) - PROTON_MASS - mz) < 0.5:
            raise ValueError(f"structure mass disagrees with the paper for {label}")
        key = structure_key(molecule, uncharger, tautomers)
        if key in structures:
            raise ValueError(f"duplicate quinoxaline structure for {label}")
        structures.add(key)
        fingerprints.append(MORGAN_GENERATOR.GetFingerprint(molecule))

    results, exact_errors, bound_conflicts, exact_similarities = [], [], [], []
    for row, (median_pred, neighbor, similarity) in zip(
        test, predict_potency(train, fingerprints), strict=True
    ):
        label = row["publication_compound"]
        reported_nm = float(row["ic50_nm"])
        if not isfinite(reported_nm) or reported_nm <= 0:
            raise ValueError(f"invalid source concentration for {label}")
        reference_pic50 = 9 - log10(reported_nm)
        errors = ("", "")
        conflicts = ("", "")
        if row["relation"] == "=":
            errors = (
                abs(median_pred - reference_pic50),
                abs(neighbor.pic50 - reference_pic50),
            )
            exact_errors.append(errors)
            exact_similarities.append(similarity)
            errors = tuple(f"{error:.8f}" for error in errors)
        else:
            # IC50 > bound means the actual pIC50 must be strictly below this limit.
            conflicts = (
                median_pred >= reference_pic50,
                neighbor.pic50 >= reference_pic50,
            )
            bound_conflicts.append(conflicts)
        results.append(
            (
                row["publication_doi"],
                row["source_location"],
                label,
                row["relation"],
                row["ic50_nm"],
                row["sd_nm"],
                f"{10 ** (9 - median_pred):.8g}",
                f"{10 ** (9 - neighbor.pic50):.8g}",
                neighbor.parent_id,
                neighbor.activity_id,
                f"{similarity:.8f}",
                *errors,
                *conflicts,
            )
        )

    with (REPORTS / "egfr-quinoxaline-predictions.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            (
                "publication_doi",
                "source_location",
                "publication_compound",
                "relation",
                "reported_ic50_nm",
                "reported_sd_nm",
                "median_prediction_nm",
                "neighbor_prediction_nm",
                "neighbor_parent_id",
                "neighbor_activity_id",
                "neighbor_tanimoto",
                "median_abs_error_pic50",
                "neighbor_abs_error_pic50",
                "median_conflicts_with_bound",
                "neighbor_conflicts_with_bound",
            )
        )
        writer.writerows(results)
    print(f"Training compounds: {len(train)}")
    print(
        "Exact-label MAE (median, neighbor):",
        *(f"{mean(col):.3f}" for col in zip(*exact_errors, strict=True)),
    )
    print(f"Exact-label median nearest similarity: {median(exact_similarities):.3f}")
    print(
        "Bound conflicts (median, neighbor):",
        *(sum(col) for col in zip(*bound_conflicts, strict=True)),
    )


if __name__ == "__main__":
    main()
