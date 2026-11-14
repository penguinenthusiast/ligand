"""The response shapes, which are the contract.

The four outcomes are four separate models in a tagged union rather than one model with a lot of
optional fields. That is deliberate. Only ``estimate`` carries a potency figure, and a model that
made ``estimate_nm`` optional everywhere would let a half-built answer reach the screen and show a
blank where a refusal belongs. Here the server cannot serialise an estimate without its analogue,
its distance and its citation, and cannot attach a potency to a refusal at all.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


def _float(value) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _citations(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


class Spread(BaseModel):
    min: float
    max: float
    median: float


class Chemotype(BaseModel):
    name: str
    short: str
    compounds: int
    exact: int
    censored: int
    source_reviewed: int
    answerable: bool
    nearest_in_series: Spread


class Alongside(BaseModel):
    name: str
    compounds: int


class Cohort(BaseModel):
    compounds: int
    chemotypes: int
    answerable: int
    source_reviewed: int
    alongside: list[Alongside]


class Threshold(BaseModel):
    analogue_similarity: float
    measured_floor_pic50: float
    measured_failures: int
    frozen_on: str


class PairScope(Spread):
    pairs: int
    clearing: int


class ReachScope(BaseModel):
    clearing: int
    of: int


class Coverage(BaseModel):
    target: str
    promise: str
    cohort: Cohort
    threshold: Threshold
    chemotypes: list[Chemotype]
    pairs: dict[str, PairScope]
    reach: dict[str, ReachScope]


class Columns(BaseModel):
    structure: str
    identifier: str | None


class _Entry(BaseModel):
    id: str
    input: str
    reason: str
    note: str
    source_index: int  # where the row sat in the uploaded file, so file order can be restored


class Estimate(_Entry):
    outcome: Literal["estimate"]
    rank: int
    estimate_nm: float
    chemotype: str
    nearest_analogue: str
    tanimoto: float
    citations: list[str]


class BelowMeasuredRange(_Entry):
    outcome: Literal["below_measured_range"]
    nearest_analogue: str
    tanimoto: float
    citations: list[str]


class AnaloguesOnly(_Entry):
    outcome: Literal["analogues_only"]
    nearest_analogue: str
    tanimoto: float
    citations: list[str]


class Failed(_Entry):
    """A row that never became a compound: a name, an unreadable string, or an empty cell."""

    outcome: Literal["failed"]


Entry = Annotated[
    Union[Estimate, BelowMeasuredRange, AnaloguesOnly, Failed],
    Field(discriminator="outcome"),
]


class Screen(BaseModel):
    filename: str
    rows: int
    columns: Columns
    counts: dict[str, int]
    entries: list[Entry]
    csv: str


def entry_from_row(row: dict) -> Entry:
    """Turn one flat shortlist row into the model its outcome requires."""
    common = {
        "id": row["id"],
        "input": row["input"],
        "reason": row["reason"],
        "note": row["note"],
        "source_index": row["source_index"],
    }
    outcome = row["outcome"]
    if outcome == "failed":
        return Failed(outcome="failed", **common)

    analogue = {
        "nearest_analogue": row["nearest_analogue"],
        "tanimoto": _float(row["tanimoto"]),
        "citations": _citations(row["citations"]),
    }
    if outcome == "estimate":
        return Estimate(
            outcome="estimate",
            rank=int(row["rank"]),
            estimate_nm=_float(row["estimate_nm"]),
            chemotype=row["chemotype"],
            **analogue,
            **common,
        )
    if outcome == "below_measured_range":
        return BelowMeasuredRange(outcome="below_measured_range", **analogue, **common)
    if outcome == "analogues_only":
        return AnaloguesOnly(outcome="analogues_only", **analogue, **common)
    raise ValueError(f"unknown outcome {outcome!r}")
