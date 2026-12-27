"""Resolve planar constraints to the numeric operations of Sculta Studio.

Lengths are in mm. Angles are counterclockwise from +X. Points are quantized
once, at the workbench boundary, before containment and clearance checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, hypot, isfinite, radians, sin

from .models import Stopped

DIMS = {
    "Round base": ("Diameter", "Height"),
    "Box base": ("Width", "Depth", "Height"),
    "Raised pad": ("Width", "Depth", "Height", "X", "Y"),
    "Pocket": ("Width", "Depth", "Cut depth", "X", "Y"),
    "Through hole": ("Diameter", "X", "Y"),
}
LIMIT = 10
Point = tuple[float, float]


@dataclass(frozen=True)
class Feature:
    kind: str
    values: tuple[float, ...]

    def text(self):
        return ", ".join(f"{n:g}" for n in self.values)

    def validate(self):
        if self.kind not in DIMS or len(self.values) != len(DIMS[self.kind]):
            raise Stopped("Unexpected feature or number of dimensions.")
        for name, n in zip(DIMS[self.kind], self.values, strict=True):
            minimum = -250 if name in ("X", "Y") else 0.1
            if not minimum <= n <= 250:
                raise Stopped("Check the dimensions and offsets in millimeters.")
        return self

    @property
    def center(self) -> Point:
        return (0.0, 0.0) if self.kind.endswith("base") else self.values[-2:]

    @property
    def half_size(self) -> Point:
        if self.kind in ("Through hole", "Round base"):
            return (self.values[0] / 2,) * 2
        return self.values[0] / 2, self.values[1] / 2


def _rotate(x, y, angle):
    theta = radians(angle)
    c, s = cos(theta), sin(theta)
    return x * c - y * s, x * s + y * c


@dataclass(frozen=True)
class Layout:
    pattern: str = "point"
    center: Point = (0.0, 0.0)
    count: int = 1
    angle: float = 0
    radius: float = 0
    pitch: Point = (0.0, 0.0)
    columns: int = 1

    def offsets(self):
        """Return centers relative to the anchor, before UI rounding."""
        n = self.count
        if not 1 <= n < LIMIT or not isfinite(self.angle):
            raise Stopped("Invalid pattern size or angle.")
        if self.pattern == "point" and n == 1:
            return [(0.0, 0.0)]
        if self.pattern == "polar" and n >= 2 and self.radius > 0:
            return [_rotate(self.radius, 0, self.angle + 360 * i / n) for i in range(n)]
        dx, dy = self.pitch
        if self.pattern == "line" and n >= 2 and dx > 0:
            return [_rotate((i - (n - 1) / 2) * dx, 0, self.angle) for i in range(n)]
        if (
            self.pattern == "grid"
            and 1 < self.columns < n
            and n % self.columns == 0
            and dx > 0
            and dy > 0
        ):
            rows = n // self.columns
            return [
                _rotate(
                    (i - (self.columns - 1) / 2) * dx,
                    (j - (rows - 1) / 2) * dy,
                    self.angle,
                )
                for j in range(rows)
                for i in range(self.columns)
            ]
        raise Stopped("Missing or inconsistent pattern constraints.")

    def points(self) -> list[Point]:
        cx, cy = self.center
        points = [
            (round(cx + u, 2) or 0.0, round(cy + v, 2) or 0.0)
            for u, v in self.offsets()
        ]
        if len(set(points)) != len(points):
            raise Stopped("Pattern positions coincide at workbench precision.")
        return points


def _fits(base, feature):
    """Check the entire footprint, including box corners on circular stock."""
    x, y = map(abs, feature.center)
    a, b = feature.half_size
    w, d = base.half_size
    if base.kind == "Round base":
        if feature.kind == "Through hole":
            return hypot(x, y) + a < w
        return hypot(x + a, y + b) < w
    return x + a < w and y + b < d


def _separate(a, b):
    dx, dy = (abs(x - y) for x, y in zip(a.center, b.center, strict=True))
    w, h = a.half_size
    u, v = b.half_size
    if a.kind == "Through hole" and b.kind == "Through hole":
        return hypot(dx, dy) > w + u
    return dx > w + u or dy > h + v


def solve(stock: list[Feature], kind: str, size: tuple[float, ...], layout: Layout):
    """Preflight the complete operation. The browser only sees checked features."""
    if not stock or stock[0].kind not in ("Box base", "Round base"):
        raise Stopped("Start with one base.")
    if kind not in ("Raised pad", "Pocket", "Through hole"):
        raise Stopped("Unexpected edit.")
    if len(stock) + layout.count > LIMIT:
        raise Stopped("Too many features for this workbench.")
    base = stock[0]
    result = []
    for point in layout.points():
        item = Feature(kind, size + point).validate()
        if kind == "Pocket" and size[2] >= base.values[-1]:
            raise Stopped("A pocket needs a floor.")
        if not _fits(base, item):
            raise Stopped("Feature touches or crosses the stock boundary.")
        for prev in stock[1:] + result:
            # A bore can pass through a pad or recess. Rectangular cuts must
            # stay clear of raised material because they start at stock height.
            if (prev.kind == "Through hole") != (kind == "Through hole"):
                if kind == "Raised pad":
                    # Adding material over an existing bore would cap it.
                    x, y = (
                        abs(u - v)
                        for u, v in zip(prev.center, item.center, strict=True)
                    )
                    w, h = item.half_size
                    if hypot(max(x - w, 0), max(y - h, 0)) <= prev.half_size[0]:
                        raise Stopped("Pad would cover an existing hole.")
                continue
            if not _separate(prev, item):
                raise Stopped("Overlapping or touching features.")
        result.append(item)
    return result
