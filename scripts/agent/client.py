"""Model access through OpenRouter, a response cache and a spend ledger (Plan 05).

The ledger is a hard refusal rather than a warning: a run that would take the total past the cap
does not start. Variant's entire evaluation cost $0.98 across 1,274 calls, so the $5 set in
decision D25 leaves room for a comparison and a demonstration without leaving room for an accident.

The cache makes a repeated run free and deterministic, which is what lets the tests exercise the
loop without spending anything.
"""

import json
import os
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

BUDGET_USD = 5.0  # Plan 05, decision D25: a hard cap across every agent run
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"  # decision D22, as Variant uses
BASE_URL = "https://openrouter.ai/api/v1"


class BudgetError(RuntimeError):
    """The spend cap would be exceeded. Raise the cap deliberately or stop."""


def read_env(path: Path) -> dict[str, str]:
    """A minimal .env reader. The file is git-ignored and is the user's to create."""
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip("'\"")
    return values


@dataclass
class Ledger:
    path: Path
    spent_usd: float = 0.0
    calls: int = 0
    limit_usd: float = BUDGET_USD

    @classmethod
    def load(cls, path: Path, limit_usd: float = BUDGET_USD) -> "Ledger":
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(path, data.get("spent_usd", 0.0), data.get("calls", 0), limit_usd)
        return cls(path, limit_usd=limit_usd)

    def check(self) -> None:
        if self.spent_usd >= self.limit_usd:
            raise BudgetError(
                f"spent ${self.spent_usd:.4f} of the ${self.limit_usd:.2f} cap; raise "
                "BUDGET_USD in scripts/agent/client.py deliberately if more runs are needed"
            )

    def record(self, cost: float) -> None:
        self.spent_usd += cost
        self.calls += 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps({"spent_usd": round(self.spent_usd, 6), "calls": self.calls}, indent=1)
            + "\n",
            encoding="utf-8",
        )


@dataclass
class Reply:
    content: str
    tool_calls: list
    tokens: tuple[int, int]
    cost: float
    cached: bool


@dataclass
class Client:
    model: str = DEFAULT_MODEL
    api_key: str = ""
    cache: Path | None = None
    ledger: Ledger | None = None
    # Replicates must reach the model. Without this the cache would return the first run's
    # reply and three independent runs would be one run reported three times.
    nonce: str = ""
    _client: object = field(default=None, repr=False)

    def _key(self, messages: list, tools: list) -> str:
        blob = json.dumps(
            {"model": self.model, "messages": messages, "tools": tools, "nonce": self.nonce},
            sort_keys=True,
        )
        return sha256(blob.encode("utf-8")).hexdigest()

    def complete(self, messages: list, tools: list) -> Reply:
        digest = self._key(messages, tools)
        path = self.cache / digest[:2] / f"{digest}.json" if self.cache else None
        if path and path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return Reply(data["content"], data["tool_calls"], tuple(data["tokens"]), 0.0, True)

        if self.ledger:
            self.ledger.check()
        if not self.api_key:
            raise RuntimeError(
                "no API key. Put OPENROUTER_API_KEY in ligand/.env, which is git-ignored "
                "(Plan 05, decision D22)."
            )
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(base_url=BASE_URL, api_key=self.api_key)

        response = self._client.chat.completions.create(
            model=self.model, messages=messages, tools=tools, temperature=0
        )
        choice = response.choices[0].message
        usage = response.usage
        tool_calls = [
            {
                "id": call.id,
                "name": call.function.name,
                "arguments": call.function.arguments,
            }
            for call in (choice.tool_calls or [])
        ]
        cost = float(getattr(usage, "cost", 0.0) or 0.0)
        tokens = (usage.prompt_tokens, usage.completion_tokens)
        if self.ledger:
            self.ledger.record(cost)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(
                    {
                        "content": choice.content or "",
                        "tool_calls": tool_calls,
                        "tokens": list(tokens),
                    },
                    indent=1,
                )
                + "\n",
                encoding="utf-8",
            )
        return Reply(choice.content or "", tool_calls, tokens, cost, False)


def load_client(root: Path, model: str = DEFAULT_MODEL) -> Client:
    env = read_env(root / ".env")
    return Client(
        model=model,
        api_key=env.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY", "")),
        cache=root / "runs" / "cache",
        ledger=Ledger.load(root / "runs" / "ledger.json"),
    )
