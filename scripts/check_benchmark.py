"""Validate the fixed offline CI workload without contacting external services."""

import json
import math
import sys
from pathlib import Path


def check(report):
    protocol = report["protocol"]
    expected = dict(mode="offline", seed=1729, repeats=5, cloud=False, lexical=False)
    if any(protocol.get(k) != v for k, v in expected.items()) or report["requests"]:
        raise ValueError("Expected the fixed offline workload and no model calls")
    summary = report["summary"]
    counts = ("tasks_ok", "tasks_expected", "steps_ok", "steps_expected")
    if not summary["completed"] or [summary[k] for k in counts] != [20, 20, 60, 60]:
        raise ValueError("Expected 20 completed tasks and 60 verified steps")
    stages = report["run"]["stages"]
    if len(stages) != 60 or not all(
        s["success"] and s["first_click_correct"] for s in stages
    ):
        raise ValueError("A stage was missing or missed its first click")
    latency = summary["attempted_latency"]
    if latency["n"] != 60:
        raise ValueError("Incomplete latency sample")
    for key in ("mean_ms", "p95_ms"):
        value = latency[key]
        if not math.isfinite(value) or not 0 <= value <= 178:
            raise ValueError(f"{key} outside the 178 ms budget: {value}")


if __name__ == "__main__":
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))
    check(report)
    print(json.dumps(report["summary"], indent=2))
