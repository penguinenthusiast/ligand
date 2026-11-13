"""Rebuild the expanded EGFR coverage report from the frozen ChEMBL records."""

import csv
from collections import Counter, defaultdict
from pathlib import Path

from ligand.audit import (
    ASSAY_URL,
    classify,
    index_activities,
    read_reviews,
    read_snapshot,
)

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "egfr-coverage"
SERIES = {
    "CHEMBL4009506": "Indazole analogues",
    "CHEMBL4041412": "Pyrazolopyrimidine analogues",
    "CHEMBL5260455": "Reversible aminopyrimidine analogues",
    "CHEMBL4013156": "Pyridinylimidazole analogues",
    # Not a chemotype: a focused screen of known covalent inhibitors, 6 Murcko scaffolds across 7
    # compounds. Kept out of the series holdouts for the same reason the named controls are.
    "CHEMBL4670931": "Covalent screening panel",
}
CONTROLS = {
    "CHEMBL3545308",  # Rociletinib
    "CHEMBL1873475",  # Ibrutinib
    "CHEMBL3353410",  # Osimertinib
    "CHEMBL3545311",  # Brigatinib
    "CHEMBL553",  # Erlotinib
    "CHEMBL4650319",  # Mobocertinib
}
FIELDNAMES = (
    "activity_id",
    "assay_id",
    "document_id",
    "molecule_id",
    "parent_id",
    "reported_smiles",
    "standard_type",
    "relation",
    "value",
    "units",
    "disposition",
    "reason_codes",
    "series",
)


def main() -> None:
    manifest, payloads = read_snapshot(SNAPSHOT)
    reviews = read_reviews(SNAPSHOT / "assay-review.csv")
    assay_records = {
        row["assay_chembl_id"]: row
        for key in manifest["discovery_pages"]
        for row in payloads[key]["assays"]
    }
    documents = {
        row["document_chembl_id"]: row
        for row in payloads["candidate-documents"]["documents"]
    }
    activity_pages = [payloads[key] for key in manifest["activity_pages"]]
    for page in activity_pages:
        if page["page_meta"]["next"] or page["page_meta"]["total_count"] != len(
            page["activities"]
        ):
            raise ValueError("activity page is incomplete")
    counts = defaultdict(Counter)
    series_members = defaultdict(set)
    rows = []
    for activity_id, row in sorted(index_activities(activity_pages).items()):
        assay_id = row["assay_chembl_id"]
        assay = assay_records[assay_id]
        doc = row["document_chembl_id"]
        if row["target_chembl_id"] != "CHEMBL203" or doc != assay["document_chembl_id"]:
            raise ValueError(
                f"unexpected target or document for activity {activity_id}"
            )
        disposition, reasons = classify(row, assay, reviews[assay_id])
        counts[assay_id][disposition] += 1
        parent = row["parent_molecule_chembl_id"] or row["molecule_chembl_id"]
        series = ""
        if disposition in ("include", "include_limit"):
            series = "Reference controls" if parent in CONTROLS else SERIES[assay_id]
            if disposition == "include":
                series_members[series].add(parent)
        rows.append(
            {
                "activity_id": activity_id,
                "assay_id": assay_id,
                "document_id": doc,
                "molecule_id": row["molecule_chembl_id"],
                "parent_id": parent,
                "reported_smiles": row["canonical_smiles"],
                "standard_type": row["standard_type"],
                "relation": row["standard_relation"],
                "value": row["standard_value"],
                "units": row["standard_units"],
                "disposition": disposition,
                "reason_codes": ";".join(reasons),
                "series": series,
            }
        )
    if counts.keys() != reviews.keys():
        raise ValueError("assay reviews and activity pages disagree")

    eligible = [row for row in rows if row["disposition"] == "include"]
    limits = [row for row in rows if row["disposition"] == "include_limit"]
    parents = {row["parent_id"] for row in eligible}
    smiles = {row["reported_smiles"] for row in eligible}
    source_documents = {row["document_id"] for row in eligible}
    lines = [
        "# Expanded wild-type EGFR coverage",
        "",
        f"Frozen {manifest['release']} snapshot, retrieved {manifest['retrieved_on']}.",
        "",
        f"The three description searches returned **{len(assay_records)} distinct assays**. "
        f"The audit reviewed all **{len(rows)} activity records** from "
        f"**{len(reviews)} selected assays**. Selection focused on HTRF and the reference "
        "construct or reaction time.",
        "",
        f"**{len(eligible)} eligible measurements** represent **{len(parents)} ChEMBL "
        f"parent compounds** and **{len(smiles)} distinct reported SMILES** from "
        f"**{len(source_documents)} publications**.",
        "",
        f"A further **{len(limits)} measurements** report a limit rather than a value and passed "
        "every other check (Plan 03). They are counted separately because a bound cannot be "
        "averaged with exact values, and they are listed below.",
        "",
        "| Activity | Assay | Result | Parent compound |",
        "| --- | --- | ---: | --- |",
        *(
            f"| {row['activity_id']} | [{row['assay_id']}]({ASSAY_URL}{row['assay_id']}) "
            f"| {row['relation']} {float(row['value']):,.0f} {row['units']} | {row['parent_id']} |"
            for row in sorted(limits, key=lambda r: (r["relation"], r["activity_id"]))
        ),
        "",
        "| Chemistry group | Distinct parent compounds |",
        "| --- | ---: |",
    ]
    for group, members in sorted(series_members.items()):
        lines.append(f"| {group} | {len(members)} |")
    lines.extend(
        [
            "",
            "The analogue groups follow the published series and a review of the structures. "
            "Reference controls form a separate row.",
            "",
            "| Assay | Source | Reviewed | Eligible | Limits | Excluded | Held for review |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for assay_id, dispositions in sorted(counts.items()):
        document = documents[assay_records[assay_id]["document_chembl_id"]]
        doi = document["doi"]
        lines.append(
            f"| [{assay_id}]({ASSAY_URL}{assay_id}) | [{doi}](https://doi.org/{doi}) | "
            f"{dispositions.total()} | {dispositions['include']} | "
            f"{dispositions['include_limit']} | "
            f"{dispositions['exclude']} | {dispositions['needs_review']} |"
        )
    lines.extend(["", "## Review annotations", ""])
    for assay_id, review in sorted(reviews.items()):
        lines.append(f"- **{assay_id}.** {review.note}")
    lines.extend(
        [
            "",
            "The ledger preserves every measured value and its qualifier. "
            "Coverage counts collapse repeated parent IDs, while the ledger retains the rows.",
            "",
            f"Data source · EMBL-EBI ChEMBL. [{manifest['license']}]({manifest['license_url']})",
            "",
        ]
    )
    (ROOT / "reports" / "egfr-coverage.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    with (ROOT / "reports" / "egfr-activity-ledger.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
