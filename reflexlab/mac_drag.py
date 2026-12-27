"""One local, user-prepared Finder → TextEdit transfer. No general file access."""

import asyncio
import math
import secrets
import subprocess
import tempfile
from pathlib import Path

from .desktop import LIVE, atomic, host_lock
from .drag import SAMPLES, check_names, expected_text
from .mac_pointer import AX, App, MacInput, attribute as attr, frame, permissions
from .models import Stopped, now
from .pointer import Pointer, Region, SPEEDS, Takeover
from .shopping import need

FINDER = "com.apple.finder"
EDITOR = "com.apple.TextEdit"
HEADER = "Drop list\n"


class WindowNotReady(Takeover):
    """A transient visibility problem. Only recover before pressing."""


def unique(items):
    items = list(items)
    need(len(items) == 1, "Cannot identify a unique transfer window or control.")
    return items[0]


def windows(bundle):
    for app in App.NSRunningApplication.runningApplicationsWithBundleIdentifier_(
        bundle
    ):
        root = AX.AXUIElementCreateApplication(app.processIdentifier())
        yield from attr(root, "Windows") or []


def controls(node):
    queue = [node]
    for element in queue:
        yield element
        if attr(element, "Role") not in ("AXToolbar", "AXTextArea", "AXOutline"):
            queue.extend(attr(element, "Children") or [])
            need(len(queue) <= 256, "Unexpected window layout.")


def hit(point):
    rc, node = AX.AXUIElementCopyElementAtPosition(
        AX.AXUIElementCreateSystemWide(), *point, None
    )
    if rc or node is None:
        raise WindowNotReady("Unable to check the drag path.")
    return node


def raise_window(window):
    rc, pid = AX.AXUIElementGetPid(window, None)
    need(not rc, "Window is no longer available.")
    app = App.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
    need(app and not app.isTerminated(), "Window is no longer available.")
    if attr(window, "Minimized") or attr(window, "Sheets") or app.isHidden():
        raise Takeover("Restore the prepared windows and dismiss any dialogs.")
    # Both activation and AXRaise are requests. Recheck the actual focus and
    # hit targets before posting input, even if both calls report success.
    if not app.isActive():
        app.activateWithOptions_(App.NSApplicationActivateIgnoringOtherApps)
    AX.AXUIElementPerformAction(window, "AXRaise")


def place(window, x, y, width, height):
    for label, kind, pair in (
        ("AXSize", AX.kAXValueCGSizeType, (width, height)),
        ("AXPosition", AX.kAXValueCGPointType, (x, y)),
    ):
        value = AX.AXValueCreate(kind, pair)
        need(
            not AX.AXUIElementSetAttributeValue(window, label, value),
            "Cannot arrange the two sample windows.",
        )


class Transfer:
    """Both windows and the scratch files are created here, never supplied by MCP."""

    def __init__(self, names=SAMPLES):
        check_names(names)
        self.names = tuple(names)
        self.key = secrets.token_hex(4)
        self.root = Path(tempfile.mkdtemp(prefix="RL-", dir="/private/tmp"))
        self.source = self.root / ("RL-Files-" + self.key)
        self.source.mkdir(mode=0o700)
        self.document = self.root / ("RL-List-" + self.key + ".txt")
        self.document.write_text(HEADER)
        self.identities = {}
        for name in self.names:
            f = self.source / name
            f.write_text(name + "\n")
            self.identities[name] = f.stat()

    def intact(self):
        if self.source.is_symlink() or {
            p.name for p in self.source.iterdir() if p.name != ".DS_Store"
        } != set(self.names):
            return False
        for name, old in self.identities.items():
            path = self.source / name
            st = path.lstat()
            if (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size) != (
                old.st_dev,
                old.st_ino,
                old.st_mtime_ns,
                old.st_size,
            ):
                return False
        return True

    async def open(self):
        permissions()
        screen = unique(App.NSScreen.screens())
        visible = screen.visibleFrame()
        width = int(visible.size.width) - 32
        height = min(660, int(visible.size.height) - 60)
        left = int(visible.origin.x) + 16
        top = (
            int(screen.frame().size.height - visible.origin.y - visible.size.height)
            + 30
        )
        split = round(width * 0.53)
        need(width >= 1250 and height >= 450, "Use a wider, single display.")
        for bid, path in ((EDITOR, self.document), (FINDER, self.source)):
            subprocess.run(
                ["/usr/bin/open", "-b", bid, str(path)], check=True, timeout=10
            )
            for _ in range(80):
                await asyncio.sleep(0.1)
                matches = [
                    w
                    for w in windows(bid)
                    if (
                        attr(w, "Document") == path.as_uri()
                        if bid == EDITOR
                        else attr(w, "Title") == path.name
                    )
                ]
                if matches:
                    break
            win = unique(matches)
            if bid == EDITOR:
                self.target = win
                place(win, left + split, top, width - split, height)
            else:
                self.finder = win
                place(win, left, top, split, height)
            raise_window(win)
            await asyncio.sleep(0.3)
        self.area = unique(
            c for c in controls(self.target) if attr(c, "Role") == "AXTextArea"
        )
        self.bounds = frame(self.finder), frame(self.target)
        a, b = self.bounds
        need(
            a[0] + a[2] == b[0] and a[1] == b[1] and a[3] == b[3],
            "Keep both windows side by side.",
        )
        self.region = Region(a[0], a[1], a[2] + b[2], a[3])
        x, y, w, h = frame(self.area)
        self.drop = (x + int(w * 0.46), y + int(h * 0.58))
        self.validate([])
        self.check_drop()
        self.item(self.names[0])

    def content(self):
        need(
            attr(self.target, "Document") == self.document.as_uri()
            and attr(self.area, "Window") == self.target,
            "The drop document changed.",
        )
        return attr(self.area, "Value")

    def expected(self, names):
        return expected_text(HEADER, (self.source / name for name in names))

    def validate(self, names):
        need(
            self.intact() and self.content() == self.expected(names),
            "Unexpected document or file change. Inspect both windows.",
        )
        need(
            attr(self.finder, "Title") == self.source.name
            and (frame(self.finder), frame(self.target)) == self.bounds,
            "The prepared windows changed.",
        )

    def check_drop(self):
        if hit(self.drop) != self.area:
            raise WindowNotReady("The drop area is covered.")

    def item(self, name):
        visible = []
        for node in controls(self.finder):
            role = attr(node, "Role")
            if role == "AXOutline" and frame(node)[2] > self.bounds[0][2] * 0.5:
                rows = attr(node, "Rows") or []
                need(
                    len(rows) <= 12
                    and sum(bool(attr(r, "Selected")) for r in rows) <= 1,
                    "Clear the Finder multi-selection before dragging.",
                )
                visible.extend(c for row in rows for c in controls(row))
            elif role == "AXTextField":
                visible.append(node)
        field = unique(
            c
            for c in visible
            if attr(c, "Role") == "AXTextField"
            and attr(c, "Value") in (name, Path(name).stem)
        )
        x, y, w, h = frame(field)
        point = (x + int(w / 2), y + int(h / 2))
        if hit(point) != field:
            raise WindowNotReady("The selected file is covered.")
        return point


class DragInput(MacInput):
    """Only allow the source and destination windows along the drag path."""

    def __init__(self, pair):
        self.pair = pair
        rc, pid = AX.AXUIElementGetPid(pair.finder, None)
        need(not rc, "Lost the Finder window.")
        rc, editor_pid = AX.AXUIElementGetPid(pair.target, None)
        need(not rc, "Lost the TextEdit window.")
        self.editor = AX.AXUIElementCreateApplication(editor_pid)
        self._bind(pid, Region(*pair.bounds[0]), prepared=pair.finder)
        self.region = pair.region

    def check(self):
        self.check_input()
        pair = self.pair
        if self.pressed and frame(pair.target) != pair.bounds[1]:
            raise Takeover("The destination moved during the drag.")
        if self.focused():
            return
        # TextEdit can take focus as it accepts the last dragged event.
        # Only allow the release, at the exact prepared destination.
        if (
            self.pressed
            and self.last == pair.drop
            and frame(pair.finder) == pair.bounds[0]
            and attr(self.editor, "Frontmost")
            and attr(self.editor, "FocusedWindow") == pair.target
            and hit(pair.drop) == pair.area
            and math.dist(self.position(), pair.drop) <= 2
        ):
            return
        raise Takeover("The prepared Finder window lost focus.")

    def check_path(self, start):
        # Look for overlays before pressing, then check every actual motion event.
        finish = self.pair.drop
        segments = max(1, math.ceil(math.dist(start, finish) / 30))
        for i in range(1, segments):
            self.check()
            self._check_drag(
                tuple(a + (b - a) * i / segments for a, b in zip(start, finish))
            )

    def _check_drag(self, point):
        # At a window edge, AX can return the window itself without AXWindow.
        element = hit(point)
        allowed = (self.pair.finder, self.pair.target)
        if element not in allowed and attr(element, "Window") not in allowed:
            raise WindowNotReady("The drag path is covered.")

    def confirm(self, point):
        if point != self.pair.drop:
            return super().confirm(point)
        self.check()
        if math.dist(self.position(), point) > 2 or hit(point) != self.pair.area:
            raise Takeover("The destination changed.")
        self.check()


class Job:
    def __init__(self, engine, task, pair):
        self.engine = engine
        self.id = task["id"]
        self.pair = pair
        self.speed = task["pointer_speed"]
        self.names = task["plan"]["files"]
        self.device = None

    def current(self):
        task = self.engine._load()
        need(task.get("id") == self.id and task["phase"] in LIVE, "Drag stopped.")
        return task

    def guard(self):
        with self.engine._lock():
            if self.current()["phase"] != "running":
                raise Takeover("Drag paused.")

    async def ready(self):
        while True:
            with self.engine._lock():
                if self.current()["phase"] == "running":
                    return
            await asyncio.sleep(0.08)

    def release_device(self):
        if self.device is not None:
            self.device.close()
            self.device = None

    async def wait_for_source(self, name, previous, stats):
        pair, device = self.pair, self.device
        started = now()
        deadline = started + 1500
        next_raise = started
        last = None
        while now() < deadline:
            self.guard()
            device.check_input()
            pair.validate(previous)
            if any(
                attr(w, "Sheets") or attr(w, "Minimized")
                for w in (pair.finder, pair.target)
            ):
                raise Takeover("Restore the prepared windows and dismiss any dialogs.")
            # Repair one window at a time. The panel may still be hiding, or
            # Finder may be active with a different window in front.
            window = pair.target
            try:
                pair.check_drop()
                window = pair.finder
                if not device.focused():
                    raise WindowNotReady("Waiting for the prepared Finder window.")
                point = pair.item(name)
            except WindowNotReady:
                last = None
                stats["window_waits"] += 1
                if now() >= next_raise:
                    self.guard()
                    device.check_input()
                    raise_window(window)
                    stats["window_raises"] += 1
                    next_raise = now() + 200
            else:
                if last == point:
                    stats["readiness_ms"] += round(now() - started, 3)
                    return point
                last = point
            await asyncio.sleep(0.035)
        raise Takeover("Check focus and uncover the prepared windows before resuming.")

    async def perform(self, index, name):
        pair, previous = self.pair, self.names[:index]
        while True:
            await self.ready()
            if self.device is None:
                self.device = DragInput(pair)
            device = self.device
            mouse = Pointer(device, self.speed, guard=self.guard)
            stats = mouse.stats
            stats.update(window_waits=0, window_raises=0, readiness_ms=0, rechecks=0)

            async def verify():
                pair.validate(previous)
                device.check_path(point)
                pair.check_drop()
                need(pair.item(name) == point, "Source moved during approach.")

            try:
                while True:
                    point = await self.wait_for_source(name, previous, stats)
                    try:
                        await mouse.drag(point, pair.drop, verify=verify)
                        break
                    except WindowNotReady:
                        # A brief cover on approach is recoverable once. A
                        # release on interruption can itself insert a path.
                        if stats["downs"] or stats["rechecks"]:
                            raise
                        stats["rechecks"] += 1
                break
            except Takeover:
                if stats["downs"]:
                    raise Stopped(
                        "Interrupted after pressing. Inspect the drop before retrying."
                    ) from None
                self.release_device()
                with self.engine._lock():
                    task = self.current()
                    if task["phase"] == "running":
                        task.update(
                            phase="paused", paused_at=now(), pause_reason="takeover"
                        )
                        self.engine._save(task)
        # Confirm the result even if another window has since covered it.
        # Visibility and focus are required again before any further input.
        for _ in range(100):
            await asyncio.sleep(0.02)
            value = pair.content()
            if value == pair.expected(self.names[: index + 1]):
                pair.validate(self.names[: index + 1])
                return mouse.stats
            need(value == pair.expected(self.names[:index]), "Unexpected drop content.")
        raise Stopped("TextEdit did not confirm the drop.")

    async def run(self):
        with host_lock(self.engine.root, "job-" + self.id):
            try:
                with self.engine._lock():
                    task = self.current()
                    task["owner"] = self.pair.key
                    self.engine._save(task)
                for i, name in enumerate(self.names):
                    stats = await self.perform(i, name)
                    while True:
                        await self.ready()
                        with self.engine._lock():
                            task = self.current()
                            if task["phase"] != "running":
                                continue
                            self.pair.validate(self.names[: i + 1])
                            end = now()
                            task["steps"].append(
                                dict(
                                    action="drag",
                                    label=name,
                                    via="ax",
                                    native=stats,
                                    elapsed_ms=round(end - task["stage_begin"], 3),
                                )
                            )
                            task["stage_begin"] = end
                            if i + 1 == len(self.names):
                                self.engine._end(task, "done")
                            else:
                                self.engine._save(task)
                            break
            except Exception as e:
                reason = (
                    str(e)
                    if isinstance(e, Stopped)
                    else "Check the prepared windows and macOS permissions."
                )
                with self.engine._lock():
                    task = self.engine._load()
                    if task.get("id") == self.id and task["phase"] in LIVE:
                        self.engine._end(task, "failed", reason)
            finally:
                self.release_device()


async def serve(engine, pair, speed, seconds=300):
    path = engine.root / "drag-ready.json"
    with host_lock(engine.root, "drag-ready"):
        with engine._lock():
            atomic(path, dict(id=pair.key, speed=speed, files=pair.names))
        try:
            until = now() + seconds * 1000
            while now() < until:
                with engine._lock():
                    task = engine._load()
                    if task.get("drag_session") == pair.key:
                        if task["phase"] in LIVE:
                            break
                        return
                    if not path.exists():
                        return
                if not attr(pair.finder, "Title") or not attr(pair.target, "Title"):
                    return
                await asyncio.sleep(0.025)
            else:
                return
        finally:
            with engine._lock():
                path.unlink(missing_ok=True)
        await Job(engine, task, pair).run()


async def prepare(engine, args):
    if not args or args[0] not in SPEEDS:
        return 2
    try:
        permissions()
        with host_lock(engine.root, "drag-setup"):
            need(
                engine.request("status")["phase"] not in LIVE,
                "Stop the current task first.",
            )
            pair = Transfer(args[1:] or SAMPLES)
            await pair.open()
            await serve(engine, pair, args[0])
        return 0
    except (Stopped, OSError, ValueError):
        return 1
