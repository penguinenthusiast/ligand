"""The single place the existing scripts are reached from.

``scripts/`` is a directory of runnable files rather than an installed package, so the import path
is prepared here once and nothing else in the API touches ``sys.path``. Every name below is
imported, never reimplemented. That is the architectural rule of this milestone: the interface
answers with the same functions the command line runs, so a screen shown in a browser and a screen
run from a terminal cannot disagree.

The cohort and the tool context are read once at import and shared. Both are read-only.
"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = str(ROOT / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from agent.fixed import run  # noqa: E402
from egfr_baseline import read_compounds  # noqa: E402
from egfr_screen import (  # noqa: E402
    FIELDS,
    ColumnError,
    order_entries,
    rows_from_text,
    shortlist_csv,
    shortlist_rows,
)
from egfr_shortlist import context  # noqa: E402

LEDGER = ROOT / "reports" / "egfr-activity-ledger.csv"
EXAMPLE = ROOT / "data" / "screens" / "example-screen.csv"

__all__ = ["ColumnError", "FIELDS", "EXAMPLE", "ROOT", "cohort", "screen_text", "tools"]


@lru_cache(maxsize=1)
def cohort() -> list:
    """Every compound the cohort holds, with its series and whether its label is a limit."""
    return read_compounds(LEDGER.read_bytes())


@lru_cache(maxsize=1)
def tools():
    """The three M3 tools bound to the frozen cohort and the frozen thresholds."""
    return context()


def screen_text(text: str) -> dict:
    """Screen one CSV given as text. Nothing is written to disk at any point.

    Raises ColumnError when the structure column cannot be identified, which the API turns into a
    400 carrying the detector's own sentence.
    """
    rows, structure, identifier = rows_from_text(text)
    shortlist, calls = run(tools(), rows)
    scored = {result["id"]: result for result in calls["scored"]}
    source = {row["id"]: row["text"] for row in rows}
    entries = order_entries(shortlist.entries)
    # Entries come back in the order the shortlist reports them. The intake screen shows the same
    # rows in the order they appeared in the file, so each row carries where it came from.
    position = {row["id"]: index for index, row in enumerate(rows)}
    reported = shortlist_rows(entries, scored, source)
    for row in reported:
        row["source_index"] = position.get(row["id"], len(position))
    return {
        "columns": {"structure": structure, "identifier": identifier},
        "rows": len(rows),
        "summary": shortlist.summary,
        "entries": reported,
        # The same bytes write_csv puts on disk, so the download and the command line agree.
        "csv": shortlist_csv(entries, scored, source),
    }
