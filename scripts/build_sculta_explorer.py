"""Refresh the offline Sculta explorer's inline public data, preserving its UI."""

import argparse
from base64 import b64decode, b64encode
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
from textwrap import wrap

from scripts.sculta_composition import TASKS
from scripts.sculta_tasks import triangles

DOCS = Path(__file__).resolve().parents[1] / "docs"
PAGE = DOCS / "sculta-explorer.html"
RUNS = ("sculta-composition", "sculta-local-decisions")
START = '<script id="records" type="application/json">\n'
END = "\n</script>"
HEADER = b"sculta-core 0.4 binary STL".ljust(80, b"\0")


def pack(blob):
    """Index the verified normals and vertices without copying metadata."""
    triangles(blob)
    vectors = {}
    faces = bytearray()
    for *points, attr in struct.iter_unpack("<12s12s12s12sH", blob[84:]):
        if attr:
            raise ValueError("Expected an unannotated mesh")
        for p in points:
            faces.extend(struct.pack("<H", vectors.setdefault(p, len(vectors))))
    return {
        k: wrap(b64encode(v).decode("ascii"), 100)
        for k, v in (("xyz", b"".join(vectors)), ("faces", faces))
    }


def unpack(mesh):
    """Restore the exact binary STL to check the published content hash."""
    xyz, faces = (b64decode("".join(mesh[k]), validate=True) for k in ("xyz", "faces"))
    points = [p for (p,) in struct.iter_unpack("12s", xyz)]
    records = bytearray(HEADER + struct.pack("<I", len(faces) // 8))
    for face in struct.iter_unpack("<4H", faces):
        for i in face:
            records.extend(points[i])
        records.extend(b"\0\0")
    return bytes(records)


def refresh(page, artifacts=None):
    prefix, payload = page.split(START)
    payload, suffix = payload.split(END, 1)
    previous = json.loads(payload)
    runs = {}
    hashes = {}
    for run in RUNS:
        text = (DOCS / "data" / f"{run}.csv").read_text(encoding="utf-8")
        # The viewer reads flat, unquoted numeric fields and identifiers.
        if '"' in text or "<" in text:
            raise ValueError("Unexpected CSV format")
        rows = list(csv.DictReader(text.splitlines()))
        if len(rows) != 6:
            raise ValueError("Expected three pairs")
        for i, task in enumerate(TASKS):
            pair = rows[2 * i : 2 * i + 2]
            if {r["client"] for r in pair} != {"reflexlab", "skydive"}:
                raise ValueError("Missing client")
            for r in pair:
                digest = hashes.setdefault(task.name, r["stl_sha256"])
                if (r["task"], r["outcome"], r["stl_sha256"]) != (
                    task.name,
                    "verified",
                    digest,
                ):
                    raise ValueError(
                        "Expected matching, verified parts across both runs"
                    )
        runs[run] = text

    models = {}
    for task in TASKS:
        key = task.name
        if artifacts is not None:
            paths = sorted(artifacts.glob(f"??-{key}-*/part.stl"))
            if len(paths) != 2 or any(
                sha256(p.read_bytes()).hexdigest() != hashes[key] for p in paths
            ):
                raise ValueError(f"Missing or mismatched exports for {key}")
            mesh = pack(paths[0].read_bytes())
        else:
            mesh = previous["models"][key]["geometry"]
        blob = unpack(mesh)
        if sha256(blob).hexdigest() != hashes[key] or pack(blob) != mesh:
            raise ValueError(f"Unverified geometry for {key}")
        models[key] = {"prompt": task.prompt, "geometry": mesh}
    data = json.dumps({"runs": runs, "models": models}, indent=2).replace(
        "<", "\\u003c"
    )
    return prefix + START + data + END + suffix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--artifacts", type=Path, help="Read the six paired STL exports"
    )
    parser.add_argument("--check", action="store_true", help="Fail on stale data")
    opts = parser.parse_args()
    current = PAGE.read_text(encoding="utf-8")
    rebuilt = refresh(current, opts.artifacts)
    if rebuilt != current:
        if opts.check:
            raise SystemExit(
                "Stale explorer. Run python -m scripts.build_sculta_explorer"
            )
        PAGE.write_text(rebuilt, encoding="utf-8")
    print("Verified both CSVs, three prompts and three matched mesh hashes.")


if __name__ == "__main__":
    main()
