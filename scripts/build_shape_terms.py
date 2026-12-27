"""Rebuild the small offline noun index from an extracted WordNet 3.0 release.

Usage: python3 -m scripts.build_shape_terms /path/to/WordNet-3.0
The input is read as data. No downloads or model inference occur here.
"""

import hashlib
import json
from pathlib import Path
import sys


# Noun offsets in the 3.0 release. Keep each sense and its direct hyponyms
# within the same lexicographer category. No prompt or feature IDs are used.
ROOTS = {
    "concave": (13864965,),  # concave shape
    "convex": (13864153, 13919685),  # convex shape and projection
    "opening": (3848729, 13911429),  # physical opening and hole
}
NOUN_SHA = "489f145e0f68877c0be5bd0eb4117adaaac52f38f6204eb8d85dbe2158b614cc"
NOTICE_SHA = "7731175a77952e259390b496fab905e57118b8d19ad3a8383c67eee724ff443f"


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Expected the unmodified WordNet 3.0 release")
    return raw


def node(data, offset):
    fields = (
        data[offset : data.index(b"\n", offset)]
        .partition(b"|")[0]
        .decode("ascii")
        .split()
    )
    if int(fields[0]) != offset or fields[2] != "n":
        raise ValueError("Expected a noun record")
    i = 4 + 2 * int(fields[3], 16)
    terms = {w for w in fields[4:i:2] if w.isalpha() and w.islower()}
    children = [
        int(fields[j + 1])
        for j in range(i + 1, i + 1 + 4 * int(fields[i]), 4)
        if fields[j] == "~" and fields[j + 2] == "n"
    ]
    return fields[1], terms, children


def build(data, notice):
    groups = {}
    for group, roots in ROOTS.items():
        terms = set()
        for offset in roots:
            category, words, children = node(data, offset)
            terms.update(words)
            for child in children:
                label, names, _ = node(data, child)
                if label == category:
                    terms.update(names)
        groups[group] = sorted(terms)
    return (
        json.dumps(
            dict(
                source="WordNet 3.0, data.noun",
                license=notice.decode("ascii").splitlines(),
                groups=groups,
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    data = checked(folder / "dict/data.noun", NOUN_SHA)
    notice = checked(folder / "LICENSE", NOTICE_SHA)
    (Path(__file__).resolve().parents[1] / "reflexlab/shape_terms.json").write_text(
        build(data, notice), encoding="utf-8"
    )
