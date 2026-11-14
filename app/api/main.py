"""Ligand's workbench API: three endpoints over the pipeline M1 to M4 built.

Run it with::

    uv run uvicorn app.api.main:app --reload

There is no chemistry in this file. Every answer comes from a function in ``scripts/`` that the
command line also calls, and every figure on the coverage map is read out of a committed report.
The rule is not stylistic: a second implementation would agree with the measurements on the day it
was written and drift afterwards, and this project has already had two figures go stale that way.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .comparison import load_comparison
from .coverage import load_coverage
from .models import Comparison, Coverage, Screen, entry_from_row
from .pipeline import EXAMPLE, ROOT, ColumnError, cohort, screen_text

# A screening file is a compound list, not a dataset. Ten thousand rows would be a different
# product; this cap keeps one request from occupying the server and is well above any real screen.
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
BUILT_FRONTEND = Path(__file__).resolve().parents[1] / "web" / "dist"

app = FastAPI(
    title="Ligand",
    summary="An auditable compound screening workbench for wild-type EGFR.",
    version="0.1.0",
)

# Read once, at import. If a report has moved or changed shape this raises here and the server
# does not start, which is the intended behaviour: a workbench that silently serves an empty
# coverage map is worse than one that refuses to come up.
COVERAGE = load_coverage(ROOT, cohort())
COMPARISON = load_comparison(ROOT)


@app.get("/api/coverage", response_model=Coverage)
def coverage() -> dict:
    """What chemistry Ligand holds, and the threshold that decides what it will answer."""
    return COVERAGE


@app.get("/api/agent", response_model=Comparison)
def agent() -> dict:
    """The measured comparison, the nine recorded runs and what they cost.

    Read from committed files at startup. No model is called here, and nothing is recounted: the
    totals are the report's own (Plan 08, decision D40).
    """
    return COMPARISON


@app.get("/api/example", response_class=PlainTextResponse)
def example() -> str:
    """The bundled example screen, so the interface can be tried with nothing to hand."""
    if not EXAMPLE.exists():
        raise HTTPException(status_code=404, detail="the example screen is not installed")
    return EXAMPLE.read_text(encoding="utf-8")


@app.post("/api/screen", response_model=Screen)
async def screen(file: UploadFile = File(...)) -> dict:
    """Screen one CSV. The upload is read in memory and is never written to disk."""
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"that file is larger than {MAX_UPLOAD_BYTES // 1024 // 1024} MB",
        )
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="this file is not text Ligand can read. A CSV exported as UTF-8 works.",
        ) from None

    try:
        result = screen_text(text)
    except ColumnError as error:
        # The detector's own sentence, which names the columns it did see rather than guessing.
        raise HTTPException(status_code=400, detail=str(error)) from None

    entries = [entry_from_row(row) for row in result["entries"]]
    return {
        "filename": file.filename or "screen.csv",
        "rows": result["rows"],
        "columns": result["columns"],
        "counts": Counter(entry.outcome for entry in entries),
        "entries": entries,
        "csv": result["csv"],
    }


# The built interface, when there is one. Mounted last so it never shadows /api.
if BUILT_FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=BUILT_FRONTEND, html=True), name="web")
