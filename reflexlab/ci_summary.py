"""Pool end-to-end trials without counting publication alone as CI success."""
import argparse
import json
from pathlib import Path

from .metrics import describe
from .stability import summarize


def aggregate(reports):
    result = summarize(reports)
    result["publications"] = result.pop("successes")
    result["successes"] = sum(bool(r.get("end_to_end_ok")) for r in reports)
    result["success_rate"] = result["successes"] / len(reports)
    result["publication_ms"] = result.pop("total_ms")
    result["ci_wait_ms"] = describe(
        r.get("ci", {}).get("wait_ms") for r in reports
    )
    result["end_to_end_ms"] = describe(
        r.get("end_to_end_ms", r["total_ms"]) for r in reports
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    paths = parser.parse_args().paths
    print(json.dumps(aggregate([json.loads(p.read_text()) for p in paths]), indent=2))


if __name__ == "__main__":
    main()
