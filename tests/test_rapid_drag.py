"""Rapid is a locally approved Finder experiment, separate from web gestures."""

import select
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from reflexlab.drag import SAMPLES, admit
from reflexlab.mac_drag import RapidDrag, Transfer, watch_grant
from reflexlab.models import Stopped
from reflexlab.pointer import Pointer, Region, Takeover


class LocalApproval(unittest.TestCase):
    def test_rapid_requires_a_matching_local_speed_and_prepared_names(self):
        plan = {"files": list(SAMPLES)}
        session = {"files": SAMPLES, "speed": "rapid"}
        admit(session, plan, None)
        admit(session, plan, "rapid")
        for speed in ("slow", "normal", "fast"):
            with self.assertRaises(Stopped):
                admit(session, plan, speed)
            with self.assertRaises(Stopped):
                admit(dict(session, speed=speed), plan, "rapid")
        with self.assertRaises(Stopped):
            admit(session, {"files": ["Other.txt"]}, None)
        with self.assertRaises(Stopped):
            Pointer(Mock(), "rapid")

    def test_only_rapid_arms_a_watcher_and_missing_grant_is_safe(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "grant"
            for mode in ("rapid", "slow", "normal", "fast"):
                with watch_grant(path, mode) as q:
                    self.assertIsNone(q)

    @unittest.skipUnless(hasattr(select, "kqueue"), "kqueue unavailable")
    def test_wakes_on_actual_grant_consumption_and_closes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "grant"
            path.touch()
            with watch_grant(path, "rapid") as q:
                self.assertIsNotNone(q)
                path.unlink()
                self.assertTrue(q.control(None, 1, 0.4))
            self.assertTrue(q.closed)

    def test_cached_fields_never_authorize_stale_rows_or_an_obstructed_source(self):
        pair = object.__new__(Transfer)
        pair.finder = object()
        field, outline, row = object(), object(), object()
        pair.prepared_fields = ([field], [(outline, (row,))])
        attrs = {
            "Role": "AXTextField",
            "Value": "Pine.txt",
            "Window": pair.finder,
            "Rows": [row],
            "Selected": False,
        }
        with (
            patch("reflexlab.mac_drag.attr", side_effect=lambda w, k: attrs[k]),
            patch("reflexlab.mac_drag.frame", return_value=(100, 100, 80, 24)),
            patch("reflexlab.mac_drag.hit", return_value=field) as hit,
        ):
            self.assertEqual(pair.item("Pine.txt"), (140, 112))
            for attr, value in (
                ("Window", object()),
                ("Value", "Other.txt"),
                ("Role", "AXButton"),
                ("Rows", [object()]),
            ):
                with patch.dict(attrs, {attr: value}), self.assertRaises(Stopped):
                    pair.item("Pine.txt")
            hit.return_value = object()
            with self.assertRaises(Takeover):
                pair.item("Pine.txt")

    def test_standby_monitor_is_enabled_once_and_checked_before_use(self):
        from reflexlab.mac_drag import DragInput

        device = object.__new__(DragInput)
        device.standby = True
        device.tap = None
        device._listen = Mock()
        device.check_input = Mock(side_effect=Takeover("external input"))
        with self.assertRaises(Takeover):
            device.arm()
        with self.assertRaises(Stopped):
            device.arm()
        device._listen.assert_called_once()
        device.check_input.assert_called_once()


class RapidTrajectory(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.pos = (700, 310)
        self.events = []
        self.device = Mock(region=Region(0, 0, 1600, 900))
        self.device.position.side_effect = lambda: self.pos
        self.device.emit.side_effect = self.emit
        self.mouse = RapidDrag(self.device, "rapid")
        self.start = (100, 100)
        self.end = (900, 700)

    def emit(self, kind, point):
        self.events.append((kind, point))
        self.pos = point

    async def test_bounded_segment_length_and_native_lifecycle(self):
        import math

        await self.mouse.drag(self.start, self.end)
        self.device.confirm.assert_any_call(self.start)
        self.device.confirm.assert_any_call(self.end)
        self.device.release.assert_called_once()
        self.assertEqual(self.mouse.stats["downs"], 1)
        self.assertEqual(self.mouse.stats["ups"], 1)
        self.assertEqual(self.mouse.stats["carry_pt"], 1000)
        index = self.events.index(("down", self.start))
        self.assertGreater(index, 1)
        self.assertEqual(self.events[-1], ("drag", self.end))
        self.assertEqual(self.events[index - 1], ("move", self.start))
        drags = [self.start] + [p for k, p in self.events[index + 1 :] if k == "drag"]
        self.assertAlmostEqual(math.dist(drags[0], drags[1]), 14)
        self.assertAlmostEqual(math.dist(drags[-2], drags[-1]), 16)
        for a, b in zip(drags, drags[1:]):
            self.assertLessEqual(math.dist(a, b), 135)
            self.assertLess(math.dist(b, self.end), math.dist(a, self.end))
            self.assertAlmostEqual(3 * (b[0] - 100), 4 * (b[1] - 100))

    async def test_pause_during_rapid_drag_releases_once(self):
        def interrupt():
            if self.events and self.events[-1][0] == "drag":
                raise Takeover("stop")

        self.mouse.guard = interrupt
        with self.assertRaises(Takeover):
            await self.mouse.drag(self.start, self.end)
        self.assertNotIn(("drag", self.end), self.events)
        self.device.release.assert_called_once()

    async def test_rejected_route_never_presses(self):
        async def reject():
            raise Takeover("covered")

        with self.assertRaises(Takeover):
            await self.mouse.drag(self.start, self.end, verify=reject)
        self.assertFalse(any(k == "down" for k, _ in self.events))
        self.device.release.assert_not_called()

    def make_job(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from reflexlab.mac_drag import Job

        name = "Pine.txt"
        task = dict(
            id="one", phase="running", pointer_speed="rapid", plan={"files": [name]}
        )
        engine = SimpleNamespace(_lock=nullcontext, _load=lambda: task, _save=Mock())
        pair = Mock(finder=object(), target=object(), drop=self.end)
        pair.item.return_value = self.start
        pair.expected.side_effect = tuple
        pair.content.return_value = (name,)
        job = Job(engine, task, pair)
        self.device.standby = True
        self.device.focused.return_value = True
        job.device = self.device
        self.enterContext(patch("reflexlab.mac_drag.attr", return_value=False))
        return job

    async def test_read_only_route_check_joins_before_press(self):
        import threading

        job = self.make_job()
        moving = threading.Event()
        inspected = threading.Event()

        def scan(start):
            self.assertEqual(start, self.start)
            self.assertTrue(moving.wait(1))
            inspected.set()

        def emit(kind, point):
            if kind == "move":
                moving.set()
            if kind == "down":
                self.assertTrue(inspected.is_set())
            self.emit(kind, point)

        self.device.scan_path.side_effect = scan
        self.device.emit.side_effect = emit
        stats = await job.perform(0, "Pine.txt")
        self.assertEqual(stats["downs"], 1)
        self.assertEqual(stats["ups"], 1)
        self.assertTrue(inspected.is_set())
        self.device.arm.assert_called_once()
        self.assertGreaterEqual(job.pair.item.call_count, 3)

    async def test_parallel_validation_failure_blocks_press(self):
        job = self.make_job()
        self.device.scan_path.side_effect = Stopped("route blocked")
        with self.assertRaisesRegex(Stopped, "route blocked"):
            await job.perform(0, "Pine.txt")
        self.assertTrue(all(kind == "move" for kind, _ in self.events))
        self.device.release.assert_not_called()

    async def test_document_change_during_scan_cannot_authorize_press(self):
        import threading

        job = self.make_job()
        changed = threading.Event()

        def validate(previous):
            if changed.is_set():
                raise Stopped("changed during scan")

        job.pair.validate.side_effect = validate
        self.device.scan_path.side_effect = lambda start: changed.set()
        with self.assertRaisesRegex(Stopped, "changed during scan"):
            await job.perform(0, "Pine.txt")
        self.assertTrue(changed.is_set())
        self.assertTrue(all(kind == "move" for kind, _ in self.events))
        self.device.release.assert_not_called()

    async def test_rapid_covered_route_gets_one_unpressed_recheck(self):
        from reflexlab.mac_drag import WindowNotReady

        job = self.make_job()
        self.device.scan_path.side_effect = [WindowNotReady(), None]
        stats = await job.perform(0, "Pine.txt")
        self.assertEqual(stats["rechecks"], 1)
        self.assertEqual(stats["downs"], 1)
        self.assertEqual(stats["ups"], 1)
        self.assertEqual(self.device.scan_path.call_count, 2)
        self.assertGreaterEqual(stats["first_move_ms"], 0)
        self.assertGreaterEqual(stats["drag_start_ms"], 0)
        self.assertGreaterEqual(stats["arm_ms"], 0)
        self.device.release.assert_called_once()
