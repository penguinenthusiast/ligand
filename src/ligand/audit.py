"""Validate and summarize the frozen ChEMBL feasibility pilot."""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

DISPOSITIONS = ("include", "exclude", "needs_review")
# Row dispositions. `include_limit` is a censored measurement that passed every other check: a real
# result reported as a bound rather than a value (Plan 03). Assay reviews still use DISPOSITIONS.
ROW_DISPOSITIONS = ("include", "include_limit", "exclude", "needs_review")
ASSAY_URL = "https://www.ebi.ac.uk/chembl/explore/assay/"


@dataclass(frozen=True)
class AssayReview:
    disposition: str
    reason: str
    note: str


def read_snapshot(root: Path) -> tuple[dict, dict]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    payloads = {}
    for key, entry in manifest["files"].items():
        raw = (root / entry["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError(f"checksum mismatch for {entry['path']}")
        payloads[key] = json.loads(raw)
    for key in ("status-start", "status-end"):
        if payloads[key]["chembl_db_version"] != manifest["release"]:
            raise ValueError(f"{key} disagrees with the manifest release")
    return manifest, payloads


def read_reviews(path: Path) -> dict[str, AssayReview]:
    reviews = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            assay_id = row["assay_id"]
            if assay_id in reviews:
                raise ValueError(f"duplicate review for {assay_id}")
            if (
                row["disposition"] not in DISPOSITIONS
                or not row["reason"]
                or not row["note"]
            ):
                raise ValueError(f"invalid review for {assay_id}")
            reviews[assay_id] = AssayReview(
                row["disposition"], row["reason"], row["note"]
            )
    return reviews


def activity_reasons(activity: dict, assay: dict) -> list[str]:
    """Record all failed row-level checks, even when the assay is already excluded."""
    reasons = []
    if activity["standard_type"] != "IC50":
        reasons.append("incompatible_endpoint")
    if activity["standard_relation"] != "=":
        reasons.append("non_exact_relation")
    if activity["standard_units"] != "nM":
        reasons.append("incompatible_units")
    try:
        value = float(activity["standard_value"])
    except (TypeError, ValueError):
        value = math.nan
    if not math.isfinite(value) or value <= 0:
        reasons.append("missing_or_nonpositive_value")
    if not activity["molecule_chembl_id"] or not activity["canonical_smiles"]:
        reasons.append("missing_compound_or_structure")
    if not activity["document_chembl_id"]:
        reasons.append("missing_document")
    if activity["target_organism"] != "Homo sapiens" or assay["confidence_score"] != 9:
        reasons.append("target_assignment_out_of_scope")
    if activity["data_validity_comment"] not in (None, "", "Manually validated"):
        reasons.append("data_validity_flag")
    return reasons


def classify(activity: dict, assay: dict, review: AssayReview) -> tuple[str, list[str]]:
    reasons = activity_reasons(activity, assay)
    # When the relation is the only thing standing against a row, the experiment succeeded and
    # reported a limit. Keep it in its own class instead of discarding it (Plan 03). A row that
    # failed any other check, or sits in an assay not reviewed as in scope, is unaffected.
    only_censored = set(reasons) == {"non_exact_relation"}
    if reasons or review.disposition == "exclude":
        disposition = "exclude"
        if (
            only_censored
            and review.disposition == "include"
            and not activity["potential_duplicate"]
        ):
            disposition = "include_limit"
    elif review.disposition == "needs_review" or activity["potential_duplicate"]:
        disposition = "needs_review"
    else:
        disposition = "include"
    if activity["potential_duplicate"]:
        reasons.append("potential_duplicate")
    return disposition, [*reasons, review.reason]


def index_activities(pages: list[dict]) -> dict[int, dict]:
    activities = {}
    for page in pages:
        for row in page["activities"]:
            activity_id = row["activity_id"]
            if type(activity_id) is not int or activity_id <= 0:
                raise ValueError(f"invalid activity ID {activity_id!r}")
            if activity_id in activities and activities[activity_id] != row:
                raise ValueError(f"conflicting records for activity {activity_id}")
            activities[activity_id] = row
    return activities


def audit(root: Path) -> tuple[str, list[dict]]:
    manifest, payloads = read_snapshot(root)
    reviews = read_reviews(root / "assay-review.csv")
    documents = {
        doc["document_chembl_id"] for doc in payloads["documents"]["documents"]
    }
    target_assays = {}
    assays = {}
    for target in manifest["targets"]:
        selected = {}
        for key in target["assay_pages"]:
            for assay in payloads[key]["assays"]:
                assay_id = assay["assay_chembl_id"]
                if assay_id in assays or assay["target_chembl_id"] != target["id"]:
                    raise ValueError(f"duplicate or misassigned assay {assay_id}")
                if assay["document_chembl_id"] not in documents:
                    raise ValueError(
                        f"assay {assay_id} has no matching source document"
                    )
                assays[assay_id] = selected[assay_id] = assay
        target_assays[target["id"]] = selected
    if assays.keys() != reviews.keys():
        mismatch = sorted(assays.keys() ^ reviews.keys())
        raise ValueError(f"assays and review ledger disagree: {', '.join(mismatch)}")

    activities = index_activities([payloads[key] for key in manifest["activity_pages"]])
    rows = []
    for activity_id, activity in sorted(activities.items()):
        assay_id = activity["assay_chembl_id"]
        assay = assays[assay_id]
        if activity["target_chembl_id"] != assay["target_chembl_id"]:
            raise ValueError(f"activity {activity_id} disagrees with its assay target")
        doc = activity["document_chembl_id"]
        if doc and doc != assay["document_chembl_id"]:
            raise ValueError(f"activity {activity_id} disagrees with its assay source")
        disposition, reasons = classify(activity, assay, reviews[assay_id])
        rows.append(
            {
                "activity_id": activity_id,
                "target_id": activity["target_chembl_id"],
                "assay_id": assay_id,
                "document_id": doc,
                "molecule_id": activity["molecule_chembl_id"],
                "standard_type": activity["standard_type"],
                "relation": activity["standard_relation"],
                "value": activity["standard_value"],
                "units": activity["standard_units"],
                "reported_smiles": activity["canonical_smiles"],
                "disposition": disposition,
                "reasons": ";".join(reasons),
            }
        )
    missing = assays.keys() - {row["assay_id"] for row in rows}
    if missing:
        raise ValueError(f"no activity rows for {', '.join(sorted(missing))}")
    return render_report(manifest, payloads, target_assays, reviews, rows), rows


def render_report(
    manifest: dict, payloads: dict, target_assays: dict, reviews: dict, rows: list[dict]
) -> str:
    lines = [
        "# Ligand three-target assay audit",
        "",
        f"Snapshot **{manifest['release']}**, retrieved {manifest['retrieved_on']}.",
        "",
        "## Activity query counts",
        "",
        "| Target | IC50 rows | Exact positive IC50 in nM |",
        "| --- | ---: | ---: |",
    ]
    for target in manifest["targets"]:
        counts = [
            payloads[target[key]]["page_meta"]["total_count"]
            for key in ("ic50_count", "exact_count")
        ]
        lines.append(
            f"| {target['gene']} ({target['id']}) | {counts[0]:,} | {counts[1]:,} |"
        )
    lines.extend(
        [
            "",
            "These counts cover the full activity queries before assay, protein form, quality and "
            "structure review. Each row is a reported measurement.",
            "",
            "## Reviewed pilot",
            "",
            "Assays were selected to probe comparability and failure cases. The snapshot keeps the "
            "first eight activity rows per selected assay by activity ID, or all rows if fewer. "
            "Sample counts describe these pages only.",
            "",
            "| Target | Assays | Documents | Rows | Reported structures | "
            "Include | Limits | Exclude | Needs review |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for target in manifest["targets"]:
        assays = target_assays[target["id"]]
        sample = [row for row in rows if row["target_id"] == target["id"]]
        counts = Counter(row["disposition"] for row in sample)
        structures = {
            row["reported_smiles"] for row in sample if row["reported_smiles"]
        }
        documents = {assay["document_chembl_id"] for assay in assays.values()}
        results = " | ".join(str(counts[key]) for key in ROW_DISPOSITIONS)
        lines.append(
            f"| {target['gene']} | {len(assays)} | {len(documents)} | {len(sample)} | "
            f"{len(structures)} | {results} |"
        )
    lines.extend(
        [
            "",
            "Reported structure counts use distinct source SMILES strings. Chemical identity and "
            "scaffold coverage are separate checks for the next stage.",
            "",
            "### Assay review notes",
            "",
        ]
    )
    for target in manifest["targets"]:
        lines.extend([f"**{target['gene']}**", ""])
        for assay_id, assay in sorted(target_assays[target["id"]].items()):
            review = reviews[assay_id]
            doc = assay["document_chembl_id"]
            lines.append(
                f"- {review.disposition.replace('_', ' ').capitalize()}. {review.note} "
                f"[{assay_id}]({ASSAY_URL}{assay_id}) · "
                f"[{doc}](https://www.ebi.ac.uk/chembl/explore/document/{doc})"
            )
        lines.append("")
    lines.extend(
        [
            f"Source data by EMBL-EBI ChEMBL, [{manifest['license']}]({manifest['license_url']}).",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit",))
    parser.add_argument("--pilot", type=Path, default=Path("data/pilot"))
    parser.add_argument(
        "--report", type=Path, help="Write the Markdown summary to this path"
    )
    parser.add_argument(
        "--ledger", type=Path, help="Write the activity dispositions to this CSV"
    )
    args = parser.parse_args()
    try:
        report, rows = audit(args.pilot)
        if args.ledger:
            with args.ledger.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        if args.report:
            args.report.write_text(report, encoding="utf-8")
        else:
            print(report, end="")
    except (OSError, TypeError, ValueError, KeyError) as error:
        parser.exit(1, f"Audit failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
