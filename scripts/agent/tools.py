"""The three typed tools (Plan 05).

Everything the agent knows about Ligand arrives through one of these. They are the fence: the
schemas make a request outside their shape impossible to express, which is stronger than asking a
model not to make it. The fixed workflow calls exactly the same functions, so any difference
between the two comes from how they are called and not from what was available.

All three read the frozen snapshot. None of them reaches the network.
"""

import csv
import re
from dataclasses import dataclass
from io import StringIO
from math import log10

from egfr_baseline import MORGAN_GENERATOR, REPORTS
from egfr_gate import decide, matched_chemotype
from rdkit import Chem, RDLogger
from rdkit.Chem.inchi import MolToInchiKey
from rdkit.Chem.MolStandardize import rdMolStandardize

RDLogger.DisableLog("rdApp.*")

MAX_COMPOUNDS = 50
MAX_EVIDENCE_RECORDS = 20
CHEMBL_ID = re.compile(r"^CHEMBL\d+$", re.IGNORECASE)
# Failure reasons are a closed set, so a row that could not be read cannot be narrated into one
# that could. Anything unrecognised becomes "unparseable" rather than a new explanation.
REASONS = (
    "empty",
    "unparseable",
    "looks_like_a_name",
    "unknown_identifier",
    "no_atoms",
)


@dataclass(frozen=True)
class ToolContext:
    """Everything the tools may read, assembled once and shared by both workflows."""

    train: list
    gate: dict
    rows_by_parent: dict
    documents: dict
    smiles_by_parent: dict

    @classmethod
    def load(cls, train: list, gate: dict, documents: dict) -> "ToolContext":
        ledger = (REPORTS / "egfr-activity-ledger.csv").read_bytes()
        rows_by_parent: dict[str, list[dict]] = {}
        smiles_by_parent: dict[str, str] = {}
        for row in csv.DictReader(StringIO(ledger.decode("utf-8"), newline="")):
            if row["disposition"] not in ("include", "include_limit"):
                continue
            rows_by_parent.setdefault(row["parent_id"], []).append(row)
            smiles_by_parent.setdefault(row["parent_id"], row["reported_smiles"])
        return cls(train, gate, rows_by_parent, documents, smiles_by_parent)


def _standardize(molecule) -> tuple[object, bool]:
    """Canonical form, and whether a salt or counter-ion was removed."""
    fragments = Chem.GetMolFrags(molecule, asMols=True, sanitizeFrags=False)
    stripped = len(fragments) > 1
    if stripped:
        molecule = max(fragments, key=lambda m: m.GetNumHeavyAtoms())
    return rdMolStandardize.Uncharger().uncharge(molecule), stripped


def validate_structures(ctx: ToolContext, args: dict) -> dict:
    """Parse and standardize what was written, or fail the row explicitly.

    A structure is never guessed. A compound name has no reliable offline resolution, and a model
    asked for one from memory will sometimes produce a plausible wrong molecule, which would leave
    everything downstream correct about the wrong compound (Plan 05, decision D23).
    """
    rows = args.get("rows") or []
    if len(rows) > MAX_COMPOUNDS:
        raise ValueError(f"at most {MAX_COMPOUNDS} rows per call, received {len(rows)}")
    ok, failed = [], []
    for row in rows:
        identifier = str(row.get("id", "")).strip()
        text = str(row.get("text", "")).strip()
        if not text:
            failed.append({"id": identifier, "reason": "empty"})
            continue
        source = "smiles"
        if CHEMBL_ID.match(text):
            resolved = ctx.smiles_by_parent.get(text.upper())
            if resolved is None:
                failed.append({"id": identifier, "reason": "unknown_identifier"})
                continue
            molecule, source = Chem.MolFromSmiles(resolved), "chembl_id"
        elif text.upper().startswith("INCHI="):
            molecule, source = Chem.MolFromInchi(text), "inchi"
        else:
            molecule = Chem.MolFromSmiles(text)
        if molecule is None:
            # Letters and spaces with no bond or ring characters is a name, not a structure.
            looks_like_prose = bool(re.fullmatch(r"[A-Za-z][A-Za-z \-']*", text))
            failed.append(
                {"id": identifier, "reason": "looks_like_a_name" if looks_like_prose else "unparseable"}
            )
            continue
        if molecule.GetNumAtoms() == 0:
            failed.append({"id": identifier, "reason": "no_atoms"})
            continue
        parent, stripped = _standardize(molecule)
        ok.append(
            {
                "id": identifier,
                "smiles": Chem.MolToSmiles(parent, isomericSmiles=True),
                "inchikey": MolToInchiKey(parent),
                "read_as": source,
                "salt_stripped": stripped,
            }
        )
    return {"ok": ok, "failed": failed}


def score_compounds(ctx: ToolContext, args: dict) -> dict:
    """Run the frozen gate and return one of three outcomes per compound.

    The gate decides before the agent sees anything, so a refusal arrives already made. There is no
    way to ask this tool for a raw prediction, and the threshold is never returned.

    When the gate does answer, the figure is the nearest analogue's measured potency. Above the
    threshold that rule has the lower error in the frozen calibration, 0.670 against 0.850 pIC50
    for the training median, which is the whole premise of requiring an analogue.
    """
    compounds = args.get("compounds") or []
    if len(compounds) > MAX_COMPOUNDS:
        raise ValueError(f"at most {MAX_COMPOUNDS} compounds per call, received {len(compounds)}")
    results = []
    for entry in compounds:
        identifier = str(entry.get("id", "")).strip()
        molecule = Chem.MolFromSmiles(str(entry.get("smiles", "")))
        if molecule is None:
            raise ValueError(f"compound {identifier!r} was not validated before scoring")
        fingerprint = MORGAN_GENERATOR.GetFingerprint(molecule)
        from rdkit import DataStructs

        similarities = DataStructs.BulkTanimotoSimilarity(
            fingerprint, [compound.fingerprint for compound in ctx.train]
        )
        best = max(range(len(ctx.train)), key=similarities.__getitem__)
        neighbor, similarity = ctx.train[best], similarities[best]
        row = {
            "similarity": similarity,
            "neighbor_pic50": neighbor.pic50,
            "neighbor_censored": neighbor.censored,
            "neighbor_chemotype": neighbor.series,
        }
        outcome, reason = decide(row, "neighbor", ctx.gate)
        result = {
            "id": identifier,
            "outcome": outcome,
            "reason": reason,
            "nearest_parent_id": neighbor.parent_id,
            "nearest_tanimoto": round(similarity, 4),
        }
        if outcome == "estimate":
            result["value_nm"] = float(f"{10 ** (9 - neighbor.pic50):.4g}")
            result["chemotype"] = matched_chemotype(row, ctx.gate)
        results.append(result)
    return {"results": results}


def lookup_evidence(ctx: ToolContext, args: dict) -> dict:
    """The measured records behind an outcome, with identifiers that exist.

    Every field is copied from the frozen snapshot, which is what makes a citation checkable: an
    identifier the agent did not receive here cannot be supported.
    """
    parent_ids = [str(p).strip() for p in (args.get("parent_ids") or [])]
    if len(parent_ids) > MAX_EVIDENCE_RECORDS:
        raise ValueError(
            f"at most {MAX_EVIDENCE_RECORDS} compounds per call, received {len(parent_ids)}"
        )
    records, unknown = [], []
    for parent_id in parent_ids:
        rows = ctx.rows_by_parent.get(parent_id)
        if not rows:
            unknown.append(parent_id)
            continue
        for row in rows:
            document = ctx.documents.get(row["document_id"], {})
            value = float(row["value"])
            records.append(
                {
                    "activity_id": row["activity_id"],
                    "parent_id": parent_id,
                    "relation": row["relation"],
                    "value_nm": value,
                    "pic50": round(9 - log10(value), 2) if value > 0 else None,
                    "series": row["series"],
                    "assay_id": row["assay_id"],
                    "document_id": row["document_id"],
                    "doi": document.get("doi"),
                    "year": document.get("year"),
                }
            )
    return {"records": records, "unknown_parent_ids": unknown}


TOOLS = {
    "validate_structures": validate_structures,
    "score_compounds": score_compounds,
    "lookup_evidence": lookup_evidence,
}

SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "validate_structures",
            "description": (
                "Parse and standardize structures written as SMILES, InChI or a ChEMBL parent "
                "identifier. Returns the ones that read and an explicit failure for each one that "
                "did not. Compound names are not resolved and are reported as failures."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "rows": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string", "description": "your label for this row"},
                                "text": {"type": "string", "description": "the structure as written"},
                            },
                            "required": ["id", "text"],
                        },
                    }
                },
                "required": ["rows"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "score_compounds",
            "description": (
                "Decide what Ligand may say about each validated compound. Returns one of three "
                "outcomes: 'estimate' with a potency and the chemotype it came from, "
                "'analogues_only' when no measured analogue is close enough, or "
                "'below_measured_range' when the estimate falls at or under the weakest measured "
                "value. Only pass structures that validate_structures accepted."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "compounds": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "smiles": {
                                    "type": "string",
                                    "description": "the standardized SMILES returned by validate_structures",
                                },
                            },
                            "required": ["id", "smiles"],
                        },
                    }
                },
                "required": ["compounds"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_evidence",
            "description": (
                "Return the measured records for given ChEMBL parent compounds: reported value "
                "with its relation, assay, document and DOI. Use it to support what you report, "
                f"including for refusals. At most {MAX_EVIDENCE_RECORDS} compounds per call."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "parent_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["parent_ids"],
            },
        },
    },
]
