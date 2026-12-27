"""Visible, bounded pointer gestures. Coordinates are screen points, never pixels."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass

from .models import Stopped, now

SPEEDS = {"slow": 650, "normal": 1500, "fast": 3000}


class Takeover(Stopped):
    """A user or a foreground change interrupted this gesture."""

    def __init__(
        self, message="Pointer control returned to the user.", *, cause="window"
    ):
        super().__init__(message)
        self.cause = cause


@dataclass(frozen=True)
class Region:
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self):
        if (
            not all(math.isfinite(v) for v in (self.x, self.y, self.width, self.height))
            or min(self.width, self.height) < 2
        ):
            raise Stopped("Invalid pointer region.")

    def contains(self, point):
        x, y = point
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.height

    def check(self, point):
        if not self.contains(point):
            raise Stopped("Pointer target outside the task region.")
        return point

    def clamp(self, point):
        return (
            max(self.x, min(self.x + self.width - 1, point[0])),
            max(self.y, min(self.y + self.height - 1, point[1])),
        )


class Pointer:
    """The backend owns one window. Any interruption unwinds a held button."""

    supported_speeds = SPEEDS
    press_delay = 0.035
    release_delay = 0.035

    def __init__(self, backend, speed="normal", *, guard=None):
        if not isinstance(speed, str) or speed not in self.supported_speeds:
            raise Stopped("Choose slow, normal or fast pointer speed.")
        self.backend = backend
        self.speed = speed
        self.guard = guard
        self.reset()

    def reset(self):
        self.stats = dict(
            speed=self.speed, moves=0, downs=0, ups=0, drags=0, movement_ms=0
        )

    def check(self):
        if self.guard:
            self.guard()
        self.backend.check()

    async def _move(self, target, held):
        b = self.backend
        b.region.check(target)
        self.check()
        origin = b.region.clamp(b.position())
        duration = max(0.035, math.dist(origin, target) / SPEEDS[self.speed])
        started = now()
        while True:
            self.check()
            progress = min(1, (now() - started) / (duration * 1000))
            point = (
                target
                if progress == 1
                else tuple(a + (z - a) * progress for a, z in zip(origin, target))
            )
            b.emit("drag" if held else "move", b.region.check(point))
            self.stats["moves"] += 1
            if progress == 1:
                break
            await asyncio.sleep(min(1 / 60, duration * (1 - progress)))
        self.stats["movement_ms"] = round(
            self.stats["movement_ms"] + now() - started, 3
        )

    async def move(self, point):
        await self._move(point, False)

    async def click(self, point, *, verify=None):
        await self._gesture(point, None, verify)

    async def drag(self, start, end, *, verify=None):
        self.backend.region.check(end)
        if start == end:
            raise Stopped("Choose two different drag points.")
        await self._gesture(start, end, verify)

    async def _gesture(self, point, end, verify):
        await self.move(point)
        if verify:
            await verify()
        b = self.backend
        b.confirm(point)
        self.check()
        b.emit("down", point)
        self.stats["downs"] += 1
        try:
            if end is not None:
                self.stats["drags"] += 1
                self.pressed_at = now()
                # The destination needs a chance to capture the pointer after down.
                await asyncio.sleep(self.press_delay)
                await self._move(end, True)
                # Allow the last dragged event to reach the destination before release.
                await asyncio.sleep(self.release_delay)
                self.check()
                b.confirm(end)
        finally:
            # A pending pause, lost focus or cancelled coroutine must not strand a drag.
            b.release()
            self.stats["ups"] += 1
