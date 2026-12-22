"""Run installed ReflexLab twice, then compare the two fresh reports."""

import argparse
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--site",
        choices=["books", "apple-us", "sanmin"],
        help="Opt in to two live website runs",
    )
    p.add_argument(
        "--chrome", action="store_true", help="Use installed Chrome for live runs"
    )
    args = p.parse_args()
    if args.chrome and not args.site:
        p.error("--chrome requires a site")
    root = Path("reports") / datetime.now(timezone.utc).strftime(
        "pair-%Y%m%dT%H%M%S-%fZ"
    )
    paths = [root / "a.json", root / "b.json"]
    cli = [sys.executable, "-m", "reflexlab"]
    flags = ["web", "--site", args.site] if args.site else ["offline", "--repeats", "5"]
    if args.chrome:
        flags += ["--browser", "chrome"]
    for path in paths:
        subprocess.run([*cli, "bench", *flags, "--out", str(path)], check=True)
    subprocess.run([*cli, "compare", *map(str, paths)], check=True)


if __name__ == "__main__":
    main()
