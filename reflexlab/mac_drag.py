"""One local, user-prepared Finder → TextEdit transfer. No general file access."""

import asyncio
import math
import secrets
import select
import subprocess
import tempfile
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path

from .desktop import LIVE, atomic, host_lock
from .drag import DRAG_SPEEDS, SAMPLES, check_names, expected_text
from .mac_pointer import (
    AX,
    CF,
    Q,
    App,
    MacInput,
    attribute as attr,
    frame,
    permissions,
    read_pair,
)
from .models import Stopped, now
from .pointer import Pointer, Region, Takeover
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
    if not attr(AX.AXUIElementCreateApplication(pid), "Frontmost"):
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

    async def open(self, *, rapid=False):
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
        # Keep the rapid endpoint below the short sample list, inside the
        # text area and away from its edge. Require the same AX hit test.
        self.drop = (
            (x + min(32, w // 2), y + min(148, h // 2))
            if rapid
            else (x + int(w * 0.46), y + int(h * 0.58))
        )
        self.validate([])
        self.check_drop()
        self.prepared_fields = self.fields() if rapid else None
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

    def fields(self):
        visible, lists = [], []
        for node in controls(self.finder):
            role = attr(node, "Role")
            if role == "AXOutline" and frame(node)[2] > self.bounds[0][2] * 0.5:
                rows = tuple(attr(node, "Rows") or ())
                need(len(rows) <= 12, "Unexpected Finder list size.")
                lists.append((node, rows))
                visible.extend(c for row in rows for c in controls(row))
            elif role == "AXTextField":
                visible.append(node)
        return [c for c in visible if attr(c, "Role") == "AXTextField"], lists

    def item(self, name):
        # Only cache handles from this disposable workspace. Re-read the row
        # set, selection, label, ownership, geometry and hit before each press.
        fields, lists = self.prepared_fields or self.fields()
        for node, rows in lists:
            need(tuple(attr(node, "Rows") or ()) == rows, "The Finder list changed.")
            need(
                sum(bool(attr(r, "Selected")) for r in rows) <= 1,
                "Clear the Finder multi-selection before dragging.",
            )
        field = unique(c for c in fields if attr(c, "Value") in (name, Path(name).stem))
        need(
            attr(field, "Role") == "AXTextField"
            and attr(field, "Window") == self.finder,
            "The prepared file changed.",
        )
        x, y, w, h = frame(field)
        point = (x + int(w / 2), y + int(h / 2))
        if hit(point) != field:
            raise WindowNotReady("The selected file is covered.")
        return point


class DragInput(MacInput):
    """Only allow the source and destination windows along the drag path."""

    def __init__(self, pair, *, standby=False):
        self.pair = pair
        rc, pid = AX.AXUIElementGetPid(pair.finder, None)
        need(not rc, "Lost the Finder window.")
        rc, editor_pid = AX.AXUIElementGetPid(pair.target, None)
        need(not rc, "Lost the TextEdit window.")
        self.editor = AX.AXUIElementCreateApplication(editor_pid)
        self.standby = standby
        self.grouped = standby
        self.previous_move = None
        self.position_rechecks = 0
        self.parking = False
        self._bind(pid, Region(*pair.bounds[0]), prepared=pair.finder, standby=standby)
        self.region = pair.region

    def focused(self):
        if not self.grouped:
            return super().focused()
        front, window = read_pair(self.root, ("AXFrontmost", "AXFocusedWindow"))
        return (
            front == 1
            and window == self.window
            and frame(self.window, grouped=True) == self.bounds
        )

    def park(self):
        """Prepare the listen-only tap before publishing the one-use grant."""
        need(self.standby and self.tap is None, "Expected an unused monitor.")
        self.parking = True
        try:
            self._listen(park=True)
            # A deliberate disable queues a notification. Consume it here,
            # before the workspace can accept a task. Never flush at arm time.
            CF.CFRunLoopRunInMode(self.mode, 0.04, True)
            if self.parking or Q.CGEventTapIsEnabled(self.tap):
                self.close()  # No acknowledgement. Create a fresh tap on arm.
        finally:
            self.parking = False

    def _observe(self, proxy, kind, event, context):
        if (
            self.parking
            and self.standby
            and kind == Q.kCGEventTapDisabledByUserInput
            and not Q.CGEventTapIsEnabled(self.tap)
        ):
            self.parking = False
            return event
        return super()._observe(proxy, kind, event, context)

    def arm(self):
        need(self.standby, "Prepare a new drag workspace.")
        self.standby = False
        if self.tap is None:
            self._listen()
        else:
            need(not Q.CGEventTapIsEnabled(self.tap), "Unexpected active monitor.")
            Q.CGEventTapEnable(self.tap, True)
        self.check_input()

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
        raise Takeover("The prepared Finder window lost focus.", cause="focus")

    def check_path(self, start):
        self.check()
        DragInput.scan_path(self, start)
        self.check()

    def scan_path(self, start):
        # Read-only. Never pump the input tap or post events on the AX worker.
        finish = self.pair.drop
        segments = max(1, math.ceil(math.dist(start, finish) / 30))
        for i in range(1, segments):
            self._check_drag(
                tuple(a + (b - a) * i / segments for a, b in zip(start, finish))
            )

    def _check_drag(self, point):
        # At a window edge, AX can return the window itself without AXWindow.
        element = hit(point)
        allowed = (self.pair.finder, self.pair.target)
        if element not in allowed and attr(element, "Window") not in allowed:
            raise WindowNotReady("The drag path is covered.")

    def emit(self, kind, point):
        previous = self.last
        super().emit(kind, point)
        self.previous_move = previous if kind == "move" else None

    def at_target(self, point):
        # Only a Rapid approach can have an outstanding penultimate move.
        # Never correct the cursor, wait for user input to pass, or relax the
        # final tolerance. A second read still requires a live tap and focus.
        if not self.grouped or self.pressed:
            return super().at_target(point)
        actual = self.position()
        if math.dist(actual, point) <= 2:
            return True
        previous, self.previous_move = self.previous_move, None
        if not (
            self.last == point
            and previous is not None
            and math.dist(actual, previous) <= 2
        ):
            return False
        self.check()
        self.position_rechecks += 1
        return super().at_target(point)

    def confirm(self, point):
        if point != self.pair.drop:
            return super().confirm(point)
        self.check()
        if math.dist(self.position(), point) > 2 or hit(point) != self.pair.area:
            raise Takeover("The destination changed.")
        self.check()


@contextmanager
def active_gesture(rapid):
    """Mark only a submitted interactive gesture as user-initiated."""
    if not rapid or App is None:
        yield
        return
    process = App.NSProcessInfo.processInfo()
    token = process.beginActivityWithOptions_reason_(
        App.NSActivityUserInitiatedAllowingIdleSystemSleep,
        "Verify and drag a prepared Finder sample",
    )
    try:
        yield
    finally:
        process.endActivity_(token)


class RapidDrag(Pointer):
    """Opt-in, short gestures only for the prepared Finder and TextEdit pair."""

    supported_speeds = ("rapid",)
    press_delay = 0.001
    release_delay = 0.008

    async def _move(self, target, held):
        b = self.backend
        b.region.check(target)
        self.check()
        start = b.region.clamp(b.position())
        length = math.dist(start, target)
        started = now()
        # Take a small first step inside Finder to start the native drag.
        # Bound spacing even on larger displays. Never skip a guarded point
        # if an accessibility call or the event loop takes longer than usual.
        lead = min(0.25, 14 / max(1, length)) if held else 0
        inset = min(0.25, 16 / max(1, length)) if held else 0
        count = max(3, math.ceil(length / (135 if held else 210)))
        for i in range(0 if held else 1, count + 1):
            if i:
                remaining = started + (4 + (i - 1) * 1.75 if held else i - 1) - now()
                if remaining > 0:
                    await asyncio.sleep(remaining / 1000)
            self.check()
            f = lead + (1 - lead - inset) * i / count
            point = (
                target
                if i == count and not held
                else tuple(a + (z - a) * f for a, z in zip(start, target))
            )
            b.emit("drag" if held else "move", b.region.check(point))
            if held and i == 0:
                self.stats["drag_start_ms"] = round(now() - self.pressed_at, 3)
            if not held and i == 1:
                self.stats["first_move_ms"] = round(now() - started, 3)
            self.stats["moves"] += 1
        if held:
            # The previous waypoint is at most 16 pt from the 32 pt inset
            # target. Give TextEdit a drag update inside its content before up.
            await asyncio.sleep(0.004)
            self.check()
            b.emit("drag", target)
            self.stats["moves"] += 1
        part = "carry" if held else "approach"
        elapsed = now() - started
        for key, value in (
            (part + "_ms", elapsed),
            (part + "_pt", length),
            ("movement_ms", elapsed),
        ):
            self.stats[key] = round(self.stats.get(key, 0) + value, 3)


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

    def first_read(self, name, previous):
        self.pair.validate(previous)
        try:
            if self.device.focused():
                self.pair.check_drop()
                return self.pair.item(name)
        except WindowNotReady:
            pass  # The synchronous check below handles focus and obstructions.
        return None

    async def wait_for_source(self, name, previous, stats):
        pair, device = self.pair, self.device
        started = now()
        deadline = started + 1500
        next_raise = {}
        last = None
        if self.speed == "rapid" and device.standby:
            # Overlap the first read-only AX sample with listener setup.
            # All input, including focus requests, stays on the main thread.
            self.guard()
            sample = asyncio.get_running_loop().run_in_executor(
                None, self.first_read, name, previous
            )
            try:
                arm_start = now()
                device.arm()
                stats["arm_ms"] = round(now() - arm_start, 3)
            finally:
                last = await sample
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
                if self.speed == "rapid" and not device.focused():
                    window = pair.finder
                    raise WindowNotReady("Waiting for the prepared Finder window.")
                pair.check_drop()
                window = pair.finder
                if not device.focused():
                    raise WindowNotReady("Waiting for the prepared Finder window.")
                point = pair.item(name)
            except WindowNotReady:
                last = None
                stats["window_waits"] += 1
                source = window == pair.finder
                initial = (
                    started + 24 if not source and self.speed == "rapid" else started
                )
                if now() >= next_raise.get(source, initial):
                    self.guard()
                    device.check_input()
                    raise_window(window)
                    stats["window_raises"] += 1
                    next_raise[source] = now() + 200
            else:
                if last == point:
                    stats["readiness_ms"] += round(now() - started, 3)
                    return point
                last = point
            await asyncio.sleep(0.001 if self.speed == "rapid" else 0.035)
        raise Takeover("Check focus and uncover the prepared windows before resuming.")

    async def drag_file(self, name, previous, mouse):
        pair, device, stats = self.pair, self.device, mouse.stats
        point = await self.wait_for_source(name, previous, stats)
        route = None
        if self.speed == "rapid":
            # Check the route while approaching. Only the main thread posts
            # input. Every move checks the foreground and the takeover guard.
            route = asyncio.get_running_loop().run_in_executor(
                None, device.scan_path, point
            )

        async def verify():
            start = now()
            if route is None:
                device.check_path(point)
            else:
                await route
                device.check()
            # Recheck after joining. The document may change during the scan.
            pair.validate(previous)
            pair.check_drop()
            need(pair.item(name) == point, "Source moved during approach.")
            stats["verify_ms"] = round(now() - start, 3)

        try:
            await mouse.drag(point, pair.drop, verify=verify)
        finally:
            if route is not None:
                await asyncio.gather(route, return_exceptions=True)

    async def perform(self, index, name):
        pair, previous = self.pair, self.names[:index]
        entered = now()
        while True:
            await self.ready()
            if self.device is None:
                self.device = DragInput(pair)
            pointer = RapidDrag if self.speed == "rapid" else Pointer
            mouse = pointer(self.device, self.speed, guard=self.guard)
            stats = mouse.stats
            stats.update(window_waits=0, window_raises=0, readiness_ms=0, rechecks=0)
            stats["binding_ms"] = round(now() - entered, 3)
            try:
                with active_gesture(self.speed == "rapid"):
                    try:
                        await self.drag_file(name, previous, mouse)
                    except WindowNotReady:
                        # Retry a covered approach once, never a possible drop.
                        if stats["downs"]:
                            raise
                        stats["rechecks"] += 1
                        await self.drag_file(name, previous, mouse)
                if self.speed == "rapid":
                    stats["position_rechecks"] = self.device.position_rechecks
                    self.device.position_rechecks = 0
                break
            except Takeover as exc:
                if stats["downs"]:
                    raise Stopped(
                        "Interrupted after pressing. Inspect the drop before retrying."
                    ) from None
                self.release_device()
                with self.engine._lock():
                    task = self.current()
                    if task["phase"] == "running":
                        task.update(
                            phase="paused",
                            paused_at=now(),
                            pause_reason="takeover",
                            takeover_cause=exc.cause,
                        )
                        self.engine._save(task)
        # Confirm the result even if another window has since covered it.
        # Visibility and focus are required again before any further input.
        released = now()
        while now() - released < 2000:
            await asyncio.sleep(0.002 if self.speed == "rapid" else 0.02)
            value = pair.content()
            if value == pair.expected(self.names[: index + 1]):
                pair.validate(self.names[: index + 1])
                stats["confirmation_ms"] = round(now() - released, 3)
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


@contextmanager
def watch_grant(path, speed):
    """Wake when Desktop consumes the single-use grant, with a polling fallback."""
    if speed != "rapid" or not hasattr(select, "kqueue"):
        yield None
        return
    with ExitStack() as stack:
        try:
            grant = stack.enter_context(path.open("rb"))
            queue = select.kqueue()
            stack.callback(queue.close)
            event = select.kevent(
                grant.fileno(),
                filter=select.KQ_FILTER_VNODE,
                flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                fflags=select.KQ_NOTE_DELETE | select.KQ_NOTE_RENAME,
            )
            queue.control([event], 0, 0)
        except OSError:
            # Registration is optional. The task record is authoritative
            # even when the request arrived before the watcher was armed.
            queue = None
        yield queue


async def serve(engine, pair, speed, seconds=300, *, standby=None):
    path = engine.root / "drag-ready.json"
    with host_lock(engine.root, "drag-ready"):
        with engine._lock():
            atomic(path, dict(id=pair.key, speed=speed, files=pair.names))
        try:
            with watch_grant(path, speed) as queue:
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
                    if queue is None:
                        await asyncio.sleep(0.025)
                    else:
                        await asyncio.to_thread(queue.control, None, 1, 0.1)
                else:
                    return
        finally:
            with engine._lock():
                path.unlink(missing_ok=True)
        job = Job(engine, task, pair)
        job.device = standby
        await job.run()


async def prepare(engine, args):
    if not args or args[0] not in DRAG_SPEEDS:
        return 2
    try:
        permissions()
        with host_lock(engine.root, "drag-setup"):
            need(
                engine.request("status")["phase"] not in LIVE,
                "Stop the current task first.",
            )
            pair = Transfer(args[1:] or SAMPLES)
            await pair.open(rapid=args[0] == "rapid")
            if args[0] == "rapid":
                with closing(DragInput(pair, standby=True)) as device:
                    device.park()
                    await serve(engine, pair, args[0], standby=device)
            else:
                await serve(engine, pair, args[0])
        return 0
    except (Stopped, OSError, ValueError):
        return 1
