"""Coverage figures, read out of the committed reports rather than retyped.

Every number served here comes from a file a script wrote: the chemotype table, the pair
statistics and the reach table from ``reports/egfr-coverage-map.md``; the exact and censored
split from ``reports/egfr-activity-ledger.csv``; the gate threshold from
``data/egfr-cohort/gate-thresholds.yaml``.

Nothing in this module is a figure typed from a report, which is the whole point. Twice in this
project a true number was computed correctly and then went stale in prose, so the interface is
not allowed to hold its own copy. ``tests/test_coverage_api.py`` fails the build if the two
sources ever disagree, and anything that cannot be found raises here rather than serving a
plausible-looking blank.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

RANGE = re.compile(r"([\d.]+)\s*[–—-]\s*([\d.]+)\s*,\s*median\s*([\d.]+)")
OF = re.compile(r"(\d+)\s+of\s+(\d+)")
ANSWERABLE = re.compile(r"chemotypes it can answer for today are:\s*([^.]+)\.")
NON_SERIES = re.compile(r"not chemotypes[^:]*:\s*(.+?)\.", re.S)


class CoverageError(RuntimeError):
    """A report could not be read. Better to fail at startup than to serve an empty map."""


def _clean(cell: str) -> str:
    return cell.replace("**", "").replace("“", '"').replace("”", '"').strip()


def _int(cell: str) -> int:
    text = _clean(cell).replace(",", "")
    if not text.isdigit():
        raise CoverageError(f"expected a whole number, found {cell!r}")
    return int(text)


def _spread(cell: str) -> dict:
    found = RANGE.search(_clean(cell))
    if not found:
        raise CoverageError(f"expected 'low - high, median m', found {cell!r}")
    low, high, median = (float(g) for g in found.groups())
    return {"min": low, "max": high, "median": median}


def _tables(text: str) -> list[list[list[str]]]:
    """Every pipe table in the document, as lists of cells. Separator rows are dropped."""
    tables, current = [], []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if not all(set(cell) <= set("-: ") and cell for cell in cells):
                current.append(cells)
            continue
        if current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables


def _table_with(tables: list[list[list[str]]], *headings: str) -> list[list[str]]:
    for table in tables:
        header = " ".join(_clean(cell).lower() for cell in table[0])
        if all(heading.lower() in header for heading in headings):
            return table[1:]
    raise CoverageError(f"no table whose header mentions {', '.join(headings)}")


def _promise(text: str) -> str:
    quoted = [
        line.strip()[1:].strip()
        for line in text.splitlines()
        if line.strip().startswith(">")
    ]
    if not quoted:
        raise CoverageError("the promise blockquote is missing from the coverage map")
    return " ".join(quoted)


def _label_counts(compounds: list) -> dict[str, dict[str, int]]:
    """Exact values and measured limits per series, over the cohort as the scripts build it.

    An earlier version of this counted rows in the activity ledger directly and got the wrong
    answer, because deciding which rows become compounds is cohort logic that lives in
    ``read_compounds``: several parents carry both an exact measurement and a limit, and the ledger
    holds rows the cohort does not keep. Counting the cohort objects instead is both correct and
    the rule this milestone is built on — the API does not re-derive anything.
    """
    counts: dict[str, dict[str, int]] = {}
    for compound in compounds:
        tally = counts.setdefault(
            compound.series, {"exact": 0, "censored": 0, "compounds": 0}
        )
        tally["censored" if compound.censored else "exact"] += 1
        tally["compounds"] += 1
    if not counts:
        raise CoverageError("the cohort is empty")
    return counts


def short_name(series: str) -> str:
    """'Pyrazolopyrimidine analogues' reads as 'Pyrazolopyrimidines' on a map."""
    return series[: -len(" analogues")] + "s" if series.endswith(" analogues") else series


def load_coverage(root: Path, compounds: list) -> dict:
    """Read every figure the home screen shows. Raises rather than guessing.

    ``compounds`` is the cohort as ``egfr_baseline.read_compounds`` builds it, passed in so this
    module stays a reader of files and the chemistry is loaded in exactly one place.
    """
    report = root / "reports" / "egfr-coverage-map.md"
    thresholds = root / "data" / "egfr-cohort" / "gate-thresholds.yaml"
    for path in (report, thresholds):
        if not path.exists():
            raise CoverageError(f"missing {path.relative_to(root)}")

    text = report.read_text(encoding="utf-8")
    tables = _tables(text)
    frozen = yaml.safe_load(thresholds.read_text(encoding="utf-8"))
    labels = _label_counts(compounds)

    answerable = ANSWERABLE.search(text)
    if not answerable:
        raise CoverageError("the coverage map does not say which chemotypes are answerable")
    answers_for = {part.strip().lower() for part in answerable.group(1).split(",")}

    chemotypes = []
    for name, compounds, reviewed, spread in _table_with(tables, "chemotype", "compounds"):
        series = _clean(name)
        stem = short_name(series)[:-1].lower()
        counted = labels.get(series)
        if counted is None:
            raise CoverageError(f"the ledger has no rows for {series!r}")
        if counted["compounds"] != _int(compounds):
            raise CoverageError(
                f"{series}: the ledger holds {counted['compounds']} compounds but the coverage "
                f"map says {_clean(compounds)}"
            )
        chemotypes.append(
            {
                "name": series,
                "short": short_name(series),
                "compounds": _int(compounds),
                "exact": counted["exact"],
                "censored": counted["censored"],
                "source_reviewed": _int(reviewed),
                "answerable": stem in answers_for,
                "nearest_in_series": _spread(spread),
            }
        )
    if not chemotypes:
        raise CoverageError("the chemotype table is empty")

    pairs = {}
    for scope, count, spread, clearing in _table_with(tables, "pairs", "clearing"):
        key = "within" if "within" in _clean(scope).lower() else "across"
        pairs[key] = {"pairs": _int(count), "clearing": _int(clearing), **_spread(spread)}
    if set(pairs) != {"within", "across"}:
        raise CoverageError("the pair table needs a within-series and an across-series row")

    reach = {}
    for scope, clearing in _table_with(tables, "closest analogue", "clearing"):
        found = OF.search(_clean(clearing))
        if not found:
            raise CoverageError(f"expected 'n of m', found {clearing!r}")
        key = "inside" if "inside" in _clean(scope).lower() else "outside"
        reach[key] = {"clearing": int(found.group(1)), "of": int(found.group(2))}
    if set(reach) != {"inside", "outside"}:
        raise CoverageError("the reach table needs an inside and an outside row")

    other = NON_SERIES.search(text)
    alongside = []
    if other:
        for part in other.group(1).replace("\n", " ").split(","):
            named = re.match(r"\s*(.+?)\s*\((\d+)\)\s*$", part)
            if named:
                alongside.append({"name": named.group(1), "compounds": int(named.group(2))})

    gate_a, gate_b = frozen["gate_a"], frozen["gate_b"]
    return {
        "target": "wild-type EGFR",
        "promise": _promise(text),
        "cohort": {
            "compounds": sum(c["compounds"] for c in chemotypes),
            "chemotypes": len(chemotypes),
            "answerable": sum(1 for c in chemotypes if c["answerable"]),
            "source_reviewed": sum(c["source_reviewed"] for c in chemotypes),
            "alongside": alongside,
        },
        "threshold": {
            "analogue_similarity": float(gate_a["analogue_similarity"]),
            "measured_floor_pic50": float(gate_b["measured_floor_pic50"]),
            "measured_failures": int(gate_b["measured_failures"]),
            "frozen_on": str(frozen["frozen_on"]),
        },
        "chemotypes": chemotypes,
        "pairs": pairs,
        "reach": reach,
    }
