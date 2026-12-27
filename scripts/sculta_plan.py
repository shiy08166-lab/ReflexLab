"""Inspect a custom modeling plan or print its Sculta-Pipe source, without driving the UI."""

from __future__ import annotations

import argparse
import json

from reflexlab.model_language import PlanningTrace
from reflexlab.modeling import Feature, plan
from reflexlab.models import Stopped
from reflexlab.providers import ModelDecision
from reflexlab.sculta import read_feature, solid


def compile_design(instruction: str, existing: Feature | None = None, *, decision=None):
    trace = PlanningTrace()
    edits = plan(instruction, existing, decision=decision, trace=trace)
    return dict(
        source=solid(([existing] if existing else []) + edits),
        operations=[dict(kind=f.kind, values=list(f.values)) for f in edits],
        planning=trace.summary(),
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instruction", help="One English design in millimeters")
    parser.add_argument(
        "--stock", nargs=3, metavar=("W", "D", "H"), help="Existing rectangular base"
    )
    parser.add_argument(
        "--source",
        action="store_true",
        help="Print only the generated Sculta-Pipe program",
    )
    parser.add_argument(
        "--decision",
        action="store_true",
        help="Opt into Qwen for unresolved feature names",
    )
    args = parser.parse_args(argv)
    try:
        stock = read_feature("Box base", ", ".join(args.stock)) if args.stock else None
        result = compile_design(
            args.instruction, stock, decision=ModelDecision() if args.decision else None
        )
    except Stopped as exc:
        parser.error(str(exc))
    print(
        result["source"]
        if args.source
        else json.dumps(result, indent=2, allow_nan=False)
    )


if __name__ == "__main__":
    main()
