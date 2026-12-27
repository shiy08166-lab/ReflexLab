"""Interpret positions and repeated layouts without inspecting task metadata."""

from __future__ import annotations

from math import atan2, degrees, dist
import re

from .model_geometry import Feature, Layout, Point
from .models import Stopped

N = r"\d{1,3}(?:\.\d{1,2})?"
SIGNED = rf"[+-]?{N}"
_NUMBER = "zero one two three four five six seven eight nine ten".split()
COUNT = r"(?:\d{1,2}|" + "|".join(_NUMBER) + ")"
_ORDINALS = "first second third fourth fifth sixth seventh eighth ninth".split()


def integer(text):
    return int(text) if text.isdigit() else _NUMBER.index(text)


def _anchor(ref: str, stock: list[Feature]) -> Point:
    ref = ref.strip().removeprefix("the ")
    if ref in ("", "base", "origin", "plate", "stock", "part"):
        return (0.0, 0.0)
    if ref in ("previous feature", "last feature"):
        return stock[-1].center
    order, _, noun = ref.rpartition(" ")
    kind = {"pad": "Raised pad", "pocket": "Pocket", "hole": "Through hole"}.get(noun)
    found = [item.center for item in stock if item.kind == kind]
    if order in ("last", "previous", "latest") and found:
        return found[-1]
    if order in _ORDINALS and _ORDINALS.index(order) < len(found):
        return found[_ORDINALS.index(order)]
    if not order and len(found) == 1:
        return found[0]
    raise Stopped("Missing or ambiguous reference feature.")


def _point(raw: str, stock: list[Feature]) -> Point:
    raw = raw.strip(" ,")
    text = re.sub(r"^(?:centered (?:at|on)|at|on) ", "", raw)
    pair = re.fullmatch(
        rf"x\s*=?\s*({SIGNED})(?: mm)?,? y\s*=?\s*({SIGNED})(?: mm)?", text
    )
    if not pair:
        pair = re.fullmatch(rf"\(\s*({SIGNED})\s*,\s*({SIGNED})\s*\)(?: mm)?", text)
    if pair:
        return float(pair[1]), float(pair[2])
    move = re.fullmatch(rf"({N}) mm (left of|right of|above|below) (.+)", text)
    if move:
        amount = float(move[1])
        dx, dy = {
            "left of": (-1, 0),
            "right of": (1, 0),
            "above": (0, 1),
            "below": (0, -1),
        }[move[2]]
        x, y = _anchor(move[3], stock)
        return (x + dx * amount, y + dy * amount)
    if text in ("center", "the center", "centered", "origin", "the origin"):
        return (0.0, 0.0)
    match = re.fullmatch(r"(?:the )?center of (.+)", text)
    if match:
        return _anchor(match[1], stock)
    if raw.startswith("centered on "):
        return _anchor(text, stock)
    raise Stopped("Missing or ambiguous position.")


def _orientation(tail, count, pattern):
    """Parse one phase constraint from the end of a layout description."""
    tail = tail.strip(" ,")
    m = re.search(
        r"(?:^|,? )(?:(?:one )?(?:on|along) )?(?:each of )?(?:the )?"
        r"(?:(positive and negative|negative and positive|both|positive|negative) )?"
        r"([xy](?: and [xy])?) (?:axis|axes)$",
        tail,
    )
    if (
        m
        and pattern == "polar"
        and not re.search(r"\bstart(?:ing)? (?:from|at) ", tail)
    ):
        axes = m[2].split(" and ")
        signs = [1] if m[1] == "positive" else [-1] if m[1] == "negative" else [1, -1]
        angles = [
            (90 if axis == "y" else 0) + (180 if sign < 0 else 0)
            for axis in axes
            for sign in signs
        ]
        if len(set(angles)) != len(angles) or len(angles) != count:
            raise Stopped("Axis directions do not match the pattern count.")
        step = 360 / count
        if any((a - angles[0]) % step for a in angles):
            raise Stopped("Axes do not define a uniform pattern.")
        return tail[: m.start()].strip(" ,"), angles[0]
    m = re.search(
        rf"(?:^|,? )(?:start(?:ing)? (?:from|at)|rotated (?:by )?|rotation) ?"
        rf"({SIGNED})(?: ?degrees?|°| ?deg)$",
        tail,
    )
    if m:
        return tail[: m.start()].strip(" ,"), float(m[1])
    m = re.search(
        r"(?:^|,? )start(?:ing)? (?:from|at) (?:the )?([+-]?)([xy])(?: axis)?$", tail
    )
    if m:
        return tail[: m.start()].strip(" ,"), (90 if m[2] == "y" else 0) + (
            180 if m[1] == "-" else 0
        )
    return tail, None


def _placement(pattern, count, suffix, stock, *, rotation=None, **kwargs):
    anchor, angle = _orientation(suffix, count, pattern)
    if rotation is not None and angle is not None:
        raise Stopped("Multiple orientations.")
    center = _point(anchor, stock) if anchor else (0.0, 0.0)
    return Layout(
        pattern,
        center,
        count,
        angle if angle is not None else rotation or 0.0,
        **kwargs,
    )


def placement(text: str, count: int, stock: list[Feature]) -> Layout:
    """Translate a location phrase into a pattern independent of its feature type."""
    text = text.strip(" ,")
    if count == 1:
        return Layout(center=_point(text, stock))
    text = re.sub(r"^(?:equally|evenly|uniformly) spaced ", "", text)
    text = re.sub(r"^(?:on|around|in) (?:a |an |the )?", "", text)
    circle = r"(?:(?:bolt|pitch|construction) )?(?:circle|ring)"
    text = re.sub(
        rf"^({circle}) (?:of |with )?(?:a )?({N}) mm (radius|diameter)\b",
        r"\1 \3 \2 mm",
        text,
    )
    polar = re.fullmatch(rf"({N}) mm (diameter|radius) {circle}(.*)", text)
    if polar:
        value, measure, tail = polar.groups()
    else:
        polar = re.fullmatch(
            rf"{circle} (?:with |of )?(?:a )?(diameter|radius) (?:of )?({N}) mm(.*)",
            text,
        )
        if polar:
            measure, value, tail = polar.groups()
    if polar:
        return _placement(
            "polar",
            count,
            tail,
            stock,
            radius=float(value) / (2 if measure == "diameter" else 1),
        )

    line = re.fullmatch(r"(?:row |line )?from (\([^)]+\)) to (\([^)]+\))", text)
    if line:
        left, right = (_point(v, stock) for v in line.groups())
        delta = (right[0] - left[0], right[1] - left[1])
        center = ((left[0] + right[0]) / 2, (left[1] + right[1]) / 2)
        return Layout(
            "line",
            center,
            count,
            degrees(atan2(delta[1], delta[0])),
            pitch=(dist(left, right) / (count - 1), 0),
        )
    line = re.fullmatch(
        rf"(?:(row|column|line) )?(?:along (?:the )?([xy])(?: axis)? )?"
        rf"(?:with |at |spaced )?({N}) mm (?:spacing|apart|pitch)(.*)",
        text,
    )
    if line:
        label, axis, pitch, tail = line.groups()
        rotation = {"x": 0, "y": 90}.get(axis)
        if label in ("row", "column"):
            default = 90 if label == "column" else 0
            if rotation is not None and rotation != default:
                raise Stopped("Contradictory row direction.")
            if axis is None and label == "column":
                rotation = default
        return _placement(
            "line", count, tail, stock, rotation=rotation, pitch=(float(pitch), 0)
        )
    inset = re.fullmatch(
        rf"({COUNT}) x ({COUNT}) (?:grid|array) with centers? ({N}) mm (?:in )?from (?:each|the) edges?",
        text,
    )
    if inset:
        columns, rows = integer(inset[1]), integer(inset[2])
        if (
            stock[0].kind != "Box base"
            or min(columns, rows) < 2
            or columns * rows != count
        ):
            raise Stopped("An edge-defined grid needs matching rectangular stock.")
        width, depth, _ = stock[0].values
        inset_total = 2 * float(inset[3])
        return Layout(
            "grid",
            count=count,
            columns=columns,
            pitch=(
                (width - inset_total) / (columns - 1),
                (depth - inset_total) / (rows - 1),
            ),
        )
    grid = re.fullmatch(
        rf"({COUNT}) x ({COUNT}) (?:grid|array) (?:with |at )?"
        rf"({N})(?: x ({N}))? mm (?:spacing|pitch)(.*)",
        text,
    )
    if grid:
        columns, rows, dx, dy, tail = grid.groups()
        if integer(columns) * integer(rows) != count:
            raise Stopped("Grid dimensions do not match the count.")
        return _placement(
            "grid",
            count,
            tail,
            stock,
            columns=integer(columns),
            pitch=(float(dx), float(dy or dx)),
        )
    raise Stopped("Missing or ambiguous pattern.")
