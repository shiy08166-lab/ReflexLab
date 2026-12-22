"""Pool step timings from independent ReflexLab benchmark reports."""
import argparse
import json
from pathlib import Path
from .metrics import describe


def summarize(reports):
    if not reports:
        raise ValueError("No reports supplied")
    rows = [row for report in reports for row in report["steps"]]
    successes = sum(bool(r["workflow_ok"]) for r in reports)
    result = dict(runs=len(reports), successes=successes,
                  success_rate=successes / len(reports),
                  total_ms=describe(r["total_ms"] for r in reports),
                  failed_steps=sum(not row["ok"] for row in rows))
    for key in ("decision_ms", "response_ms"):
        result[key] = describe(row["evidence"][key] for row in rows
                               if key in row["evidence"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize([json.loads(p.read_text()) for p in args.reports]),
                     indent=2))


if __name__ == "__main__":
    main()
