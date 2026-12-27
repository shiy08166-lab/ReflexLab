"""Verify the Rapid input lifecycle and AX reads without real desktop input."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, call, patch

from reflexlab import mac_drag as drag
from reflexlab import mac_pointer as pointer
from reflexlab.models import Stopped
from reflexlab.pointer import Takeover


class InputMonitorTests(TestCase):
    def setUp(self):
        self.quartz = Mock(
            kCGEventTapDisabledByTimeout=10,
            kCGEventTapDisabledByUserInput=11,
            kCGEventSourceUserData=12,
        )
        self.cf = Mock()
        for backend in (drag, pointer):
            self.enterContext(patch.object(backend, "Q", self.quartz))
            self.enterContext(patch.object(backend, "CF", self.cf))
        device = object.__new__(drag.DragInput)
        self.device = device
        device.standby = True
        device.tap = None
        device.source = None
        device.interrupted = False
        device.parking = False
        device.pressed = False
        device.tag = 42
        device.loop = object()
        device.mode = "test"
        device.check_input = Mock()
        self.tap = object()
        self.quartz.CGEventTapIsEnabled.return_value = False

        def create(*, park=False):
            device.tap = self.tap if park else object()

        device._listen = Mock(side_effect=create)

    def acknowledge(self, *_):
        self.device._observe(None, 11, None, None)

    def test_only_the_deliberate_disable_is_acknowledged(self):
        self.cf.CFRunLoopRunInMode.side_effect = self.acknowledge
        d = self.device
        d.park()
        self.assertFalse(d.interrupted)
        self.assertFalse(d.parking)
        self.assertTrue(d.standby)
        self.quartz.CGEventTapEnable.assert_not_called()
        d.arm()
        d._listen.assert_called_once_with(park=True)
        self.quartz.CGEventTapEnable.assert_called_once_with(self.tap, True)
        d.check_input.assert_called_once()
        with self.assertRaises(Stopped):
            d.arm()
        d._observe(None, 11, None, None)
        self.assertTrue(d.interrupted)
        self.quartz.CGEventGetIntegerValueField.assert_not_called()

    def test_late_notifications_and_real_takeover_are_never_reset(self):
        for kind in (10, 11, 42):
            with self.subTest(kind=kind):
                d = self.device
                d.interrupted = False
                d.parking = True
                self.quartz.CGEventTapIsEnabled.return_value = True
                self.quartz.CGEventGetIntegerValueField.return_value = 0
                d._observe(None, kind, object(), None)
                self.assertTrue(d.interrupted)

    def test_missing_ack_discards_tap_and_arms_a_fresh_monitor(self):
        d = self.device
        d.park()
        self.assertFalse(d.parking)
        self.assertIsNone(d.tap)
        self.cf.CFMachPortInvalidate.assert_called_once_with(self.tap)
        d.arm()
        self.assertIsNot(d.tap, self.tap)
        self.assertEqual(d._listen.call_args_list, [call(park=True), call()])
        d.check_input.assert_called_once()

    def test_unexpected_active_tap_cannot_be_reused(self):
        self.cf.CFRunLoopRunInMode.side_effect = self.acknowledge
        d = self.device
        d.park()
        self.quartz.CGEventTapIsEnabled.return_value = True
        with self.assertRaisesRegex(Stopped, "Unexpected active"):
            d.arm()
        self.quartz.CGEventTapEnable.assert_not_called()

    def test_takeover_when_enabling_precedes_motion(self):
        self.cf.CFRunLoopRunInMode.side_effect = self.acknowledge
        d = self.device
        d.park()
        d.check_input.side_effect = Takeover("stop")
        with self.assertRaises(Takeover):
            d.arm()
        self.quartz.CGEventPost.assert_not_called()


class WindowReads(TestCase):
    def test_partial_or_failed_reads_fall_back_to_both_attributes(self):
        ax = Mock(kAXCopyMultipleAttributeOptionStopOnError=1)
        names = ("AXFrontmost", "AXFocusedWindow")
        root, correct, stale = object(), object(), object()
        with (
            patch.object(pointer, "AX", ax),
            patch.object(pointer, "attribute", side_effect=[False, correct] * 3) as get,
        ):
            for result in [(0, [True]), (-1, [True, stale]), (0, None)]:
                ax.AXUIElementCopyMultipleAttributeValues.return_value = result
                self.assertEqual(pointer.read_pair(root, names), (False, correct))
            self.assertEqual(
                get.call_args_list,
                [call(root, "Frontmost"), call(root, "FocusedWindow")] * 3,
            )
            ax.AXUIElementCopyMultipleAttributeValues.return_value = (
                0,
                [True, correct],
            )
            self.assertEqual(pointer.read_pair(root, names), (True, correct))
            self.assertEqual(get.call_count, 6)

    def test_grouped_focus_rejects_a_different_window_or_moved_bounds(self):
        device = SimpleNamespace(
            grouped=True, root=object(), window=object(), bounds=(1, 2, 3, 4)
        )
        with (
            patch.object(drag, "read_pair") as read,
            patch.object(drag, "frame", return_value=device.bounds) as frame,
        ):
            read.return_value = (True, device.window)
            self.assertTrue(drag.DragInput.focused(device))
            frame.assert_called_once_with(device.window, grouped=True)
            frame.return_value = (2, 2, 3, 4)
            self.assertFalse(drag.DragInput.focused(device))
            frame.return_value = device.bounds
            for values in ((False, device.window), (True, object()), (None, None)):
                read.return_value = values
                self.assertFalse(drag.DragInput.focused(device))

    def test_activity_ends_on_takeover_and_skips_non_rapid(self):
        app = Mock()
        process = app.NSProcessInfo.processInfo.return_value
        with patch.object(drag, "App", app):
            with drag.active_gesture(False):
                app.NSProcessInfo.processInfo.assert_not_called()
            with self.assertRaises(Takeover), drag.active_gesture(True):
                raise Takeover("interrupted")
        process.endActivity_.assert_called_once_with(
            process.beginActivityWithOptions_reason_.return_value
        )
