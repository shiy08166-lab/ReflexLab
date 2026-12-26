"""Opt-in catalog experiment. Start from a public HTTPS page with a visible GET search form."""

from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import parse_qsl, unquote, urlsplit

from .catalog_locator import Locator, Vision, normalize
from .catalog_readiness import Readiness
from .metrics import describe
from .models import Stopped, now


@dataclass(frozen=True)
class Goal:
    start: str
    query: str
    facet: str
    title: str
    group: str = ""
    heading: str = ""

    @property
    def origin(self):
        u = urlsplit(self.start)
        if (
            u.scheme != "https"
            or not u.hostname
            or u.netloc != u.hostname
            or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", u.netloc)
            or u.hostname.endswith((".local", ".localhost", ".internal"))
            or u.fragment
            or u.query
            or "\\" in self.start
        ):
            raise Stopped("Use a public HTTPS catalog URL without parameters.")
        return "https://" + u.netloc

    def validate(self):
        for text in [self.query, self.facet, self.title, self.heading or self.title] + (
            [self.group] if self.group else []
        ):
            if (
                not text.strip()
                or len(text) > 180
                or any(c in text for c in ("\n", "\r", "@", "//"))
            ):
                raise Stopped("Provide short, public catalog labels.")
        return self.origin


def on_origin(url, origin):
    u = urlsplit(url)
    return u.scheme == "https" and "https://" + u.netloc == origin


def query_seen(url, query, *, displayed=False):
    """A suffix wildcard also needs the original text in a visible search field."""
    u = urlsplit(url)
    needle = normalize(query)
    values = {normalize(v) for _, v in parse_qsl(u.query)}
    if needle in values or needle in {normalize(unquote(v)) for v in u.path.split("/")}:
        return True
    return displayed and "*" not in needle and needle + "*" in values


async def search_ready(page, query, *, readiness=None, target=None):
    url = page.url
    if not query_seen(url, query, displayed=True):
        return False
    state = await page.evaluate(
        "() => document.body?.getClientRects().length && document.readyState"
    )
    if not state:
        return False
    if state == "loading" and not (
        readiness and target and await readiness.actionable(*target)
    ):
        return False
    echoed = query_seen(url, query) or await page.evaluate(
        """query => Array.from(document.querySelectorAll(
          'input[type="search"],input[type="text"],input:not([type])'
        )).some(e => e.form?.method === 'get' && e.getClientRects().length &&
          getComputedStyle(e).visibility === 'visible' && e.value === query)""",
        query,
    )
    if not echoed or page.url != url:
        return False
    if state == "loading":
        readiness.stats["early"] = True
    return True


def same_product(url, expected):
    left, right = urlsplit(url), urlsplit(expected)
    return (
        left[:2] == right[:2]
        and left.path.rstrip("/") == right.path.rstrip("/")
        and set(parse_qsl(right.query)).issubset(parse_qsl(left.query))
    )


async def confirmed(
    page, origin, predicate, timeout_ms=38000, *, readiness=None, native=None
):
    from playwright.async_api import Error

    deadline = now() + timeout_ms
    while now() < deadline:
        url = page.url
        try:
            if native:
                deadline += await native.wait_safe()
            if not on_origin(page.url, origin):
                raise Stopped("Left the selected store.")
            if await predicate():
                return
        except Error:
            if page.is_closed():
                raise Stopped("The task tab closed.") from None
        if readiness:
            await readiness.wait(url, 65)
        else:
            await asyncio.sleep(0.065)
    raise Stopped("The page did not confirm the requested step.")


async def run(page, goal, vision=None, limit=120, *, control=None, adaptive=False):
    """One attempt on a dedicated page. No access to the benchmark's expected URLs."""
    origin = goal.validate()
    readiness = Readiness(page, origin) if adaptive else None
    native = getattr(control, "native", None)
    locator = Locator(page, origin, vision, readiness=readiness, native=native)
    steps = []
    report = dict(goal=asdict(goal), steps=steps, lookups=locator.trace, ok=False)
    begin = now()

    async def checkpoint():
        if control:
            await control.checkpoint()

    async def activate(kind, text):
        await checkpoint()
        node, metadata = await locator.locate(kind, text)
        try:
            await checkpoint()
            if not on_origin(page.url, origin):
                raise Stopped("Unexpected tab location.")
            if kind == "search":
                if native:
                    await native.click(node, kind, metadata, locator)
                    await native.check_focus(node)
                await node.fill(goal.query, timeout=4000)
                await checkpoint()
                await locator.verify_input(node, metadata["href"], goal.query)
                if native:
                    await native.check_focus(node)
                await node.press("Enter", timeout=4000, no_wait_after=True)
            elif kind in ("group", "filter") and metadata["selected"]:
                if kind == "filter":
                    raise Stopped("The filter was already selected at the start.")
            else:
                if kind == "filter" and readiness:
                    await readiness.preload(goal.title)
                    await checkpoint()
                    await locator.verify_control(node, kind, metadata)
                if native:
                    await native.click(node, kind, metadata, locator)
                else:
                    await node.click(timeout=5000, no_wait_after=True)
            return metadata
        finally:
            await node.dispose()

    async def wait_results():
        target = ("group", goal.group) if goal.group else ("filter", goal.facet)
        return await search_ready(page, goal.query, readiness=readiness, target=target)

    async def perform():
        for kind in ("search", "filter", "detail"):
            start = now()
            if readiness:
                readiness.begin()
            record = dict(action=kind, ok=False)
            steps.append(record)
            try:
                previous = page.url
                if kind == "search":
                    if query_seen(previous, goal.query):
                        raise Stopped("Start with a different query.")
                    await activate(kind, goal.query)
                    await confirmed(
                        page, origin, wait_results, readiness=readiness, native=native
                    )
                elif kind == "filter":
                    if goal.group:
                        await activate("group", goal.group)
                    choice = await activate(kind, goal.facet)

                    async def filtered():
                        if page.url == previous:
                            return False
                        if choice["href"] and not choice["href"].endswith("#"):
                            target = urlsplit(choice["href"])
                            actual = urlsplit(page.url)
                            if target.path.rstrip("/") != actual.path.rstrip("/"):
                                return False
                            if target.query and not set(
                                parse_qsl(target.query)
                            ).issubset(parse_qsl(actual.query)):
                                return False
                        return await search_ready(
                            page,
                            goal.query,
                            readiness=readiness,
                            target=("detail", goal.title),
                        )

                    await confirmed(
                        page, origin, filtered, readiness=readiness, native=native
                    )
                else:
                    product = await activate(kind, goal.title)

                    async def detail():
                        if page.url == previous or not same_product(
                            page.url, product["href"]
                        ):
                            return False
                        titles = await page.locator(
                            'h1:visible,[role=heading][aria-level="1"]:visible'
                        ).all_inner_texts()
                        return any(
                            normalize(t) == normalize(goal.heading or goal.title)
                            for t in titles
                        )

                    await confirmed(
                        page, origin, detail, readiness=readiness, native=native
                    )
                if control:
                    await control.verified(kind, page.url, locator.trace[-1])
                record.update(ok=True, path=urlsplit(page.url).path)
            finally:
                record["elapsed_ms"] = round(now() - start, 3)
        report["ok"] = True

    try:
        async with asyncio.timeout(limit):
            await perform()
    except Stopped as exc:
        report["error"] = str(exc)
    except Exception as exc:
        # Avoid logging page data, helper paths or the browser's diagnostic dump.
        report["error"] = type(exc).__name__
    finally:
        report["elapsed_ms"] = round(now() - begin, 3)
        report["verified_latency"] = describe(s["elapsed_ms"] for s in steps if s["ok"])
        try:
            await locator.close()
        except Exception:
            pass  # Chrome may already have closed the tab.
    return report


@contextmanager
def local_vision(enabled):
    if not enabled:
        yield None
        return
    with tempfile.TemporaryDirectory(prefix="reflexlab-ocr-") as temp:
        helper = Path(temp) / "read"
        subprocess.run(
            [
                "xcrun",
                "swiftc",
                "-parse-as-library",
                str(Path(__file__).with_name("catalog_vision.swift")),
                "-o",
                str(helper),
            ],
            check=True,
        )
        yield Vision(helper)


async def benchmark(args, goal, vision):
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False, executable_path=args.browser)
        try:
            page = await browser.new_page(
                locale="en-US",
                viewport={"width": 1390, "height": 776},
                accept_downloads=False,
                service_workers="block",
            )
            await page.goto(goal.start, wait_until="domcontentloaded", timeout=45000)
            return await run(page, goal, vision, adaptive=args.adaptive)
        finally:
            await browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("start", "query", "facet", "title"):
        parser.add_argument("--" + label, required=True)
    parser.add_argument(
        "--group",
        default="",
        help="Optional group to expand before selecting the facet",
    )
    parser.add_argument(
        "--vision",
        action="store_true",
        help="Use local macOS Vision OCR if DOM and AX fail",
    )
    parser.add_argument(
        "--browser", help="Optional path to a Chrome for Testing executable"
    )
    parser.add_argument(
        "--heading",
        default="",
        help="Expected heading if different from the link label",
    )
    parser.add_argument(
        "--adaptive",
        action="store_true",
        help="Watch DOM changes and allow one anonymous same-origin item prefetch",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    goal = Goal(
        args.start, args.query, args.facet, args.title, args.group, args.heading
    )
    try:
        goal.validate()
    except Stopped as exc:
        parser.error(str(exc))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as f:
        try:
            with local_vision(args.vision) as vision:
                report = asyncio.run(benchmark(args, goal, vision))
        except Exception as exc:
            report = dict(ok=False, stage="setup", error=type(exc).__name__)
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("verified" if report["ok"] else "not verified", args.out)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
