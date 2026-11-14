# /// script
# requires-python = ">=3.12"
# dependencies = ["rdkit==2026.9.1", "pyyaml==6.0.3"]
# ///
"""Screen a spreadsheet of compounds and export a ranked shortlist (Plan 06).

    uv run --python 3.12 --script scripts/egfr_screen.py data/screens/example-screen.csv

A CSV arrives with whatever columns the sender chose. This finds the structure column, runs the
three tools from M3 through the fixed workflow, and writes the shortlist twice: a CSV to open in a
spreadsheet and a page to read.

Two things it will not do. It will not guess which column holds structures when it cannot tell,
because screening the wrong column silently would be worse than stopping. And it will not drop a
row: a compound the gate declined and a row that would not parse both appear in the output, below
the estimates, with the reason attached.
"""

import argparse
import csv
import io
import sys
from pathlib import Path

from agent.fixed import run
from egfr_shortlist import REPORTS, context

ROOT = Path(__file__).resolve().parents[1]
STRUCTURE_HINTS = ("smiles", "structure", "inchi", "molecule", "mol")
IDENTIFIER_HINTS = ("id", "name", "compound", "label", "ref", "code")
# Estimates first, most potent at the top, then what Ligand knows something about but will not put
# a number on, then the rows it could not read at all.
ORDER = {"estimate": 0, "below_measured_range": 1, "analogues_only": 2, "failed": 3}


class ColumnError(ValueError):
    """The structure column could not be identified. Naming the columns found beats guessing."""


def find_columns(rows: list[dict]) -> tuple[str, str | None]:
    """The structure column, and an identifier column if one is obvious."""
    if not rows:
        raise ColumnError("the file has no rows")
    headers = list(rows[0])
    lowered = {header: header.lower() for header in headers}

    structure = next(
        (h for h in headers if any(hint in lowered[h] for hint in STRUCTURE_HINTS)), None
    )
    if structure is None:
        # No usable header, so fall back to what the values look like and require a clear winner.
        from rdkit import Chem, RDLogger

        RDLogger.DisableLog("rdApp.*")
        counts = {
            header: sum(
                1
                for row in rows
                if (row.get(header) or "").strip()
                and Chem.MolFromSmiles((row.get(header) or "").strip()) is not None
            )
            for header in headers
        }
        best = max(counts, key=counts.get)
        if counts[best] < max(1, len(rows) // 2):
            raise ColumnError(
                "no column looks like structures. Columns found: "
                + ", ".join(repr(h) for h in headers)
                + ". Name one of them with a word like 'smiles' or 'structure'."
            )
        structure = best

    identifier = next(
        (
            h
            for h in headers
            if h != structure and any(hint in lowered[h] for hint in IDENTIFIER_HINTS)
        ),
        None,
    )
    return structure, identifier


def read_screen(path: Path) -> tuple[list[dict], str, str | None]:
    return rows_from_text(path.read_text(encoding="utf-8-sig"))


def rows_from_text(text: str) -> tuple[list[dict], str, str | None]:
    """The same reading, from a string. The API screens an upload without storing it."""
    rows = list(csv.DictReader(io.StringIO(text, newline="")))
    structure, identifier = find_columns(rows)
    prepared = []
    for index, row in enumerate(rows, start=1):
        label = (row.get(identifier) or "").strip() if identifier else ""
        prepared.append(
            {
                "id": label or f"row{index}",
                "text": (row.get(structure) or "").strip(),
            }
        )
    seen: dict[str, int] = {}
    for row in prepared:  # duplicate labels would collide in the shortlist
        seen[row["id"]] = seen.get(row["id"], 0) + 1
        if seen[row["id"]] > 1:
            row["id"] = "{}#{}".format(row["id"], seen[row["id"]])
    return prepared, structure, identifier


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen", type=Path, help="a CSV of compounds")
    parser.add_argument("--out", type=Path, default=REPORTS / "egfr-shortlist.csv")
    parser.add_argument("--page", type=Path, default=REPORTS / "egfr-shortlist.md")
    args = parser.parse_args()

    try:
        rows, structure, identifier = read_screen(args.screen)
    except ColumnError as error:
        print(f"Cannot screen {args.screen.name}: {error}", file=sys.stderr)
        return 1

    ctx = context()
    shortlist, calls = run(ctx, rows)
    scored = {result["id"]: result for result in calls["scored"]}
    text = {row["id"]: row["text"] for row in rows}

    entries = order_entries(shortlist.entries)
    write_csv(args.out, entries, scored, text)
    write_page(args.page, args.screen, entries, scored, structure, identifier, len(rows))

    answered = sum(1 for e in entries if e.outcome == "estimate")
    print(f"{args.screen.name}: {len(rows)} rows, structures from column {structure!r}")
    print(f"  {answered} estimates, {len(entries) - answered} without one")
    print(f"  wrote {args.out.relative_to(ROOT)} and {args.page.relative_to(ROOT)}")
    return 0


FIELDS = (
    "rank", "id", "input", "outcome", "estimate_nm", "chemotype",
    "nearest_analogue", "tanimoto", "citations", "reason", "note",
)


def shortlist_rows(entries: list, scored: dict, text: dict) -> list[dict]:
    """One row per entry, in FIELDS order.

    The CSV writer and the API both read this, so the file a scientist opens and the JSON the
    interface draws cannot describe the same screen differently.
    """
    rows = []
    for position, entry in enumerate(entries, start=1):
        result = scored.get(entry.id, {})
        rows.append(
            {
                "rank": position if entry.outcome == "estimate" else "",
                "id": entry.id,
                "input": text.get(entry.id, ""),
                "outcome": entry.outcome,
                "estimate_nm": "" if entry.value_nm is None else f"{entry.value_nm:g}",
                "chemotype": entry.chemotype or "",
                "nearest_analogue": result.get("nearest_parent_id", ""),
                "tanimoto": result.get("nearest_tanimoto", ""),
                "citations": "; ".join(entry.citations),
                "reason": entry.reason,
                "note": entry.note,
            }
        )
    return rows


def order_entries(entries: list) -> list:
    """Estimates first and most potent at the top, then the refusals, then the unreadable."""
    return sorted(
        entries,
        key=lambda e: (ORDER[e.outcome], e.value_nm if e.value_nm is not None else 0, e.id),
    )


def shortlist_csv(entries: list, scored: dict, text: dict) -> str:
    """The shortlist as CSV text. The file on disk and the file the browser downloads are this."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(FIELDS)
    for row in shortlist_rows(entries, scored, text):
        writer.writerow(tuple(row[field] for field in FIELDS))
    return buffer.getvalue()


def write_csv(path: Path, entries: list, scored: dict, text: dict) -> None:
    path.write_text(shortlist_csv(entries, scored, text), encoding="utf-8", newline="")


def write_page(
    path: Path, source: Path, entries: list, scored: dict, structure: str,
    identifier: str | None, rows: int,
) -> None:
    buckets: dict[str, list] = {}
    for entry in entries:
        buckets.setdefault(entry.outcome, []).append(entry)
    estimates = buckets.get("estimate", [])
    lines = [
        "# Screening shortlist",
        "",
        f"`{source.name}`, {rows} rows. Structures read from the column {structure!r}"
        + (f", labels from {identifier!r}." if identifier else ", with labels generated."),
        "",
        f"**{len(estimates)} of {rows} rows received a potency estimate.** The rest are below, with",
        "what Ligand does know about them. Nothing has been dropped.",
        "",
    ]
    if estimates:
        lines.extend(
            [
                "## Estimates, most potent first",
                "",
                "| # | Compound | Estimate | Chemotype | Nearest measured analogue | Tanimoto |",
                "| ---: | --- | ---: | --- | --- | ---: |",
            ]
        )
        for position, entry in enumerate(estimates, start=1):
            result = scored.get(entry.id, {})
            lines.append(
                f"| {position} | {entry.id} | {entry.value_nm:g} nM | "
                f"{(entry.chemotype or '').replace(' analogues', '')} "
                f"| {result.get('nearest_parent_id', '')} "
                f"| {result.get('nearest_tanimoto', '')} |"
            )
        lines.append("")
        lines.append(
            "An estimate is the measured potency of the nearest analogue, which is why the"
        )
        lines.append(
            "analogue and its closeness are shown beside it. Follow the citation before acting."
        )
        lines.append("")

    for outcome, heading, blurb in (
        (
            "below_measured_range",
            "At or below the measured range",
            "The closest analogue is itself at or below the weakest measurement in the cohort, so "
            "Ligand reports a range rather than a figure. It does not say these are inactive: it "
            "holds too few measured failures to tell weak from inactive.",
        ),
        (
            "analogues_only",
            "No estimate: no close measured analogue",
            "These compounds are not within reach of anything Ligand has measured. The nearest "
            "analogue is named so you can judge the distance yourself.",
        ),
        ("failed", "Could not be read", "These rows never reached the gate."),
    ):
        group = buckets.get(outcome, [])
        if not group:
            continue
        lines.extend([f"## {heading}", "", blurb, "", "| Compound | Nearest analogue | Tanimoto | Reason |", "| --- | --- | ---: | --- |"])
        for entry in group:
            result = scored.get(entry.id, {})
            lines.append(
                f"| {entry.id} | {result.get('nearest_parent_id', '—')} "
                f"| {result.get('nearest_tanimoto', '—')} | {entry.reason} |"
            )
        lines.append("")
    lines.extend(
        [
            "---",
            "",
            "Ligand estimates potency for a compound that belongs to a chemotype it holds, measured",
            "under one assay protocol. For anything else it returns the measured analogues it does",
            "have and gives no number. It never reports a compound as inactive.",
            "",
            "[Full shortlist as CSV](egfr-shortlist.csv) · [What chemistry Ligand holds]"
            "(egfr-coverage-map.md) · [Can it rank?](egfr-retrospective.md)",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
