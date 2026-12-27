"""Three ten-feature designs for an unchanged Sculta client.

Only the English goal and starting stock are inputs. The closed-form targets
and signed sections are used after export, independently of the planner.
"""

from math import cos, dist, pi, radians, sin
from pathlib import Path

from scripts.sculta_tasks import Task, Target, grade as assess, section, triangles


TASKS = (
    Task(
        "sensor",
        "Keep the existing 136 x 92 x 12 mm rectangular base. "
        "Machine a rectangular depression 82 x 24 mm, 5 mm deep, at the center. "
        "Drill two 8 mm through holes in a line from (-28, -5) to (28, 5). "
        "Arrange six 6 mm through holes in a 3 x 2 grid with centers 13 mm from each edge.",
        (136, 92, 12),
    ),
    Task(
        "rail",
        "Make a rectangular base 154 x 86 x 10 mm. "
        "Place three raised pads 24 x 24 x 8 mm in a line from (-46, -18) to (42, 18). "
        "Drill a 6 mm through hole at the center of the first pad. "
        "Drill a 9 mm through hole at the center of the second pad. "
        "Drill a 12 mm through hole at the center of the third pad. "
        "Cut a rectangular pocket 26 x 18 mm, 6 mm deep, at X -44, Y 23. "
        "Drill an 8 mm through hole at the center of the pocket. "
        "Drill a 5 mm through hole at X 48, Y -22.",
    ),
    Task(
        "carousel",
        "Build a 148 x 112 x 14 mm plate. "
        "Add a raised pad 20 x 20 x 10 mm at (-10, 4). "
        "Drill a 10 mm through hole at the center of the pad. "
        "Place five rectangular pockets 18 x 14 x 6 mm evenly spaced around a ring "
        "with radius 35 mm centered at (-10, 4), starting at 30 degrees. "
        "Drill two 7 mm through holes in a line from (54, -36) to (54, 36).",
    ),
)

TARGETS = {
    "sensor": Target(
        136,
        92,
        (0, 7, 12),
        8,
        136 * 92 * 12 - 82 * 24 * 5 - pi * (2 * 4**2 * 7 + 6 * 3**2 * 12),
    ),
    "rail": Target(
        154,
        86,
        (0, 4, 10, 18),
        5,
        154 * 86 * 10
        + 3 * 24 * 24 * 8
        - 26 * 18 * 6
        - pi * ((3**2 + 4.5**2 + 6**2) * 18 + 4**2 * 4 + 2.5**2 * 10),
    ),
    "carousel": Target(
        148,
        112,
        (0, 8, 14, 24),
        3,
        148 * 112 * 14
        + 20 * 20 * 10
        - 5 * 18 * 14 * 6
        - pi * (5**2 * 24 + 2 * 3.5**2 * 14),
    ),
}

# Ideal coordinates. The checker omits samples within 0.035 mm of a
# boundary, so rounding a center to the editor's 0.01 mm grid is harmless.
_RAIL = ((-46, -18, 3), (-2, 0, 4.5), (42, 18, 6))
_RING = tuple(
    (-10 + 35 * cos(radians(a)), 4 + 35 * sin(radians(a)))
    for a in (30, 102, 174, 246, 318)
)


def margin(name, x, y, z):
    """Return a positive value in material and a negative value in air."""
    if name == "sensor":
        edge = min(68 - abs(x), 46 - abs(y))
        if z > 7:
            edge = min(edge, max(abs(x) - 41, abs(y) - 12))
        return min(
            edge,
            dist((x, y), (-28, -5)) - 4,
            dist((x, y), (28, 5)) - 4,
            dist((abs(x), abs(y)), (55, 33)) - 3,
            dist((x, abs(y)), (0, 33)) - 3,
        )
    if name == "rail":
        if z < 10:
            edge = min(77 - abs(x), 43 - abs(y))
            if z > 4:
                edge = min(edge, max(abs(x + 44) - 13, abs(y - 23) - 9))
        else:
            edge = max(min(12 - abs(x - a), 12 - abs(y - b)) for a, b, _ in _RAIL)
        return min(
            edge,
            dist((x, y), (-44, 23)) - 4,
            dist((x, y), (48, -22)) - 2.5,
            *(dist((x, y), (a, b)) - r for a, b, r in _RAIL),
        )
    if name == "carousel":
        if z < 14:
            edge = min(74 - abs(x), 56 - abs(y))
            if z > 8:
                for a, b in _RING:
                    edge = min(edge, max(abs(x - a) - 9, abs(y - b) - 7))
        else:
            edge = min(10 - abs(x + 10), 10 - abs(y - 4))
        return min(edge, dist((x, y), (-10, 4)) - 5, dist((x, abs(y)), (54, 36)) - 3.5)
    raise ValueError("Unknown composition task")


def boundaries(name, faces):
    """Measure the mesh at its actual edges as well as the fixed sample grid.

    A moved pocket can fall between adjacent interior probes. Inspect the ends
    and midpoint of every section segment, at the same heights as the grid.
    The editor has 0.01 mm steps. The largest bore in this suite has less than
    0.004 mm chord error at 96 segments. Keep the 0.02 mm dimensional tolerance.
    """
    levels = TARGETS[name].levels
    count = outside = 0
    worst = 0.0
    for lo, hi in zip(levels, levels[1:]):
        for fraction in (0.13, 0.5, 0.87):
            z = lo + fraction * (hi - lo)
            for a, b in section(faces, z):
                midpoint = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                for x, y in (a, midpoint, b):
                    error = abs(margin(name, x, y, z))
                    count += 1
                    outside += error > 0.02
                    worst = max(worst, error)
    return dict(samples=count, outside=outside, max_residual_mm=round(worst, 6))


def grade(name, folder):
    result = assess(name, folder, targets=TARGETS, material=margin)
    result["baseline_pass"] = result["pass"]
    if result["baseline_pass"]:
        faces = triangles((Path(folder) / "part.stl").read_bytes())
        edge = boundaries(name, faces)
        result["boundaries"] = edge
        result["checks"]["position"] = edge["samples"] > 0 and not edge["outside"]
        result["pass"] = all(result["checks"].values())
    return result
