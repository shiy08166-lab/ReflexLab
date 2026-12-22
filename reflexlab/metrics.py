"""Metrics retain every attempt, refusal, miss and timeout."""

from __future__ import annotations

import math
import statistics
from typing import Iterable


def describe(values: Iterable[float]) -> dict:
    xs = sorted(float(x) for x in values if x is not None and math.isfinite(float(x)))
    if not xs:
        return {"n": 0, "mean_ms": None, "p50_ms": None, "p95_ms": None}
    return {
        "n": len(xs),
        "mean_ms": round(statistics.mean(xs), 3),
        "p50_ms": round(statistics.median(xs), 3),
        "p95_ms": round(xs[max(0, math.ceil(0.95 * len(xs)) - 1)], 3),
    }


def reaction_summary(rows: list[dict], elapsed_ms: float) -> dict:
    hits = [r for r in rows if r["outcome"] == "hit"]
    return {
        "targets_presented": len(rows),
        "hits": len(hits),
        "misses": sum(r["outcome"] == "miss" for r in rows),
        "timeouts": sum(r["outcome"] == "timeout" for r in rows),
        "aborted_or_error": sum(r["outcome"] in ("aborted", "error") for r in rows),
        "hit_rate": len(hits) / len(rows) if rows else None,
        "hits_per_minute": len(hits) * 60000 / max(1, elapsed_ms),
        "elapsed_ms": elapsed_ms,
        "hit_latency": describe(r["latency_ms"] for r in hits),
        "all_target_latency_including_timeouts": describe(
            r["latency_ms"] for r in rows
        ),
        "capture_and_decision": describe(r.get("perception_ms") for r in rows),
    }


def workflow_summary(tasks: list[dict], stages: list[dict]) -> dict:
    verified = [s for s in stages if s["success"]]
    return {
        "tasks_attempted": len(tasks),
        "task_successes": sum(t["success"] for t in tasks),
        "task_success_rate": sum(t["success"] for t in tasks) / len(tasks)
        if tasks
        else None,
        "stages_attempted": len(stages),
        "stages_verified": len(verified),
        "stage_success_rate": len(verified) / len(stages) if stages else None,
        "fallbacks": sum(s["fallback"] for s in stages),
        "fallback_rate": sum(s["fallback"] for s in stages) / len(stages)
        if stages
        else None,
        "first_click_attempts": sum(bool(s["first_click_attempted"]) for s in stages),
        "first_click_correct": sum(bool(s["first_click_correct"]) for s in stages),
        "incorrect_native_clicks": sum(s.get("incorrect_clicks", 0) for s in stages),
        "verified_stage_latency": describe(s["elapsed_ms"] for s in verified),
        "all_stage_latency": describe(s["elapsed_ms"] for s in stages),
        "task_total_latency": describe(t["elapsed_ms"] for t in tasks),
        "planning_latency": describe(t.get("planning_ms") for t in tasks),
    }
