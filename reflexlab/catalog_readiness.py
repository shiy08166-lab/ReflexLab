"""Optional event-driven checks and one speculative read per public catalog task."""

from __future__ import annotations

import asyncio
import re

from .catalog_locator import EVAL, INSPECT, unique

# These signals only shorten a wait. Every wakeup has to pass the original predicate.
WAIT = """({url, ms}) => new Promise(resolve => {
  let timer, frame, done = false;
  const finish = reason => {
    if (done) return;
    done = true;
    observer.disconnect();
    clearTimeout(timer);
    cancelAnimationFrame(frame);
    document.removeEventListener("DOMContentLoaded", ready);
    window.removeEventListener("pagehide", leave);
    resolve(reason);
  };
  const ready = () => finish("interactive");
  const leave = () => finish("navigation");
  const observer = new MutationObserver(() => {
    if (!frame) frame = requestAnimationFrame(() => finish("mutation"));
  });
  if (location.href !== url) return leave();
  observer.observe(document, {
    subtree:true, childList:true, characterData:true, attributes:true,
    attributeFilter:["href","hidden","disabled","class","style","open","role","inert",
      "aria-label","aria-hidden","aria-disabled","aria-busy","aria-selected","aria-expanded"]
  });
  document.addEventListener("DOMContentLoaded", ready);
  window.addEventListener("pagehide", leave);
  timer = setTimeout(() => finish("timer"), ms);
})"""

# A hint may consume one extra public GET. It never changes a document, routes traffic,
# installs handlers on controls, or supplies HTML or a target to the next step.
PREFETCH = (
    """args => {
  const a = ("""
    + INSPECT
    + """)(args);
  if (!a || a.closest('[aria-busy="true"],[onclick]') || a.hasAttribute("ping") ||
      a.hasAttribute("attributionsrc") || a.href === location.href ||
      a.href !== args.expected.href || a.origin !== location.origin) return false;
  fetch(a.href, {mode:"same-origin", credentials:"omit", redirect:"error",
    referrerPolicy:"no-referrer", priority:"low", keepalive:true,
    signal:AbortSignal.timeout(4000)}).catch(() => {});
  return true;
}"""
)

# Restrict speculation to plain content paths. The actual locator can handle more URLs.
CONTENT = re.compile(
    r"/(?:products?|items?|titles?|books?|ebooks?|works?|authors?)/"
    r"(?:authors?/)?[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*/?"
)
ACTION = re.compile(
    r"\b(?:add|delete|remove|edit|save|submit|buy|order|purchase|cart|logout|"
    r"checkout|account|login|update|subscribe|unsubscribe|download|pay)\b",
    re.I,
)


def public_item(origin, href):
    path = href.removeprefix(origin)
    return bool(
        href.startswith(origin + "/")
        and CONTENT.fullmatch(path)
        and not ACTION.search(path)
    )


class Readiness:
    def __init__(self, page, origin):
        self.page = page
        self.origin = origin
        self.attempted = False
        self.begin()

    def begin(self):
        self.stats = {"wakes": {}, "early": False, "preload": "none"}

    async def wait(self, url, ms):
        from playwright.async_api import Error

        try:
            async with asyncio.timeout(ms / 1000 + 0.15):
                reason = await self.page.evaluate(WAIT, {"url": url, "ms": ms})
        except TimeoutError:
            reason = "timer"
        except Error:
            reason = "navigation"
        wakes = self.stats["wakes"]
        wakes[reason] = wakes.get(reason, 0) + 1

    async def candidate(self, kind, label, mode):
        rows = await self.page.evaluate(
            EVAL, dict(kind=kind, origin=self.origin, mode=mode)
        )
        return unique(kind, label, [r | {"label": r["text"]} for r in rows or []])

    async def actionable(self, kind, label):
        pick = await self.candidate(kind, label, "ready")
        return bool(pick and pick["actionable"])

    async def preload(self, title):
        from playwright.async_api import Error

        if self.attempted:
            return
        self.attempted = True
        self.stats["preload"] = "skipped"
        try:
            item = await self.candidate("detail", title, "list")
            if not item or not public_item(self.origin, item["href"]):
                return
            args = dict(
                mode="element",
                kind="detail",
                origin=self.origin,
                index=item["index"],
                expected=item,
            )
            if await self.page.evaluate(PREFETCH, args):
                self.stats["preload"] = "requested"
        except Error:
            # Cache admission and navigation are independent. Never retry the hint.
            self.stats["preload"] = "unavailable"
