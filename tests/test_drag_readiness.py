"""Exercise the shared drag worker without posting input or requiring macOS."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import Mock, call, patch

from reflexlab import mac_drag as drag
from reflexlab.mac_pointer import MacInput
from reflexlab.models import Stopped
from reflexlab.pointer import Region, Takeover


class Paused(Exception):
    """End the fake run once it reaches the explicit resume gate."""


class Readiness(IsolatedAsyncioTestCase):
    def setUp(self):
        self.clock = 0
        self.name = "Ocean.txt"
        self.task = dict(
            id="sample",
            phase="running",
            pointer_speed="normal",
            plan=dict(files=[self.name]),
        )
        engine = SimpleNamespace(
            _lock=nullcontext, _load=lambda: self.task, _save=Mock()
        )
        self.pair = Mock(finder=object(), target=object(), drop=(310, 40))
        self.pair.item.return_value = (100, 40)
        self.pair.expected.side_effect = tuple
        self.pair.content.return_value = (self.name,)
        self.job = drag.Job(engine, self.task, self.pair)
        self.device = Mock(region=Region(0, 0, 400, 100))
        self.device.focused.return_value = True
        self.device.position.return_value = (80, 40)
        self.job.device = self.device
        self.front = self.enterContext(patch.object(drag, "raise_window"))
        self.attributes = self.enterContext(
            patch.object(drag, "attr", return_value=None)
        )
        for ns in ["reflexlab.mac_drag", "reflexlab.pointer"]:
            self.enterContext(patch(ns + ".now", lambda: self.clock))
        self.enterContext(patch.object(drag.asyncio, "sleep", self.advance))

    async def advance(self, seconds):
        self.clock += seconds * 1000
        if self.task["phase"] == "paused":
            raise Paused()
        self.assertLess(self.clock, 5000)

    async def run_step(self):
        return await self.job.perform(0, self.name)

    def presses(self):
        return sum(args[0][0] == "down" for args in self.device.emit.call_args_list)

    async def test_ready_windows_do_not_get_reactivated(self):
        stats = await self.run_step()
        self.front.assert_not_called()
        self.assertEqual(stats["window_waits"], 0)
        self.assertEqual(stats["readiness_ms"], 35)
        self.assertEqual(self.presses(), 1)
        self.device.release.assert_called_once()

    async def test_delayed_activation_and_changing_location_require_two_good_reads(
        self,
    ):
        self.device.focused.side_effect = [False, False, True, True, True]
        self.pair.item.side_effect = [(99, 40)] + [(100, 40)] * 3
        stats = await self.run_step()
        self.front.assert_called_once_with(self.pair.finder)
        self.assertEqual(stats["window_waits"], 2)
        self.assertEqual(stats["readiness_ms"], 140)
        self.assertIn(call("down", (100, 40)), self.device.emit.call_args_list)

    async def test_covered_destination_then_finder(self):
        self.pair.check_drop.side_effect = [drag.WindowNotReady()] + [None] * 12
        self.device.focused.side_effect = [False] * 6 + [True] * 2
        stats = await self.run_step()
        self.assertEqual(
            self.front.call_args_list, [call(self.pair.target), call(self.pair.finder)]
        )
        self.assertEqual(stats["window_raises"], 2)
        self.assertEqual(self.presses(), 1)

    async def test_permanent_cover_pauses_with_no_motion(self):
        self.pair.check_drop.side_effect = drag.WindowNotReady()
        with self.assertRaises(Paused):
            await self.run_step()
        self.assertEqual(self.task["pause_reason"], "takeover")
        self.assertLessEqual(self.front.call_count, 8)
        self.device.emit.assert_not_called()
        self.device.close.assert_called_once()

    async def test_takeover_while_waiting_prevents_raise(self):
        self.device.focused.return_value = False
        self.device.check_input.side_effect = [None, Takeover()]
        with self.assertRaises(Paused):
            await self.run_step()
        self.front.assert_not_called()
        self.device.emit.assert_not_called()

    async def test_pause_reports_only_the_cause_and_needs_explicit_resume(self):
        self.device.check_input.side_effect = Takeover("private detail", cause="input")
        with self.assertRaises(Paused):
            await self.run_step()
        self.assertEqual(self.task["pause_reason"], "takeover")
        self.assertEqual(self.task["takeover_cause"], "input")
        self.assertNotIn("private detail", str(self.task))
        self.device.emit.assert_not_called()

    async def test_stop_during_readiness_prevents_any_motion(self):
        def stop_after_check():
            self.task["phase"] = "stopped"
            return False

        self.device.focused.side_effect = stop_after_check
        with self.assertRaisesRegex(Stopped, "Drag stopped"):
            await self.run_step()
        self.front.assert_not_called()
        self.device.emit.assert_not_called()

    async def test_unexpected_text_after_release_does_not_replay(self):
        self.pair.content.return_value = ("Other.txt",)
        with self.assertRaisesRegex(Stopped, "Unexpected drop content"):
            await self.run_step()
        self.assertEqual(self.presses(), 1)
        self.device.release.assert_called_once()

    async def test_dialog_or_minimization_requires_review(self):
        self.attributes.return_value = True
        with self.assertRaises(Paused):
            await self.run_step()
        self.front.assert_not_called()
        self.device.emit.assert_not_called()

    async def test_changed_document_never_recovers_as_an_overlay(self):
        self.pair.validate.side_effect = Stopped("document changed")
        with self.assertRaisesRegex(Stopped, "document changed"):
            await self.run_step()
        self.front.assert_not_called()
        self.device.emit.assert_not_called()

    async def test_route_covered_before_press_only_rechecks_once(self):
        self.device.check_path.side_effect = [drag.WindowNotReady(), None]
        stats = await self.run_step()
        self.assertEqual(stats["rechecks"], 1)
        self.assertEqual(self.presses(), 1)
        self.device.release.assert_called_once()

    async def test_persistent_route_cover_does_not_press(self):
        self.device.check_path.side_effect = drag.WindowNotReady()
        with self.assertRaises(Paused):
            await self.run_step()
        self.assertEqual(self.device.check_path.call_count, 2)
        self.assertEqual(self.presses(), 0)

    async def test_interrupted_hold_never_replays_a_possible_drop(self):
        def interrupt(kind, point):
            if kind == "drag":
                raise drag.WindowNotReady()

        self.device.emit.side_effect = interrupt
        with self.assertRaisesRegex(Stopped, "Interrupted after pressing"):
            await self.run_step()
        self.assertEqual(self.presses(), 1)
        self.device.release.assert_called_once()
        self.assertEqual(self.device.check_path.call_count, 1)

    async def test_cover_after_release_does_not_erase_verified_drop(self):
        self.device.release.side_effect = lambda: setattr(
            self.pair.check_drop, "side_effect", drag.WindowNotReady()
        )
        stats = await self.run_step()
        self.assertEqual(stats["ups"], 1)
        self.pair.content.assert_called_once()
        self.pair.validate.assert_called_with([self.name])


class Focus(TestCase):
    def test_a_different_finder_window_at_the_same_location_is_rejected(self):
        device = SimpleNamespace(
            root=object(), window=object(), bounds=(0, 0, 100, 100)
        )
        with (
            patch("reflexlab.mac_pointer.attribute", side_effect=[True, object()]),
            patch("reflexlab.mac_pointer.frame", return_value=device.bounds),
        ):
            self.assertFalse(MacInput.focused(device))

    def test_handoff_only_at_the_exact_destination(self):
        pair = SimpleNamespace(
            finder=object(),
            target=object(),
            area=object(),
            bounds=((0, 0, 50, 100), (50, 0, 50, 100)),
            drop=(75, 35),
        )
        device = Mock(pair=pair, pressed=True, last=pair.drop)
        device.position.return_value = pair.drop
        device.focused.return_value = False
        focus = {"Frontmost": True, "FocusedWindow": pair.target}
        with (
            patch.object(drag, "attr", side_effect=lambda w, k: focus[k]),
            patch.object(
                drag, "frame", side_effect=lambda w: pair.bounds[int(w == pair.target)]
            ),
            patch.object(drag, "hit", return_value=pair.area) as hit,
        ):
            drag.DragInput.check(device)
            for pressed, last, window, area, position in [
                (False, pair.drop, pair.target, pair.area, pair.drop),
                (True, (60, 35), pair.target, pair.area, pair.drop),
                (True, pair.drop, object(), pair.area, pair.drop),
                (True, pair.drop, pair.target, object(), pair.drop),
                (True, pair.drop, pair.target, pair.area, (60, 35)),
            ]:
                device.pressed, device.last = pressed, last
                focus["FocusedWindow"] = window
                hit.return_value = area
                device.position.return_value = position
                with self.assertRaises(Takeover):
                    drag.DragInput.check(device)
            device.position.return_value = pair.drop
            device.check_input.side_effect = Takeover()
            with self.assertRaises(Takeover):
                drag.DragInput.check(device)
