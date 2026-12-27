"""Optional PyObjC backend for a foreground macOS window. No keyboard data is read."""

from __future__ import annotations

import math
import secrets

from .models import Stopped
from .pointer import Region, Takeover

try:
    import AppKit as App
    import ApplicationServices as AX
    import Quartz as Q
    import CoreFoundation as CF
except ImportError:
    AX = App = Q = CF = None


def permissions():
    if App is None:
        raise Stopped("Install the mac extra in the catalog Python environment.")
    if not (
        AX.AXIsProcessTrusted()
        and Q.CGPreflightPostEventAccess()
        and Q.CGPreflightListenEventAccess()
    ):
        raise Stopped("Native pointer requires Accessibility and Input Monitoring.")


def attribute(element, name):
    rc, value = AX.AXUIElementCopyAttributeValue(element, "AX" + name, None)
    return value if not rc else None


def read_pair(element, names):
    """Read two AX values together when supported, never use a partial result."""
    rc, values = AX.AXUIElementCopyMultipleAttributeValues(
        element, names, AX.kAXCopyMultipleAttributeOptionStopOnError, None
    )
    if not rc and values is not None and len(values) == 2:
        return tuple(values)
    return tuple(attribute(element, name[2:]) for name in names)


def frame(element, *, grouped=False):
    if grouped:
        values = read_pair(element, ("AXPosition", "AXSize"))
    else:
        values = (attribute(element, key) for key in ("Position", "Size"))
    result = []
    for value, value_type in zip(
        values, (AX.kAXValueCGPointType, AX.kAXValueCGSizeType), strict=True
    ):
        if value is None:
            return None
        ok, pair = AX.AXValueGetValue(value, value_type, None)
        if not ok:
            return None
        result.extend(pair)
    return tuple(result)


def web_frame(node, viewport):
    # Match the viewport, not the address bar, browser chrome or a nested scroll area.
    for _ in range(48):
        if node is None:
            break
        if attribute(node, "Role") in ("AXWebArea", "AXScrollArea"):
            rect = frame(node)
            if rect and rect[2:] == viewport:
                return rect
        node = attribute(node, "Parent")
    return None


class MacInput:
    """Bind once to an explicit PID and a rectangle inside its focused window."""

    def __init__(self, pid, region=None, *, viewport=None):
        self._bind(pid, region, viewport=viewport)

    def _bind(self, pid, region, *, viewport=None, prepared=None, standby=False):
        # A prepared transfer can start listening before restoring focus. All
        # ordinary callers must still supply the currently focused window.
        permissions()
        if len(App.NSScreen.screens()) != 1:
            raise Stopped("Native pointer currently requires a single display.")
        self.pid = pid
        self.app = App.NSRunningApplication.runningApplicationWithProcessIdentifier_(
            pid
        )
        self.root = AX.AXUIElementCreateApplication(pid)
        self.window = (
            attribute(self.root, "FocusedWindow") if prepared is None else prepared
        )
        self.bounds = frame(self.window) if self.window else None
        if (
            not self.app
            or not self.bounds
            or (prepared is None and not attribute(self.root, "Frontmost"))
        ):
            raise Takeover("Bring the task window to the front.")
        x, y, w, h = self.bounds
        self.viewport = viewport
        self.web = None
        if viewport:
            if self.app.bundleIdentifier() not in (
                "com.google.chrome.for.testing",
                "org.chromium.Chromium",
            ):
                raise Stopped("Native pointer requires the dedicated test browser.")
            # A point query also initializes the browser accessibility bridge.
            AX.AXUIElementSetAttributeValue(self.root, "AXManualAccessibility", True)
            rc, node = AX.AXUIElementCopyElementAtPosition(
                self.root, x + w / 2, y + h / 2, None
            )
            self.web = None if rc else web_frame(node, viewport)
            if not self.web:
                raise Stopped("Could not verify the browser content area.")
            left, top, width, height = self.web
            region = Region(
                left, top, min(width, x + w - left), min(height, y + h - top)
            )
        display = App.NSScreen.screens()[0].frame().size
        if (
            not isinstance(region, Region)
            or region.x < max(0, x)
            or region.y < max(0, y)
            or region.x + region.width > min(x + w, display.width)
            or region.y + region.height > min(y + h, display.height)
        ):
            raise Stopped("Keep the task area fully visible on the display.")
        self.region = region
        self.tag = secrets.randbits(50) + 1
        self.interrupted = False
        self.interruption = None
        self.pressed = False
        self.last = None
        self.tap = self.source = None
        self.loop = CF.CFRunLoopGetCurrent()
        # Drain the rapid input monitor independently of unrelated AppKit
        # updates. No event filter or takeover condition changes.
        self.mode = "lab.reflexlab.drag.input" if standby else CF.kCFRunLoopDefaultMode
        if not standby:
            self._listen()

    def _listen(self, *, park=False):
        # Listen-only. Never suppress, read or store a user's keystrokes.
        events = (
            Q.kCGEventMouseMoved,
            Q.kCGEventLeftMouseDown,
            Q.kCGEventLeftMouseUp,
            Q.kCGEventRightMouseDown,
            Q.kCGEventOtherMouseDown,
            Q.kCGEventScrollWheel,
            Q.kCGEventLeftMouseDragged,
            Q.kCGEventRightMouseDragged,
            Q.kCGEventOtherMouseDragged,
            Q.kCGEventKeyDown,
            Q.kCGEventFlagsChanged,
        )
        self.tap = Q.CGEventTapCreate(
            Q.kCGSessionEventTap,
            Q.kCGHeadInsertEventTap,
            Q.kCGEventTapOptionListenOnly,
            sum(1 << event for event in events),
            self._observe,
            None,
        )
        if not self.tap:
            raise Stopped("Input Monitoring unavailable. No pointer input sent.")
        if park:
            Q.CGEventTapEnable(self.tap, False)
        self.source = CF.CFMachPortCreateRunLoopSource(None, self.tap, 0)
        CF.CFRunLoopAddSource(self.loop, self.source, self.mode)
        if not park:
            Q.CGEventTapEnable(self.tap, True)

    def _observe(self, proxy, kind, event, context):
        if not self.interrupted:
            if kind in (
                Q.kCGEventTapDisabledByTimeout,
                Q.kCGEventTapDisabledByUserInput,
            ):
                self.interruption = "monitor"
            elif (
                Q.CGEventGetIntegerValueField(event, Q.kCGEventSourceUserData)
                != self.tag
            ):
                self.interruption = "input"
            else:
                return event
            self.interrupted = True
        return event

    def position(self):
        return tuple(Q.CGEventGetLocation(Q.CGEventCreate(None)))

    def focused(self):
        return (
            attribute(self.root, "Frontmost")
            and attribute(self.root, "FocusedWindow") == self.window
            and frame(self.window) == self.bounds
        )

    def check_input(self):
        CF.CFRunLoopRunInMode(self.mode, 0, False)
        state = Q.kCGEventSourceStateCombinedSessionState
        if self.interrupted:
            raise Takeover(cause=self.interruption or "input")
        if not self.tap or not Q.CGEventTapIsEnabled(self.tap):
            raise Takeover(cause="monitor")
        if self.app.isTerminated():
            raise Takeover(cause="focus")
        if Q.CGEventSourceFlagsState(state) & (
            Q.kCGEventFlagMaskCommand
            | Q.kCGEventFlagMaskControl
            | Q.kCGEventFlagMaskAlternate
            | Q.kCGEventFlagMaskShift
        ) or any(
            Q.CGEventSourceButtonState(state, i)
            for i in range(1 if self.pressed else 0, 3)
        ):
            raise Takeover(cause="input")

    def check(self):
        self.check_input()
        if not self.focused():
            raise Takeover(cause="focus")

    def at_target(self, point):
        return math.dist(self.position(), point) <= 2

    def confirm(self, point):
        self.region.check(point)
        self.check()
        if not self.at_target(point):
            raise Takeover("Pointer moved away from the target.", cause="position")
        rc, node = AX.AXUIElementCopyElementAtPosition(
            AX.AXUIElementCreateSystemWide(), *point, None
        )
        if rc or AX.AXUIElementGetPid(node, None) != (0, self.pid):
            raise Takeover("Another window covers the target.")
        if attribute(node, "Window") != self.window:
            raise Takeover("The target window changed.")
        if self.web and web_frame(node, self.viewport) != self.web:
            raise Takeover("The browser content area changed.")

    def _event(self, kind, point):
        event = Q.CGEventCreateMouseEvent(None, kind, point, Q.kCGMouseButtonLeft)
        Q.CGEventSetIntegerValueField(event, Q.kCGEventSourceUserData, self.tag)
        Q.CGEventSetIntegerValueField(event, Q.kCGMouseEventClickState, 1)
        Q.CGEventSetFlags(event, 0)
        return event

    def emit(self, kind, point):
        self.region.check(point)
        if (kind == "drag") != self.pressed:
            raise Stopped("Invalid mouse button state.")
        code = {
            "move": Q.kCGEventMouseMoved,
            "drag": Q.kCGEventLeftMouseDragged,
            "down": Q.kCGEventLeftMouseDown,
        }[kind]
        if kind == "drag":
            self._check_drag(point)
        Q.CGEventPost(Q.kCGHIDEventTap, self._event(code, point))
        self.last = point
        if kind == "down":
            self.pressed = True

    def _check_drag(self, point):
        rc, node = AX.AXUIElementCopyElementAtPosition(
            AX.AXUIElementCreateSystemWide(), *point, None
        )
        if (
            rc
            or AX.AXUIElementGetPid(node, None) != (0, self.pid)
            or attribute(node, "Window") != self.window
        ):
            raise Takeover("Drag interrupted by another window.")

    def release(self):
        if self.pressed:
            try:
                # Match the down event's HID stream. A process-only up can leave
                # the global button pressed. Never pull a user's cursor back.
                point = (
                    self.position()
                    if self.interrupted or not attribute(self.root, "Frontmost")
                    else self.last
                )
                Q.CGEventPost(
                    Q.kCGHIDEventTap, self._event(Q.kCGEventLeftMouseUp, point)
                )
            finally:
                self.pressed = False

    def close(self):
        self.release()
        if self.tap:
            Q.CGEventTapEnable(self.tap, False)
            if self.source:
                CF.CFRunLoopRemoveSource(self.loop, self.source, self.mode)
            CF.CFMachPortInvalidate(self.tap)
            self.source = self.tap = None
