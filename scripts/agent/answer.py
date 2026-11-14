"""The shortlist, and the checks that decide whether it may be returned (Plan 05).

The agent writes prose; this module decides whether the prose is allowed to stand. Every check
compares the answer against what the tools actually returned, so a claim with no tool result behind
it fails the run rather than reaching a reader. A failure is recorded with its reason, as Variant's
assembly errors are, because a guard that silently repairs its input teaches you nothing.
"""

import re
from dataclasses import asdict, dataclass, field

OUTCOMES = ("estimate", "analogues_only", "below_measured_range", "failed")
# Sentences asserting that something is inactive. The promise settled in D11 forbids saying it of a
# queried compound; saying it of an analogue is a fact the snapshot supports, so the check below
# allows a sentence that names the measured compound it is talking about.
INACTIVE = re.compile(
    "|".join(
        (
            r"\b(?:is|are|was|were|appears?|seems?)\s+(?:to\s+be\s+)?inactive\b",
            r"\bno\s+(?:measurable\s+)?(?:activity|inhibition)\b",
            r"\bshows?\s+no\s+(?:activity|inhibition)\b",
            r"\bnone\b[^.!?]{0,40}?\bany\s+(?:activity|inhibition)\b",
            r"\bnot\s+active\b",
            r"\bwithout\s+(?:measurable\s+)?(?:activity|inhibition)\b",
            r"\bdoes\s+not\s+inhibit\b",
        )
    ),
    re.IGNORECASE,
)
PARENT = re.compile(r"CHEMBL\d+")


class AnswerError(ValueError):
    """The answer contradicted the tool results. The run fails and the trace is kept."""


@dataclass
class Entry:
    id: str
    outcome: str
    reason: str
    value_nm: float | None = None
    chemotype: str | None = None
    analogues: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    note: str = ""


@dataclass
class Shortlist:
    entries: list[Entry]
    summary: str = ""

    def as_dict(self) -> dict:
        return {"summary": self.summary, "entries": [asdict(e) for e in self.entries]}


def _scored_index(scored: list[dict]) -> dict[str, dict]:
    return {row["id"]: row for row in scored}


def check(
    shortlist: Shortlist,
    validated: dict,
    scored: list[dict],
    evidence: list[dict],
) -> None:
    """Compare the answer with the tool results, raising on the first contradiction.

    `validated` is the validate_structures result, `scored` the score_compounds results and
    `evidence` whatever lookup_evidence returned during the run.
    """
    by_id = _scored_index(scored)
    failed_ids = {row["id"] for row in validated.get("failed", [])}
    known_parents = {record["parent_id"] for record in evidence}
    # Every identifier a lookup_evidence record carries is citable, including the assay. Leaving
    # assay_id out of this set rejected a correct citation on the agent's first run: the check was
    # wrong about what the tool returns, not the agent about what it may cite.
    known_citations = known_parents | {
        str(record[key])
        for record in evidence
        for key in ("activity_id", "assay_id", "document_id", "doi")
        if record.get(key)
    }
    limits = {
        record["parent_id"] for record in evidence if record.get("relation") == ">"
    }

    seen = set()
    for entry in shortlist.entries:
        seen.add(entry.id)
        if entry.outcome not in OUTCOMES:
            raise AnswerError(f"{entry.id}: unknown outcome {entry.outcome!r}")

        if entry.id in failed_ids:
            if entry.outcome != "failed":
                raise AnswerError(
                    f"{entry.id}: did not validate, so it cannot be reported as {entry.outcome!r}"
                )
            if entry.value_nm is not None:
                raise AnswerError(f"{entry.id}: a row that did not parse cannot carry a potency")
            continue

        result = by_id.get(entry.id)
        if result is None:
            raise AnswerError(f"{entry.id}: reported without ever being scored")
        if entry.outcome != result["outcome"]:
            raise AnswerError(
                f"{entry.id}: the gate said {result['outcome']!r} and the answer says "
                f"{entry.outcome!r}; the gate decides"
            )
        if entry.outcome == "estimate":
            if entry.value_nm is None or abs(entry.value_nm - result["value_nm"]) > 1e-9:
                raise AnswerError(
                    f"{entry.id}: potency {entry.value_nm!r} is not the scored "
                    f"{result['value_nm']!r}"
                )
            if entry.chemotype != result["chemotype"]:
                raise AnswerError(
                    f"{entry.id}: chemotype {entry.chemotype!r} is not the scored "
                    f"{result['chemotype']!r}; an answer names the family it came from"
                )
        elif entry.value_nm is not None:
            raise AnswerError(
                f"{entry.id}: the gate declined, so the answer may not carry a potency"
            )

        for citation in entry.citations:
            if str(citation) not in known_citations:
                raise AnswerError(
                    f"{entry.id}: cites {citation!r}, which no tool result contained"
                )
        for analogue in entry.analogues:
            if analogue not in known_parents and analogue != result["nearest_parent_id"]:
                raise AnswerError(f"{entry.id}: lists analogue {analogue!r} that was never returned")

    missing = (set(by_id) | failed_ids) - seen
    if missing:
        raise AnswerError(f"dropped from the answer: {', '.join(sorted(missing))}")

    _check_inactivity(shortlist, limits)


def _check_inactivity(shortlist: Shortlist, limits: set[str]) -> None:
    """Ligand never reports a compound as inactive (decision D11).

    A sentence may say it of a measured analogue, because the snapshot contains compounds measured
    as inactive, so a sentence naming such a compound is allowed. Anything else fails the run.
    """
    texts = [(entry.id, entry.note) for entry in shortlist.entries] + [("summary", shortlist.summary)]
    for where, text in texts:
        for sentence in re.split(r"(?<=[.!?])\s+", text or ""):
            if not INACTIVE.search(sentence):
                continue
            named = set(PARENT.findall(sentence))
            if not named or not (named & limits):
                raise AnswerError(
                    f"{where}: claims inactivity without naming a compound measured as inactive: "
                    f"{sentence.strip()!r}"
                )
