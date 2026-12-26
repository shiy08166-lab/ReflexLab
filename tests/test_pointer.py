"""Native gesture contracts without a display, OS hooks or external packages."""

import asyncio
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from reflexlab.models import Stopped
from reflexlab.pointer import Pointer, Region, Takeover


class Device:
    def __init__(self):
        self.region = Region(10, 30, 240, 100)
        self.current = (12, 32)
        self.events = []
        self.button = False
        self.down = asyncio.Event()
        self.interrupted = False

    def position(self):
        return self.current

    def check(self):
        if self.interrupted:
            raise Takeover("User input")

    def confirm(self, point):
        if self.current != point:
            raise Takeover("Moved")

    def emit(self, kind, point):
        self.events.append(kind)
        self.region.check(point)
        self.current = point
        if kind == "down":
            self.button = True
            self.down.set()

    def release(self):
        self.events.append("up")
        self.button = False


class GestureTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.device = Device()
        self.p = Pointer(self.device, "normal")

    async def test_stays_inside_region_even_from_outside(self):
        self.device.current = (-60, -25)
        await self.p.click((12, 40))
        self.assertEqual(self.device.current, (12, 40))
        self.assertEqual(self.device.events[-2:], ["down", "up"])
        self.assertGreater(self.p.stats["moves"], 1)
        self.assertFalse(self.device.button)

    async def test_invalid_target_never_moves(self):
        for point in [(10, 29), (250, 66), (50, 130), (float("nan"), 56)]:
            with self.assertRaises(Stopped):
                await self.p.drag((12, 32), point)
        with self.assertRaises(Stopped):
            await self.p.drag((12, 32), (12, 32))
        with self.assertRaises(Stopped):
            Pointer(self.device, "instant")
        with self.assertRaises(Stopped):
            Region(0, 0, 10, float("inf"))
        self.assertFalse(self.device.events)

    async def test_cancel_drag_releases_button_once(self):
        task = asyncio.create_task(self.p.drag((35, 50), (240, 40)))
        await asyncio.wait_for(self.device.down.wait(), 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertFalse(self.device.button)
        self.assertEqual(self.device.events.count("up"), 1)
        self.assertEqual(self.p.stats["ups"], 1)

    async def test_takeover_during_drag_stops_posting(self):
        def guard():
            if "drag" in self.device.events:
                raise Takeover("Foreground lost")

        mouse = Pointer(self.device, guard=guard)
        with self.assertRaises(Takeover):
            await mouse.drag((18, 48), (164, 101))
        self.assertEqual(self.device.events[-3:], ["down", "drag", "up"])
        self.assertFalse(self.device.button)

    async def test_revalidate_after_motion_and_before_press(self):
        for failure in (Stopped("Control changed"), Takeover("Page challenge")):
            verify = AsyncMock(side_effect=failure)
            with self.assertRaises(type(failure)):
                await self.p.click((22, 33), verify=verify)
            verify.assert_awaited_once()
            self.assertNotIn("down", self.device.events)

    async def test_user_motion_during_final_check_prevents_press(self):
        async def changed():
            self.device.interrupted = True

        with self.assertRaises(Takeover):
            await self.p.click((22, 33), verify=changed)
        self.assertNotIn("down", self.device.events)

    async def test_speed_changes_travel_time(self):
        times = []
        for speed in ("slow", "normal", "fast"):
            clock = 0

            async def advance(dt):
                nonlocal clock
                clock += max(0.01, dt * 1000)

            with (
                patch("reflexlab.pointer.now", lambda: clock),
                patch("reflexlab.pointer.asyncio.sleep", advance),
            ):
                device = Device()
                cursor = Pointer(device, speed)
                await cursor.move((240, 32))
                self.assertEqual(device.current, (240, 32))
                self.assertNotIn("down", device.events)
                times.append(cursor.stats["movement_ms"])
        self.assertGreater(times[0], times[1])
        self.assertGreater(times[1], times[2])
