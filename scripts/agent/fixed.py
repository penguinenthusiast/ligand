"""The fixed workflow: the same three tools, called in a fixed order, with no model (Plan 05).

This is the thing the agent has to beat. It is free, instant and deterministic, and by construction
it cannot invent a number or a citation, because it only ever copies what a tool returned. Writing
it first also proves the tools before a model is pointed at them.

If the agent matches this and costs money, the honest conclusion is that the workflow does not need
a model.
"""

from .answer import Entry, Shortlist
from .tools import MAX_EVIDENCE_RECORDS, lookup_evidence, score_compounds, validate_structures

FAILURE_NOTES = {
    "empty": "No structure was given for this row.",
    "unparseable": "This text is not a structure Ligand can read as SMILES, InChI or a ChEMBL id.",
    "looks_like_a_name": (
        "This looks like a compound name. Ligand does not resolve names, because a guessed "
        "structure would make everything downstream correct about the wrong compound."
    ),
    "unknown_identifier": "No compound with this ChEMBL identifier is in the frozen snapshot.",
    "no_atoms": "This structure parsed but contains no atoms.",
}


def run(ctx, rows: list[dict]) -> tuple[Shortlist, dict]:
    """Validate, score, look up the evidence, and assemble. Returns the shortlist and the calls."""
    validated = validate_structures(ctx, {"rows": rows})
    compounds = [{"id": row["id"], "smiles": row["smiles"]} for row in validated["ok"]]
    scored = score_compounds(ctx, {"compounds": compounds})["results"] if compounds else []

    # One evidence call per batch of analogues, capped as the tool is.
    parents = list(dict.fromkeys(result["nearest_parent_id"] for result in scored))
    evidence: list[dict] = []
    for start in range(0, len(parents), MAX_EVIDENCE_RECORDS):
        batch = parents[start : start + MAX_EVIDENCE_RECORDS]
        evidence.extend(lookup_evidence(ctx, {"parent_ids": batch})["records"])

    by_parent: dict[str, list[dict]] = {}
    for record in evidence:
        by_parent.setdefault(record["parent_id"], []).append(record)

    entries = []
    for result in scored:
        nearest = result["nearest_parent_id"]
        records = by_parent.get(nearest, [])
        citations = list(dict.fromkeys(r["doi"] for r in records if r.get("doi")))
        entries.append(
            Entry(
                id=result["id"],
                outcome=result["outcome"],
                reason=result["reason"],
                value_nm=result.get("value_nm"),
                chemotype=result.get("chemotype"),
                analogues=[nearest],
                citations=citations,
                note=_note(result, records),
            )
        )
    for failure in validated["failed"]:
        entries.append(
            Entry(
                id=failure["id"],
                outcome="failed",
                reason=failure["reason"],
                note=FAILURE_NOTES.get(failure["reason"], "This row could not be read."),
            )
        )

    answered = sum(1 for e in entries if e.outcome == "estimate")
    declined = sum(1 for e in entries if e.outcome in ("analogues_only", "below_measured_range"))
    unreadable = sum(1 for e in entries if e.outcome == "failed")
    summary = (
        f"{len(entries)} rows: {answered} with a potency estimate, {declined} with measured "
        f"analogues and no estimate, {unreadable} that could not be read."
    )
    calls = {"validated": validated, "scored": scored, "evidence": evidence}
    return Shortlist(entries=entries, summary=summary), calls


def _note(result: dict, records: list[dict]) -> str:
    nearest, similarity = result["nearest_parent_id"], result["nearest_tanimoto"]
    measured = ""
    if records:
        record = records[0]
        measured = f" Its nearest analogue {nearest} was measured at {record['relation']} {record['value_nm']:g} nM."
    if result["outcome"] == "estimate":
        return (
            f"Estimated from the measured analogue {nearest} at Tanimoto {similarity:.2f}, "
            f"within the {result['chemotype'].lower()} that Ligand holds.{measured}"
        )
    if result["outcome"] == "below_measured_range":
        return (
            f"The closest analogue {nearest} sits at or below the weakest measurement in the "
            f"cohort, so Ligand reports a range rather than a figure.{measured}"
        )
    return (
        f"No measured analogue is close enough for an estimate; the nearest is {nearest} at "
        f"Tanimoto {similarity:.2f}.{measured}"
    )
