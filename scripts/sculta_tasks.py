"""Three prepared modeling goals and an independent binary STL/PNG outcome checker."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from bisect import bisect
import hashlib
from math import ceil, dist, isfinite, pi
from pathlib import Path
import struct
import zlib


@dataclass(frozen=True)
class Task:
    name: str
    goal: str
    stock: tuple[int, int, int] | None = None

    @property
    def prompt(self):
        return (
            "Use only the visible controls of Sculta Studio in Chrome for Testing. "
            + self.goal
            + " Click Export STL + PNG once, then stop. No scripts, other tabs or apps."
        )


TASKS = (
    Task(
        "spacer",
        "Create a round base 68 mm in diameter and 10 mm thick. "
        "Drill a through hole 24 mm in diameter at the center.",
    ),
    Task(
        "tray",
        "Keep the existing 96 x 64 x 12 mm rectangular base. "
        "Cut a rectangular pocket 72 x 40 mm, 8 mm deep, at the center. "
        "Drill a through hole 10 mm in diameter at X 18, Y -6.",
        (96, 64, 12),
    ),
    Task(
        "mount",
        "Make a rectangular base 90 x 54 x 8 mm. "
        "Add a raised pad 36 x 28 x 14 mm at X -18, Y 4. "
        "Drill a through hole 12 mm in diameter at the center of the pad. "
        "Drill a through hole 8 mm in diameter at X 28, Y 0.",
    ),
)


@dataclass(frozen=True)
class Target:
    width: float
    depth: float
    levels: tuple
    holes: int
    volume: float


# Closed-form specifications. Independent of the planner and its CSG operations.
TARGETS = {
    "spacer": Target(68, 68, (0, 10), 1, pi * (34**2 - 12**2) * 10),
    "tray": Target(96, 64, (0, 4, 12), 1, 96 * 64 * 12 - 72 * 40 * 8 - pi * 5**2 * 4),
    "mount": Target(
        90, 54, (0, 8, 22), 2, 90 * 54 * 8 + 36 * 28 * 14 - pi * (6**2 * 22 + 4**2 * 8)
    ),
}


def margin(name, x, y, z):
    """Positive for material, negative for air, in each horizontal section."""
    if name == "spacer":
        r = dist((x, y), (0, 0))
        return min(34 - r, r - 12)
    if name == "tray":
        if z > 4:
            return min(48 - abs(x), 32 - abs(y), max(abs(x) - 36, abs(y) - 20))
        return min(48 - abs(x), 32 - abs(y), dist((x, y), (18, -6)) - 5)
    if name != "mount":
        raise ValueError("Unknown target")
    border = (
        min(45 - abs(x), 27 - abs(y))
        if z < 8
        else min(18 - abs(x + 18), 14 - abs(y - 4))
    )
    return min(border, dist((x, y), (-18, 4)) - 6, dist((x, y), (28, 0)) - 4)


def triangles(blob):
    if len(blob) < 84:
        raise ValueError("Missing STL header")
    n = struct.unpack_from("<I", blob, 80)[0]
    if not (4 <= n <= 10000 and len(blob) == 84 + 50 * n):
        raise ValueError("Unexpected triangle count")
    result = []
    for r in struct.iter_unpack("<12fH", blob[84:]):
        if any(not isfinite(v) or abs(v) > 1000 for v in r[:12]):
            raise ValueError("Invalid coordinate")
        result.append((r[3:6], r[6:9], r[9:12]))
    return result


def cross(b, c):
    return (
        b[1] * c[2] - b[2] * c[1],
        b[2] * c[0] - b[0] * c[2],
        b[0] * c[1] - b[1] * c[0],
    )


def topology(faces):
    edges = Counter()
    neighbors = defaultdict(set)
    volume = 0.0
    horizontal = set()
    for a, b, c in faces:
        if a[2] == b[2] == c[2]:
            horizontal.add(a[2])
        normal = cross([x - y for x, y in zip(b, a)], [x - y for x, y in zip(c, a)])
        if not any(normal):
            raise ValueError("Degenerate facet")
        volume += sum(x * y for x, y in zip(a, cross(b, c))) / 6
        for p, q in ((a, b), (b, c), (c, a)):
            edges[p, q] += 1
            neighbors[p].add(q)
    closed = all(n == 1 and edges[b, a] == 1 for (a, b), n in edges.items())
    visited = set()
    queue = [faces[0][0]]
    while queue:
        point = queue.pop()
        if point not in visited:
            visited.add(point)
            queue.extend(neighbors[point] - visited)
    bounds = [[min(vals), max(vals)] for vals in zip(*neighbors)]
    euler = len(neighbors) - len(edges) // 2 + len(faces)
    return dict(
        triangles=len(faces),
        closed=closed,
        connected=len(visited) == len(neighbors),
        euler=euler,
        bounds=bounds,
        levels=sorted(horizontal),
        volume_mm3=round(volume, 5),
    )


def section(faces, z):
    """Cut a triangular mesh at an interior height, returning XY line segments."""
    for face in faces:
        hits = []
        for a, b in zip(face, face[1:] + face[:1]):
            if (a[2] > z) != (b[2] > z):
                t = (z - a[2]) / (b[2] - a[2])
                hits.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        if hits:
            yield hits


def probe(faces, name, levels, *, material=margin, x_extent=49, y_extent=35):
    total = wrong = 0
    for lo, hi in zip(levels, levels[1:]):
        for fraction in (0.13, 0.5, 0.87):
            z = lo + fraction * (hi - lo)
            segments = list(section(faces, z))
            for row in range(-y_extent, y_extent + 1):
                y = row + 0.371
                xs = sorted(
                    x1 + (x2 - x1) * (y - y1) / (y2 - y1)
                    for (x1, y1), (x2, y2) in segments
                    if (y1 > y) != (y2 > y)
                )
                if len(xs) % 2:
                    raise ValueError("Open section")
                for col in range(-x_extent, x_extent + 1):
                    x = col + 0.239
                    m = material(name, x, y, z)
                    # The largest 96-sided circle here has <0.027 mm radial error.
                    if abs(m) < 0.035:
                        continue
                    total += 1
                    wrong += bool(bisect(xs, x) % 2) != (m > 0)
    return dict(points=total, mismatches=wrong)


def preview(data):
    """Validate the PNG structure, dimensions, checksums and image payload."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    start = 8
    pixels = bytearray()
    channels = None
    while start + 12 <= len(data):
        n, tag = struct.unpack_from(">I4s", data, start)
        end = start + n + 12
        if (
            end > len(data)
            or zlib.crc32(data[start + 4 : end - 4])
            != struct.unpack_from(">I", data, end - 4)[0]
        ):
            return False
        if tag == b"IHDR" and start == 8:
            w, h, d, c, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", data[16 : end - 4]
            )
            if (w, h, d, comp, filt, interlace) != (640, 640, 8, 0, 0, 0) or c not in (
                2,
                6,
            ):
                return False
            channels = 3 if c == 2 else 4
        if tag == b"IDAT":
            pixels.extend(data[start + 8 : end - 4])
        if tag == b"IEND" and channels and n == 0 and end == len(data):
            size = (640 * channels + 1) * 640
            reader = zlib.decompressobj()
            raw = reader.decompress(pixels, size + 1)
            return (
                reader.eof
                and not reader.unused_data
                and len(raw) == size
                and len(set(raw)) > 12
            )
        start = end
    return False


def distinct_heights(levels):
    """Coalesce numerical noise between coplanar STL facets, in millimeters.

    Compare each level to the first one in its group to prevent drift. Keep
    the original level values in the mesh record for independent inspection.
    """
    result = []
    for height in sorted(levels):
        if not result or height - result[-1] > 1e-9:
            result.append(height)
    return result


def grade(name, folder, *, targets=TARGETS, material=margin):
    """No credit for a UI message, a command log, or a partial export."""
    target = targets[name]
    result = {"pass": False}
    try:
        blobs = []
        for ext in ("stl", "png"):
            p = Path(folder) / ("part." + ext)
            if p.is_symlink() or not p.is_file() or p.stat().st_size > 4_000_000:
                raise ValueError("Missing or oversized artifact")
            data = p.read_bytes()
            result[ext + "_sha256"] = hashlib.sha256(data).hexdigest()
            blobs.append(data)
        mesh, png = blobs
        faces = triangles(mesh)
        data = topology(faces)
        levels = distinct_heights(data["levels"])
        expected = [
            [-target.width / 2, target.width / 2],
            [-target.depth / 2, target.depth / 2],
            [0, target.levels[-1]],
        ]
        checks = dict(
            preview=preview(png),
            closed=data["closed"],
            connected=data["connected"],
            holes=data["euler"] == 2 - 2 * target.holes,
            bounds=all(
                dist(a, b) < 0.02 for a, b in zip(data["bounds"], expected, strict=True)
            ),
            heights=len(levels) == len(target.levels)
            and dist(levels, target.levels) < 0.02,
            volume=abs(data["volume_mm3"] - target.volume) <= 0.0015 * target.volume,
        )
        result.update(mesh=data, checks=checks)
        if all(checks.values()):
            # Retain the first suite's grid and expand it to bound larger parts.
            result["sections"] = probe(
                faces,
                name,
                target.levels,
                material=material,
                x_extent=max(49, ceil(target.width / 2) + 1),
                y_extent=max(35, ceil(target.depth / 2) + 1),
            )
            checks["material"] = result["sections"]["mismatches"] == 0
        result["pass"] = all(checks.values())
    except (ValueError, OSError, struct.error, zlib.error) as exc:
        result["error"] = (
            str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        )
    return result
