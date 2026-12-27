"""Unseen compositions and a layout constraint for the unchanged Sculta client.

The tasks only supply a prompt and starting stock. The independent specifications
below are for post-export inspection, never for drawing or planning.
"""

from math import dist, pi

from scripts.sculta_tasks import Task, Target, grade as assess


TASKS = (
    Task(
        "manifold",
        "Keep the existing 112 x 68 x 16 mm rectangular base. "
        "Cut a rectangular pocket 38 x 44 mm, 9 mm deep, at X -26, Y 0. "
        "Cut a rectangular pocket 34 x 40 mm, 6 mm deep, at X 26, Y 0. "
        "Drill a through hole 8 mm in diameter at X -35, Y 11. "
        "Drill a through hole 6 mm in diameter at X 33, Y -9. "
        "Drill a through hole 5 mm in diameter at X 0, Y 22. "
        "Drill a through hole 5 mm in diameter at X 0, Y -22.",
        (112, 68, 16),
    ),
    Task(
        "saddle",
        "Make a rectangular base 108 x 62 x 9 mm. "
        "Add a raised pad 24 x 34 x 12 mm at X -32, Y 6. "
        "Drill a through hole 10 mm in diameter at the center of the pad. "
        "Add a raised pad 30 x 26 x 7 mm at X 30, Y -7. "
        "Drill a through hole 8 mm in diameter at X 30, Y -7. "
        "Cut a rectangular pocket 22 x 42 mm, 5 mm deep, at the center. "
        "Drill a through hole 6.5 mm in diameter at X 0, Y 12.5.",
    ),
    Task(
        "flange",
        "Create a round base 100 mm in diameter and 12 mm thick. "
        "Cut a rectangular pocket 36 x 36 mm, 4 mm deep, at the center. "
        "Drill a through hole 20 mm in diameter at the center. "
        "Add four 8 mm diameter through holes on a 72 mm diameter bolt circle "
        "centered on the base, one on each of the positive and negative X and Y axes.",
    ),
)

# Floor heights and material volumes follow from the design, not the control log.
TARGETS = {
    "manifold": Target(
        112,
        68,
        (0, 7, 10, 16),
        4,
        112 * 68 * 16
        - 38 * 44 * 9
        - 34 * 40 * 6
        - pi * (4**2 * 7 + 3**2 * 10 + 2 * 2.5**2 * 16),
    ),
    "saddle": Target(
        108,
        62,
        (0, 4, 9, 16, 21),
        3,
        108 * 62 * 9
        + 24 * 34 * 12
        + 30 * 26 * 7
        - 22 * 42 * 5
        - pi * (5**2 * 21 + 4**2 * 16 + 3.25**2 * 4),
    ),
    "flange": Target(
        100,
        100,
        (0, 8, 12),
        5,
        pi * (50**2 * 12 - 10**2 * 8 - 4 * 4**2 * 12) - 36 * 36 * 4,
    ),
}


def margin(name, x, y, z):
    """Signed material test on interior slices. Negative values indicate air."""
    if name == "manifold":
        edge = min(56 - abs(x), 34 - abs(y))
        if z > 7:
            edge = min(edge, max(abs(x + 26) - 19, abs(y) - 22))
        if z > 10:
            edge = min(edge, max(abs(x - 26) - 17, abs(y) - 20))
        return min(
            edge,
            dist((x, y), (-35, 11)) - 4,
            dist((x, y), (33, -9)) - 3,
            dist((x, abs(y)), (0, 22)) - 2.5,
        )
    if name == "saddle":
        if z < 9:
            edge = min(54 - abs(x), 31 - abs(y))
            if z > 4:
                edge = min(edge, max(abs(x) - 11, abs(y) - 21))
        else:
            edge = min(12 - abs(x + 32), 17 - abs(y - 6))
            if z < 16:
                edge = max(edge, min(15 - abs(x - 30), 13 - abs(y + 7)))
        return min(
            edge,
            dist((x, y), (-32, 6)) - 5,
            dist((x, y), (30, -7)) - 4,
            dist((x, y), (0, 12.5)) - 3.25,
        )
    if name == "flange":
        r = dist((x, y), (0, 0))
        return min(
            50 - r,
            r - 10 if z < 8 else max(abs(x), abs(y)) - 18,
            dist((abs(x), y), (36, 0)) - 4,
            dist((x, abs(y)), (0, 36)) - 4,
        )
    raise ValueError("Unknown transfer task")


def grade(name, folder):
    return assess(name, folder, targets=TARGETS, material=margin)
