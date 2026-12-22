"""Model adapters. No network calls occur until explicitly selected."""

from __future__ import annotations

import difflib
import re
import time
from dataclasses import dataclass
from typing import Any, Sequence


@dataclass(frozen=True)
class Candidate:
    id: str
    label: str


@dataclass(frozen=True)
class Decision:
    id: str
    confidence: float
    model: str
    milliseconds: float
    tier: str | None = None


def now() -> float:
    return time.perf_counter() * 1000


def validate(
    data: dict[str, Any],
    candidates: Sequence[Candidate],
    model: str,
    elapsed: float,
    tier: str | None = None,
) -> Decision:
    if not isinstance(data, dict):
        raise ValueError("Decision is not an object")
    choice = data.get("id")
    conf = data.get("confidence")
    if choice not in {c.id for c in candidates}:
        raise ValueError("Decision referenced an unavailable candidate")
    if (
        isinstance(conf, bool)
        or not isinstance(conf, (float, int))
        or not 0 <= conf <= 1
    ):
        raise ValueError("Invalid confidence value")
    return Decision(choice, float(conf), model, elapsed, tier)


def candidate_payload(candidates: Sequence[Candidate]) -> list[dict[str, str]]:
    return [{"id": c.id, "label": c.label} for c in candidates]


class LocalRanker:
    """Transparent lightweight baseline, NOT a neural decision model or calibrated confidence."""

    model = "lexical-ranker-baseline"

    def choose(self, intent: str, candidates: Sequence[Candidate]) -> Decision:
        started = now()

        def tokens(s: str) -> set[str]:
            return set(re.findall(r"[a-z0-9]+", s.lower()))

        a = tokens(intent)

        def score(c: Candidate) -> float:
            b = tokens(c.label)
            overlap = len(a & b) / max(1, len(b))
            sim = difflib.SequenceMatcher(None, intent.lower(), c.label.lower()).ratio()
            return 0.75 * overlap + 0.25 * sim

        ranked = sorted(candidates, key=score, reverse=True)
        s = score(ranked[0])
        margin = s - (score(ranked[1]) if len(ranked) > 1 else 0)
        return Decision(ranked[0].id, min(1.0, s + margin), self.model, now() - started)


class Stopped(RuntimeError):
    pass
