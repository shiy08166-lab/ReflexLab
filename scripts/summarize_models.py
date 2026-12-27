"""Summarize local trial receipts without printing goals, labels, paths or keys."""

import argparse
import json
import math
from pathlib import Path
import re

from reflexlab.metrics import describe


def milliseconds(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("Expected finite, nonnegative milliseconds")
    return value


def receipt(path):
    """Accept an app report or its archived raw.json plus planner.json copy."""
    task = json.loads(path.read_text(encoding="utf-8"))
    task_id = task["id"]
    if not re.fullmatch("[0-9a-f]{16}", task_id):
        raise ValueError("Invalid task ID")
    if task["phase"] not in {"done", "stopped", "failed"}:
        raise ValueError("Choose terminal tasks only")
    models = task["models"]
    policy = models.get("policy", "serial")  # Early Alpha 2 used every-step decisions.
    phase = task["phase"]
    planned = task["plan"]["count"]
    steps = task["steps"]
    if (
        policy not in ("serial", "adaptive")
        or type(planned) is not int
        or not 1 <= planned <= 3
        or len(steps) > planned
        or (phase == "done" and len(steps) != planned)
    ):
        raise ValueError("Inconsistent task")
    local = 0
    times = []
    for step in steps:
        choice = step["decision"]
        source = choice.get("source", "model" if policy == "serial" else None)
        if source not in ("local", "model") or choice["accepted"] is not True:
            raise ValueError("Missing verified decision")
        local += source == "local"
        times.append(milliseconds(step["elapsed_ms"]))
    plans = models["planner_requests"]
    calls = models["decision_requests"]
    if (
        type(plans) is not int
        or plans not in (0, 1)
        or type(calls) is not int
        or not len(steps) - local <= calls <= planned - local
    ):
        raise ValueError("Inconsistent model counts")
    total = milliseconds(task["total_ms"])
    if sum(times) > total + 0.005:
        raise ValueError("Step times exceed the task clock")
    settled = total
    timing = models
    if policy == "adaptive" and plans:
        # A planner can finish after the immutable task record is saved.
        sidecar = (
            path.with_name("planner.json")
            if path.name == "raw.json"
            else path.parent / "planning" / (task_id + ".json")
        )
        if sidecar.is_file():
            timing = json.loads(sidecar.read_text(encoding="utf-8"))
            if timing["task_id"] != task_id:
                raise ValueError("Planner receipt belongs to another task")
        end = timing.get("planner_end_ms")
        settled = max(total, milliseconds(end)) if end is not None else None
    return dict(
        id=task_id,
        policy=policy,
        success=phase == "done",
        times=times,
        task_ms=total,
        settled_ms=settled,
        planned=planned,
        local=local,
        plans=plans,
        planner_state=timing.get("planner_state") if plans else None,
        calls=calls,
    )


def summarize(rows):
    rows = list(rows)
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Supply at least one task and no duplicates")
    if len({r["policy"] for r in rows}) != 1:
        raise ValueError("Summarize each policy separately")
    times = [ms for row in rows for ms in row["times"]]
    planned = sum(r["planned"] for r in rows)
    local = sum(r["local"] for r in rows)
    plans = sum(r["plans"] for r in rows)
    ready = sum(r["planner_state"] == "ready" for r in rows)
    failed = sum(r["planner_state"] == "failed" for r in rows)
    calls = sum(r["calls"] for r in rows)
    completed = sum(r["success"] for r in rows)
    return dict(
        policy=rows[0]["policy"],
        tasks=len(rows),
        completed=completed,
        success_rate=completed / len(rows),
        steps_planned=planned,
        steps_verified=len(times),
        verified_step_ms=describe(times),
        task_ms=describe(r["task_ms"] for r in rows),
        settled_ms=describe(r["settled_ms"] for r in rows),
        missing_planner_timings=sum(r["settled_ms"] is None for r in rows),
        planner_requests=plans,
        planner_task_rate=plans / len(rows),
        planner_ready=ready,
        planner_failed=failed,
        planner_unknown=plans - ready - failed,
        decision_requests=calls,
        decision_request_rate=calls / planned,
        verified_local_steps=local,
        verified_model_steps=len(times) - local,
        model_share_of_verified_steps=(len(times) - local) / len(times)
        if times
        else None,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        result = summarize(receipt(p) for p in args.reports)
    except (ValueError, KeyError, TypeError, OSError, OverflowError):
        parser.error(
            "Use distinct terminal trial reports for one policy. Check their planner receipts."
        )
    print(json.dumps(result, indent=2, allow_nan=False))
