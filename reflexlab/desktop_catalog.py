"""One isolated Chrome window per catalog task. No debugging port or personal profile."""

from __future__ import annotations

import asyncio
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit

from .catalog import on_origin, run
from .catalog_commands import CATALOGS, as_goal
from .catalog_locator import Vision
from .catalog_pointer import NativeCatalog, Verification
from .pointer import SPEEDS, Takeover
from .desktop import LIVE, host_lock
from .models import Stopped, now
from .shopping import ACTIONS, need


class CatalogJob:
    """Publish only verified steps to the same record as the extension and MCP."""

    def __init__(self, engine, task_id, page):
        self.engine = engine
        self.task_id = task_id
        self.page = page
        self.owner = secrets.token_hex(8)
        self.native = None

    def current(self, *, claim=False):
        # Caller holds the same control lock used by pause, resume and stop.
        task = self.engine._load()
        need(
            task.get("id") == self.task_id
            and task.get("engine") == "catalog"
            and task["phase"] in LIVE
            and task.get("owner") == (None if claim else self.owner),
            "This catalog job is no longer active.",
        )
        return task

    def claim(self, pointer_speed=None):
        with self.engine._lock():
            task = self.current(claim=True)
            self.site = task["plan"]["site"]
            self.goal = as_goal(task["plan"])
            requested = task.get("pointer_speed")
            if requested and pointer_speed and requested != pointer_speed:
                self.engine._end(
                    task,
                    "failed",
                    "The prepared pointer speed does not match this task.",
                )
                raise Stopped("The prepared pointer speed does not match this task.")
            speed = requested or pointer_speed
            if speed:
                need(speed in SPEEDS, "Invalid native pointer speed.")
                task["pointer_speed"] = speed
                self.native = NativeCatalog(self, speed)
            task["owner"] = self.owner
            self.engine._save(task)
            return task["prepared"]

    def require_running(self):
        with self.engine._lock():
            if self.current()["phase"] != "running":
                raise Takeover("Task paused.")
        need(
            not self.page.is_closed() and len(self.page.context.pages) == 1,
            "Unexpected task window.",
        )
        need(on_origin(self.page.url, self.goal.origin), "Left the selected catalog.")

    def hold(self, exc):
        self.native.close()
        with self.engine._lock():
            t = self.current()
            if t["phase"] == "running":
                stamp = now()
                reason = "verification" if isinstance(exc, Verification) else "takeover"
                t.update(phase="paused", pause_reason=reason, paused_at=stamp)
                t["events"].append(
                    dict(action="pause", reason=reason, at_ms=stamp - t["begin"])
                )
                self.engine._save(t)

    async def checkpoint(self):
        while True:
            with self.engine._lock():
                active = self.current()["phase"] == "running"
            need(not self.page.is_closed(), "The catalog tab closed.")
            need(len(self.page.context.pages) == 1, "Unexpected additional tab.")
            if active:
                if self.page.url == "about:blank":
                    return
                if self.native:
                    try:
                        await self.native.inspect()
                    except Takeover as exc:
                        self.hold(exc)
                        continue
                need(
                    on_origin(self.page.url, self.goal.origin),
                    "Left the selected catalog.",
                )
                return
            if self.native:
                self.native.close()
            await asyncio.sleep(0.08)

    async def verified(self, kind, url, lookup):
        while True:
            await self.checkpoint()
            with self.engine._lock():
                t = self.current()
                if t["phase"] == "paused":
                    continue
                i = len(t["steps"])
                need(
                    i < 3
                    and kind == ("search", "filter", "detail")[i]
                    and self.page.url == url
                    and on_origin(url, self.goal.origin)
                    and lookup["via"] in ("dom", "ax", "vision"),
                    "Unexpected catalog receipt.",
                )
                end = now()
                step = dict(
                    action=ACTIONS[i],
                    label=(self.goal.query, self.goal.facet, self.goal.heading)[i],
                    via=lookup["via"],
                    lookup=lookup,
                    elapsed_ms=round(end - t["stage_begin"], 3),
                )
                if kind == "detail":
                    # Keep query strings and fragments out of the local receipt.
                    step["url"] = self.goal.origin + urlsplit(url).path
                t["steps"].append(step)
                if len(t["steps"]) == 3:
                    self.engine._end(t, "done")
                else:
                    t["stage_begin"] = end
                    self.engine._save(t)
                return

    def fail(self, reason, lookup=None):
        with self.engine._lock():
            try:
                t = self.current()
            except Stopped:
                return  # A cancellation or newer task wins even if navigation just finished.
            t["failed_step"] = {
                "action": ACTIONS[len(t["steps"])],
                "elapsed_ms": round(t.get("paused_at", now()) - t["stage_begin"], 3),
            }
            if lookup:
                t["failed_step"]["lookup"] = lookup
            self.engine._end(t, "failed", reason)


async def open_start(page, site, *, guard=None):
    start = CATALOGS[site][1]
    result = await page.goto(start, wait_until="domcontentloaded", timeout=45000)
    if guard:
        await guard()
    need(
        result and result.ok and page.url.rstrip("/") == start.rstrip("/"),
        "The public catalog start page was unavailable.",
    )


async def execute(job, site, vision, *, adaptive=False):
    await job.checkpoint()
    if site is None:
        if job.native:
            await open_start(job.page, job.site, guard=job.checkpoint)
        else:
            await open_start(job.page, job.site)
    need(
        job.page.url.rstrip("/") == job.goal.start.rstrip("/"),
        "The prepared page changed.",
    )
    result = await run(
        job.page, job.goal, vision, limit=None, control=job, adaptive=adaptive
    )
    if not result["ok"]:
        job.fail(result["error"], result["lookups"][-1] if result["lookups"] else None)


async def operate(
    engine,
    page,
    task_id,
    vision,
    *,
    prepared_site=None,
    adaptive=False,
    pointer_speed=None,
):
    """One worker claims a single ID. Detect stop even during a pending page load."""
    need(re.fullmatch("[0-9a-f]{16}", task_id), "Invalid task ID.")
    key = "job-" + task_id
    job = CatalogJob(engine, task_id, page)
    with host_lock(engine.root, key):
        try:
            prepared = job.claim(pointer_speed)
            need(
                not (adaptive and job.native),
                "Prepare a standard or native window for native input.",
            )
            need(prepared == (prepared_site is not None), "Unexpected catalog session.")
            if prepared:
                need(CATALOGS[prepared_site][1] == job.goal.start, "Wrong catalog.")
            work = asyncio.create_task(
                execute(job, prepared_site, vision, adaptive=adaptive)
            )
            try:
                while not work.done():
                    if (await asyncio.wait([work], timeout=0.10))[0]:
                        break
                    with engine._lock():
                        job.current()
                await work
            finally:
                if not work.done():
                    work.cancel()
                    await asyncio.gather(work, return_exceptions=True)
        except Stopped as e:
            job.fail(str(e))
        except Exception:
            job.fail("Unable to verify the catalog page. Check the test window.")
        finally:
            if job.native:
                job.native.close()
            (engine.root / (key + ".lock")).unlink(missing_ok=True)


async def serve_prepared(
    engine, page, site, vision, *, seconds=300, adaptive=False, pointer_speed=None
):
    """Offer an already visible catalog landing page for the next matching instruction."""
    start = CATALOGS[site][1]
    deadline = now() + seconds * 1000
    with ExitStack() as locks:
        # Publish both readiness and the local opt-in atomically to the client.
        with engine._lock():
            locks.enter_context(host_lock(engine.root, "ready-" + site))
            if pointer_speed is not None:
                need(
                    pointer_speed in SPEEDS and not adaptive,
                    "Invalid native window mode.",
                )
                locks.enter_context(
                    host_lock(engine.root, "pointer-" + site + "-" + pointer_speed)
                )
        while not page.is_closed() and now() < deadline:
            with engine._lock():
                t = engine._load()
                if (
                    t["phase"] in LIVE
                    and t.get("prepared")
                    and not t.get("owner")
                    and t["plan"]["site"] == site
                ):
                    break
            if page.url.rstrip("/") != start.rstrip("/"):
                return
            await asyncio.sleep(0.025)
        else:
            return
    await operate(
        engine,
        page,
        t["id"],
        vision,
        prepared_site=site,
        adaptive=adaptive,
        pointer_speed=pointer_speed,
    )


@asynccontextmanager
async def catalog_window(browser_path):
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            executable_path=str(browser_path),
            args=["--disable-sync", "--window-position=5,28", "--window-size=1480,905"],
        )
        try:
            page = await browser.new_page(
                locale="en-US",
                viewport={"width": 1390, "height": 776},
                accept_downloads=False,
                service_workers="block",
            )
            yield page
        finally:
            await browser.close()


async def session(engine, resources, browser, args):
    if not browser or len(args) not in (2, 3):
        return 2
    mode, name = args[:2]
    speed = args[2] if len(args) == 3 else None
    if (mode == "--prepare-native" and speed not in SPEEDS) or (
        mode != "--prepare-native" and speed is not None
    ):
        return 2
    prepare = mode in ("--prepare", "--prepare-adaptive", "--prepare-native")
    if not (
        (prepare and name in CATALOGS)
        or (mode == "--task" and re.fullmatch("[a-f0-9]{16}", name))
    ):
        return 2
    vision = Vision(Path(resources).parent / "MacOS/ReflexLabVision")
    async with catalog_window(browser) as page:
        if prepare:
            await open_start(page, name)
            await serve_prepared(
                engine,
                page,
                name,
                vision,
                adaptive=mode == "--prepare-adaptive",
                pointer_speed=speed,
            )
        else:
            await operate(engine, page, name, vision)
        # Return control to the user without closing a successfully opened detail page.
        if not page.is_closed() and page.url != "about:blank":
            await page.wait_for_event("close", timeout=0)
    return 0
