"""Summarize anonymized Finder to TextEdit timing rows with Python 3.11+."""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "docs/data/desktop-drag.csv"
REFLEXLAB = ("swift", "codex")
CLIENTS = (*REFLEXLAB, "sky")
COLUMNS = (
    "order",
    "group",
    "client",
    "outcome",
    "step1_ms",
    "step2_ms",
    "step3_ms",
    "total_ms",
    "observed_ms",
    "crossings",
)


def stats(values):
    series = sorted(values)
    return dict(
        n=len(series),
        mean_ms=round(statistics.mean(series), 3) if series else None,
        p95_ms=series[math.ceil(0.95 * len(series)) - 1] if series else None,
    )


def duration(raw):
    t = float(raw)
    if not math.isfinite(t) or t <= 0:
        raise ValueError("Expected a positive duration")
    return t


def summarize(records, *, reflexlab_only=False):
    expected = REFLEXLAB if reflexlab_only else CLIENTS
    groups = {}
    count = 0
    for count, row in enumerate(records, 1):
        if set(row) != set(COLUMNS) or int(row["order"]) != count:
            raise ValueError("Unexpected columns or order")
        group = groups.setdefault(row["group"], {})
        key = row["client"]
        if (
            not row["group"]
            or key not in expected
            or key in group
            or not row["outcome"]
        ):
            raise ValueError("Expected one trial per client and group")
        steps = []
        for i in range(1, 4):
            value = row[f"step{i}_ms"]
            if value:
                if i != len(steps) + 1:
                    raise ValueError("Missing step")
                steps.append(duration(value))
        observed = duration(row["observed_ms"])
        ok = row["outcome"] == "verified"
        crossings = int(row["crossings"])
        if crossings < 0 or sum(steps) > observed + 0.002:
            raise ValueError("Inconsistent observation")
        if ok:
            total = duration(row["total_ms"])
            if len(steps) != 3 or abs(sum(steps) - total) > 0.002 or observed != total:
                raise ValueError("Mismatched full task")
        elif row["total_ms"]:
            raise ValueError("Failed attempts only have observed durations")
        group[key] = dict(ok=ok, steps=steps, observed=observed, crossings=crossings)
    if not count or any(set(g) != set(expected) for g in groups.values()):
        raise ValueError("Missing client")
    matched = [g for g in groups.values() if all(r["ok"] for r in g.values())]

    def timings(rows):
        totals = [r["observed"] for r in rows]
        task = stats(totals)
        task["median_ms"] = statistics.median(totals) if totals else None
        return dict(
            full_step=stats(t for r in rows for t in r["steps"]),
            task=task,
        )

    clients = {}
    for k in expected:
        attempts = [g[k] for g in groups.values()]
        completed = [r for r in attempts if r["ok"]]
        clients[k] = dict(
            attempts=len(attempts),
            verified=len(completed),
            success_rate=len(completed) / len(attempts),
            crossings=sum(r["crossings"] for r in attempts),
            all_verified=timings(completed),
            matched=timings([g[k] for g in matched]),
        )
    return dict(attempts=count, matched_groups=len(matched), clients=clients)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", default=DEFAULT)
    parser.add_argument(
        "--reflexlab-only",
        action="store_true",
        help="Require exactly one SwiftUI and one MCP observation per group.",
    )
    args = parser.parse_args()
    with args.csv.open(newline="", encoding="utf-8") as file:
        report = summarize(csv.DictReader(file), reflexlab_only=args.reflexlab_only)
        print(json.dumps(report, indent=2))
