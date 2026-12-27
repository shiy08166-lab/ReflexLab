"""Rapid can reread a lagging waypoint, but can never replay a press."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from reflexlab import mac_drag, mac_pointer
from reflexlab.pointer import Region, Takeover


class RapidConfirmation(TestCase):
    def setUp(self):
        d = self.device = object.__new__(mac_drag.DragInput)
        self.target = (120, 120)
        self.previous = (300, 120)
        d.pair = SimpleNamespace(drop=(510, 130))
        d.region = Region(0, 0, 600, 380)
        d.grouped, d.pressed, d.web = True, False, None
        d.position_rechecks = 0
        d.last, d.previous_move = self.target, self.previous
        d.pid, d.window = 1, object()
        d.position = Mock()
        d.focused = Mock(return_value=True)
        d.check_input = Mock()
        d.emit = Mock()
        ax = self.ax = Mock()
        ax.AXUIElementCopyElementAtPosition.return_value = (0, object())
        ax.AXUIElementGetPid.return_value = (0, d.pid)
        self.enterContext(patch.object(mac_pointer, "AX", ax))
        self.enterContext(patch.object(mac_pointer, "attribute", return_value=d.window))

    def test_normal_arrival_needs_no_extra_check(self):
        d = self.device
        d.position.return_value = self.target
        d.confirm(self.target)
        self.assertEqual(d.position.call_count, 1)
        self.assertEqual(d.position_rechecks, 0)

    def test_lagging_waypoint_rechecks_once_without_posting(self):
        d = self.device
        d.position.side_effect = [self.previous, self.target]
        d.confirm(self.target)
        self.assertEqual(d.position_rechecks, 1)
        self.assertEqual(d.check_input.call_count, 2)
        self.assertEqual(d.focused.call_count, 2)
        self.ax.AXUIElementCopyElementAtPosition.assert_called_once()
        d.emit.assert_not_called()

    def test_reread_requires_the_same_foreground_window_and_target(self):
        d = self.device
        d.position.side_effect = [self.previous, self.target]
        self.ax.AXUIElementGetPid.return_value = (0, d.pid + 1)
        with self.assertRaises(Takeover) as exc:
            d.confirm(self.target)
        self.assertEqual(exc.exception.cause, "window")
        d.emit.assert_not_called()

    def test_mismatches_fail_closed(self):
        d = self.device
        for pos, rapid, last, prior in [
            ((303, 120), True, self.target, self.previous),
            (self.previous, True, (121, 120), self.previous),
            (self.previous, True, self.target, None),
            (self.previous, False, self.target, self.previous),
        ]:
            with self.subTest(pos=pos, rapid=rapid, last=last, prior=prior):
                d.grouped, d.last, d.previous_move = rapid, last, prior
                d.position = Mock(side_effect=[pos, self.target])
                with self.assertRaises(Takeover) as exc:
                    d.confirm(self.target)
                self.assertEqual(exc.exception.cause, "position")
                self.assertEqual(d.position.call_count, 1)
        self.ax.AXUIElementCopyElementAtPosition.assert_not_called()
        d.emit.assert_not_called()

    def test_second_read_must_be_within_two_points(self):
        d = self.device
        d.position.side_effect = [self.previous, (122.01, 120), self.target]
        with self.assertRaises(Takeover) as exc:
            d.confirm(self.target)
        self.assertEqual(exc.exception.cause, "position")
        self.assertEqual(d.position.call_count, 2)
        self.assertIsNone(d.previous_move)
        d.emit.assert_not_called()

    def test_held_drag_never_rechecks(self):
        d = self.device
        d.pressed = True
        d.last = d.pair.drop
        d.position.side_effect = [self.previous, d.pair.drop]
        d.pair.target = object()
        d.pair.bounds = ((0, 0, 300, 380), (300, 0, 300, 380))
        with (
            patch.object(mac_drag, "frame", return_value=d.pair.bounds[1]),
            self.assertRaises(Takeover),
        ):
            d.confirm(d.pair.drop)
        self.assertEqual(d.position.call_count, 1)
        d.emit.assert_not_called()

    def test_input_during_confirmation_takes_priority_over_a_later_good_read(self):
        d = self.device
        for cause in ("input", "monitor", "focus"):
            with self.subTest(cause=cause):
                d.previous_move = self.previous
                d.position = Mock(side_effect=[self.previous, self.target])
                d.check_input.side_effect = (
                    [None, Takeover(cause=cause)] if cause != "focus" else None
                )
                d.focused.side_effect = [True, cause != "focus"]
                with self.assertRaises(Takeover) as exc:
                    d.confirm(self.target)
                self.assertEqual(exc.exception.cause, cause)
                self.assertEqual(d.position.call_count, 1)
        self.ax.AXUIElementCopyElementAtPosition.assert_not_called()
        d.emit.assert_not_called()


class InterruptionLatch(TestCase):
    def setUp(self):
        self.q = Mock(
            kCGEventTapDisabledByTimeout=10,
            kCGEventTapDisabledByUserInput=11,
            kCGEventSourceUserData=12,
            kCGEventFlagMaskCommand=1,
            kCGEventFlagMaskControl=2,
            kCGEventFlagMaskAlternate=4,
            kCGEventFlagMaskShift=8,
        )
        self.enterContext(patch.object(mac_pointer, "Q", self.q))
        self.enterContext(patch.object(mac_pointer, "CF", Mock()))
        d = self.device = object.__new__(mac_pointer.MacInput)
        d.interrupted = d.pressed = False
        d.interruption = None
        d.mode, d.tag, d.tap = "test", 5, object()
        d.app = Mock()
        d.app.isTerminated.return_value = False
        self.q.CGEventTapIsEnabled.return_value = True
        self.q.CGEventSourceFlagsState.return_value = 0
        self.q.CGEventSourceButtonState.return_value = False

    def test_matching_events_cannot_clear_an_input_interrupt(self):
        d = self.device
        self.q.CGEventGetIntegerValueField.return_value = d.tag
        d._observe(None, 1, object(), None)
        d.check_input()
        self.q.CGEventGetIntegerValueField.return_value = 0
        d._observe(None, 1, object(), None)
        self.q.CGEventGetIntegerValueField.return_value = d.tag
        d._observe(None, 1, object(), None)
        with self.assertRaises(Takeover) as exc:
            d.check_input()
        self.assertEqual(exc.exception.cause, "input")
        self.q.CGEventPost.assert_not_called()

    def test_disabled_tap_stops_input_without_event_field_access(self):
        for code in (10, 11):
            self.device._observe(None, code, None, None)
            with self.assertRaises(Takeover) as exc:
                self.device.check_input()
            self.assertEqual(exc.exception.cause, "monitor")
        self.q.CGEventGetIntegerValueField.assert_not_called()

    def test_quartz_state_alone_still_stops_input(self):
        for tap, flags, button, expected in (
            (False, 0, False, "monitor"),
            (True, 8, False, "input"),
            (True, 0, True, "input"),
        ):
            self.q.CGEventTapIsEnabled.return_value = tap
            self.q.CGEventSourceFlagsState.return_value = flags
            self.q.CGEventSourceButtonState.return_value = button
            with self.assertRaises(Takeover) as exc:
                self.device.check_input()
            self.assertEqual(exc.exception.cause, expected)
