"""Recalculate the published cold-browser results offline from anonymous timing rows."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean, median

CLIENTS = ("swift", "codex", "sky")
STAGES = ("search", "filter", "detail")
COLUMNS = (
    "browser_ms",
    "landing_ms",
    "handoff_ms",
    *(key for step in STAGES for key in (step + "_operation_ms", step + "_page_ms")),
    "total_ms",
)
FIELDS = ("series", "site", "round", "client", "outcome", *COLUMNS)
DEFAULT = Path(__file__).resolve().parents[1] / "docs/data/cold-catalog.csv"


def stats(values):
    data = sorted(values)
    if not data:
        return {"n": 0, "mean_ms": None, "median_ms": None, "p95_ms": None}
    return {
        "n": len(data),
        "mean_ms": round(mean(data), 3),
        "median_ms": round(median(data), 3),
        "p95_ms": round(data[math.ceil(len(data) * 0.95) - 1], 3),
    }


def parse(row):
    if set(row) != set(FIELDS) or any(value is None for value in row.values()):
        raise ValueError("Expected a complete cold-catalog CSV row")
    if row["client"] not in CLIENTS or not row["site"] or not row["series"]:
        raise ValueError("Missing site, series or valid client")
    if not row["round"].isdecimal() or int(row["round"]) < 1:
        raise ValueError("Expected a positive round number")
    if not row["outcome"]:
        raise ValueError("Missing outcome")
    times = {}
    for name in COLUMNS:
        if row[name]:
            value = float(row[name])
            if not math.isfinite(value) or value < 0:
                raise ValueError("Expected finite nonnegative intervals")
            times[name] = value
    if row["outcome"] != "verified":
        if "total_ms" in times:
            raise ValueError("Only verified rows have a completion time")
        return None
    if len(times) != len(COLUMNS):
        raise ValueError("A verified row needs all timing segments")
    operations = [times[f"{s}_operation_ms"] for s in STAGES]
    loads = [times[f"{s}_page_ms"] for s in STAGES]
    total = sum(times[key] for key in COLUMNS[:-1])
    # Nine intervals and their sum have each been rounded to one microsecond.
    if abs(times["total_ms"] - total) > 0.005001:
        raise ValueError("Reported intervals do not add up to elapsed time")
    return {
        **times,
        "operation_ms": sum(operations),
        "next_pages_ms": sum(loads),
        "all_pages_ms": times["landing_ms"] + sum(loads),
        "after_submit_ms": sum(operations) + sum(loads),
    }


def summarize(rows):
    groups = {}
    for row in rows:
        sample = parse(row)
        series = groups.setdefault(row["series"], {})
        group = series.setdefault((row["site"], int(row["round"])), {})
        client = row["client"]
        if client in group:
            raise ValueError("Repeated client in a site and round")
        group[client] = sample
    if not groups:
        raise ValueError("No attempts")
    report = {}
    for name, series in groups.items():
        if any(set(g) != set(CLIENTS) for g in series.values()):
            raise ValueError("Every group must include all three outcomes")
        matched = [g for g in series.values() if all(g.values())]
        clients = {}
        for client in CLIENTS:
            successes = sum(g[client] is not None for g in series.values())
            samples = [g[client] for g in matched]
            keys = (
                *COLUMNS,
                "all_pages_ms",
                "next_pages_ms",
                "operation_ms",
                "after_submit_ms",
            )
            comparison = {k: stats(s[k] for s in samples) for k in keys}
            comparison["operation_step"] = stats(
                s[f"{step}_operation_ms"] for s in samples for step in STAGES
            )
            comparison["page_per_step"] = stats(
                s[f"{step}_page_ms"] for s in samples for step in STAGES
            )
            # Combine the two segments of each step before taking any percentile.
            full = [
                round(s[f"{step}_operation_ms"] + s[f"{step}_page_ms"], 3)
                for s in samples
                for step in STAGES
            ]
            comparison["full_step"] = {
                **stats(full),
                "at_most_178_ms": sum(value <= 178 for value in full),
            }
            clients[client] = {
                "attempts": len(series),
                "verified": successes,
                "success_rate": successes / len(series),
                "matched": comparison,
            }
        report[name] = {"matched_groups": len(matched), "clients": clients}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", nargs="?", type=Path, default=DEFAULT)
    args = parser.parse_args()
    with args.csv_file.open(encoding="utf-8", newline="") as source:
        print(json.dumps(summarize(csv.DictReader(source)), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
