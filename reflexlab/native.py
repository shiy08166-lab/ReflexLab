"""macOS only. The only permissible targets are the fixture's six buttons."""

import asyncio
import os
import time
from dataclasses import dataclass

import AppKit as A
import ApplicationServices as AX
import objc
from freefall.act.executor import Executor
from freefall.act.quartz import QuartzBackend
from freefall.clock import SessionClock
from freefall.commands import Command
from freefall.types import DisplayGeometry, Frame

from .models import Stopped, now


@dataclass(frozen=True)
class Bounds:
    left: int
    top: int
    width: int
    height: int

    def absolute(self, x: float, y: float) -> tuple[float, float]:
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError("Refusing click outside the permitted fixture")
        return self.left + x, self.top + y


class NativeFixture:
    def assert_foreground(self):
        if self._closed:
            raise Stopped("Stopped by user")
        front = self.workspace.frontmostApplication()
        if front is None or int(front.processIdentifier()) != os.getpid():
            raise Stopped(
                "Fixture no longer foreground; input cancelled (safety guard)."
            )

    def ensure_bounds(self) -> Bounds:
        self.assert_foreground()
        bounds = self.bounds()
        if bounds != self._bounds:
            raise Stopped(
                "Fixture bounds changed; aborting to avoid stale coordinates."
            )
        return bounds


class Guard(QuartzBackend):
    def post(self, e):
        self.ui.ensure_bounds()
        if (
            e.kind not in ("mouse_move", "mouse_down", "mouse_up")
            or (e.x, e.y) != self.target
        ):
            raise Stopped("Freefall event outside selected button")
        if not self.ui.window.isKeyWindow():
            raise Stopped("Lost key window")
        super().post(e)


class Bench(NativeFixture):
    hybrid = False

    def click(self, x, y, timeout_ms=1000):

        self.pump()
        b = self.ensure_bounds()
        b.absolute(x, y)
        self.backend.target = b.absolute(int(x) + 0.5, int(y) + 0.5)
        frame = Frame(
            b"",
            b.width,
            b.height,
            0,
            display=DisplayGeometry(0, b.left, b.top, b.width, b.height, 1),
        )
        self.ack = None
        r = self.loop.run_until_complete(
            self.executor.execute(
                Command("click", dict(x=int(x), y=int(y)), "click"), frame
            )
        )
        if r.error:
            raise Stopped(r.error)
        end = now() + timeout_ms
        while self.ack is None and now() < end:
            self.pump()
            self.assert_foreground()
            if self.ack is None:
                time.sleep(0.001)
        return self.ack


class RLTarget(A.NSObject):
    def picked_(self, sender):
        self.fixture.ack = (int(sender.tag()), now())


class AXFixture(Bench):
    hybrid = True

    def __init__(self):
        if len(A.NSScreen.screens()) != 1:
            raise Stopped("Use a single display")
        if not AX.AXIsProcessTrusted():
            raise PermissionError("Accessibility required")
        self._closed = False
        self.workspace = A.NSWorkspace.sharedWorkspace()
        self.app = A.NSApplication.sharedApplication()
        self.app.setActivationPolicy_(A.NSApplicationActivationPolicyRegular)
        self.app.finishLaunching()
        self.h = A.NSScreen.screens()[0].frame().size.height
        self.window = A.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((40, self.h - 720), (576, 660)),
            A.NSWindowStyleMaskTitled | A.NSWindowStyleMaskClosable,
            A.NSBackingStoreBuffered,
            False,
        )
        self.window.setReleasedWhenClosed_(False)
        self.window.setTitle_("ReflexLab AX — Esc to stop")
        self.view = self.window.contentView()
        self.title = A.NSTextField.wrappingLabelWithString_("Preparing")
        self.title.setFrame_(((22, 575), (532, 64)))
        self.view.addSubview_(self.title)
        self.receiver = RLTarget.alloc().init()
        self.receiver.fixture = self
        self.buttons = []
        for i in range(6):
            row, col = divmod(i, 2)
            b = A.NSButton.buttonWithTitle_target_action_(
                "...", self.receiver, "picked:"
            )
            b.setBezelStyle_(A.NSBezelStyleRegularSquare)
            b.setFrame_(((22 + col * 268, 660 - 96 - row * 130 - 97), (250, 97)))
            b.setTag_(i + 1)
            self.view.addSubview_(b)
            self.buttons.append(b)
        self.window.makeKeyAndOrderFront_(None)
        self.app.activateIgnoringOtherApps_(True)
        self.loop = asyncio.new_event_loop()
        self.backend = Guard()
        self.backend.ui = self
        self.executor = Executor(self.backend, SessionClock(), live=True)
        for _ in range(25):
            self.pump()
            time.sleep(0.01)
        self.assert_foreground()
        self._bounds = self.bounds()
        if self._bounds.top < 0:
            raise Stopped("Display is too small")
        self.readings = []

    def pump(self):
        if self._closed:
            raise Stopped("Closed")
        with objc.autorelease_pool():
            while True:
                e = self.app.nextEventMatchingMask_untilDate_inMode_dequeue_(
                    A.NSEventMaskAny,
                    A.NSDate.distantPast(),
                    A.NSDefaultRunLoopMode,
                    True,
                )
                if e is None:
                    break
                if e.type() == A.NSEventTypeKeyDown and e.keyCode() == 53:
                    raise Stopped("Escape")
                self.app.sendEvent_(e)
            self.app.updateWindows()
        if not self.window.isVisible():
            raise Stopped("Closed")

    def bounds(self):
        r = self.window.convertRectToScreen_(self.view.bounds())
        return Bounds(
            round(r.origin.x),
            round(self.h - r.origin.y - r.size.height),
            round(r.size.width),
            round(r.size.height),
        )

    def set_status(self, value):
        self.window.setTitle_("ReflexLab AX — " + value + " · Esc to stop")

    def show_choices(self, candidates, display_label):
        self.ensure_bounds()
        start = now()
        self.title.setStringValue_(display_label)
        for i, b in enumerate(self.buttons):
            b.setHidden_(i >= len(candidates))
            if i < len(candidates):
                b.setTitle_(candidates[i].label)
        self.window.displayIfNeeded()
        self.pump()
        return start

    def read_ax(self):
        t = now()
        b = self.ensure_bounds()

        def walk(node):
            if not hasattr(node, "accessibilityRole"):
                return
            if node.accessibilityRole() == "AXButton":
                if node.isAccessibilityEnabled():
                    r = node.accessibilityFrame()
                    yield dict(
                        label=str(node.accessibilityTitle()),
                        x=r.origin.x - b.left,
                        y=self.h - r.origin.y - r.size.height - b.top,
                        w=r.size.width,
                        h=r.size.height,
                    )
                return
            for child in node.accessibilityChildren() or []:
                yield from walk(child)

        rows = sorted(
            (
                r
                for r in walk(self.window)
                if 0 <= r["x"] < r["x"] + r["w"] <= b.width
                and 0 <= r["y"] < r["y"] + r["h"] <= b.height
            ),
            key=lambda x: (x["y"], x["x"]),
        )
        self.readings.append(dict(nodes=rows, ms=now() - t))
        return rows

    def click_choice(self, choice):
        self.pump()
        rows = self.read_ax()
        if rows != self.seen:
            raise Stopped("AX tree changed")
        row = self.targets[choice]
        out = self.click(row["x"] + row["w"] / 2, row["y"] + row["h"] / 2)
        return ("C" + str(out[0]), out[1]) if out else (None, None)

    def close(self):
        self._closed = True
        self.window.orderOut_(None)
        self.receiver.fixture = None
