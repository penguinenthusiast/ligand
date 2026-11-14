"""Freeze the API's own answers so the three screens can be published without a server (D34).

    uv run python scripts/build_fixtures.py

Unlike the other scripts here this one needs the project environment rather than a PEP 723 header,
because it imports the API. It calls the real endpoints and writes what they return, so a fixture
is measured output rather than a mock-up. `tests/test_api.py` fails if a committed fixture stops
matching what the API produces, which is what keeps the published copy honest.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIXTURES = ROOT / "app" / "web" / "src" / "fixtures"


def build() -> dict[str, object]:
    from fastapi.testclient import TestClient

    from app.api.main import app
    from app.api.pipeline import EXAMPLE

    client = TestClient(app)
    coverage = client.get("/api/coverage")
    coverage.raise_for_status()
    agent = client.get("/api/agent")
    agent.raise_for_status()
    with EXAMPLE.open("rb") as stream:
        screen = client.post(
            "/api/screen", files={"file": (EXAMPLE.name, stream, "text/csv")}
        )
    screen.raise_for_status()
    return {"coverage": coverage.json(), "screen": screen.json(), "agent": agent.json()}


def main() -> int:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    for name, payload in build().items():
        path = FIXTURES / f"{name}.json"
        path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
