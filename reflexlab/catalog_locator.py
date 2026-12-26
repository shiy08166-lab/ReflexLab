"""A local, read-only catalog locator. Semantic and pixel matches still need a safe element."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import re
import unicodedata

from .models import Stopped, now

INSPECT = Path(__file__).with_name("catalog_dom.js").read_text(encoding="utf-8")
EVAL = "(args) => (" + INSPECT + ")(args)"
FROM_AX = "function(args) { return (" + INSPECT + ")(args,this); }"
ROLES = {
    "search": {"searchbox", "textbox", "combobox"},
    "group": {"button", "tab", "link", "DisclosureTriangle"},
    "filter": {
        "checkbox",
        "radio",
        "link",
        "button",
        "option",
        "tab",
        "menuitem",
        "switch",
    },
    "detail": {"link"},
}
SEARCH = re.compile(r"\b(search|find)\b|搜索|搜尋", re.I)


def normalize(label):
    label = unicodedata.normalize("NFKC", label).casefold()
    return " ".join(label.split()).strip(" .")


def matches(kind, label, expected):
    text = normalize(label)
    if kind == "search":
        return bool(SEARCH.search(text))
    if kind in ("group", "filter"):
        text = re.sub(r"\s*\(\s*[\d,]+\s*\)$", "", text).strip()
    return text == normalize(expected)


def unique(kind, goal, rows):
    """Accept exact matches only when they identify one control or one detail URL."""
    candidates = {}
    for row in rows:
        if row and (
            matches(kind, row["label"], goal)
            or (
                kind != "search"
                and row["label"] == row["text"]
                and matches(kind, row.get("firstLine", ""), goal)
            )
        ):
            key = row["href"] if kind == "detail" else row["index"]
            candidates.setdefault(key, row)
    return next(iter(candidates.values())) if len(candidates) == 1 else None


class Vision:
    """Send only the current viewport to the local OCR helper. Never save a screenshot."""

    def __init__(self, executable):
        self.executable = str(executable)

    async def read(self, page):
        before = await page.evaluate(
            "() => [innerWidth,innerHeight,scrollX,scrollY,location.href]"
        )
        png = await page.screenshot(type="png", scale="css", timeout=4500)
        proc = await asyncio.create_subprocess_exec(
            self.executable,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            out, _ = await asyncio.wait_for(proc.communicate(png), 8)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        if proc.returncode:
            raise Stopped("Local text recognition failed.")
        after = await page.evaluate(
            "() => [innerWidth,innerHeight,scrollX,scrollY,location.href]"
        )
        if after != before:
            return []
        return [
            (line["text"], line["x"] * before[0], line["y"] * before[1])
            for line in json.loads(out)
        ]


class Locator:
    def __init__(self, page, origin, vision=None, *, readiness=None, native=None):
        self.native = native
        self.readiness = readiness
        self.page = page
        self.origin = origin
        self.vision = vision
        self.session = None
        self.trace = []

    async def _ax(self, req, goal):
        if self.session is None:
            self.session = await self.page.context.new_cdp_session(self.page)
        send = self.session.send
        tree = await send("Accessibility.getFullAXTree")
        matched = []
        for node in tree["nodes"]:
            if node.get("ignored") or not node.get("backendDOMNodeId"):
                continue
            kind = req["kind"]
            role = node.get("role", {}).get("value")
            name = node.get("name", {}).get("value", "")
            if role not in ROLES[kind] or not matches(kind, name, goal):
                continue
            result = await send(
                "DOM.resolveNode", {"backendNodeId": node["backendDOMNodeId"]}
            )
            oid = result["object"]["objectId"]
            try:
                data = await send(
                    "Runtime.callFunctionOn",
                    {
                        "objectId": oid,
                        "functionDeclaration": FROM_AX,
                        "returnByValue": True,
                        "arguments": [{"value": dict(req, mode="ax")}],
                    },
                )
            finally:
                await send("Runtime.releaseObject", {"objectId": oid})
            row = data["result"].get("value")
            if row:
                matched.append(row | {"label": name})
        return matched

    async def _vision(self, req, goal):
        results = []
        for label, x, y in await self.vision.read(self.page):
            if not matches(req["kind"], label, goal):
                continue
            row = await self.page.evaluate(EVAL, dict(req, mode="point", x=x, y=y))
            if row:
                results.append(row | {"label": label})
        return results

    async def locate(self, kind, goal, timeout_ms=18000):
        from playwright.async_api import Error

        if kind not in ROLES:
            raise Stopped("Unknown catalog action.")
        started = now()
        req = dict(kind=kind, origin=self.origin)
        record = dict(kind=kind, via=None, attempts={}, work_ms={})
        if self.readiness:
            record["readiness"] = self.readiness.stats
        self.trace.append(record)
        next_ax = next_vision = 0
        last = None
        try:
            while now() - started < timeout_ms:
                if self.native:
                    timeout_ms += await self.native.wait_safe()
                if await self.page.evaluate("location.origin") != self.origin:
                    raise Stopped("The task left the selected store.")
                for route in ("dom", "ax", "vision"):
                    stamp = now()
                    if route == "ax" and stamp < next_ax:
                        continue
                    if route == "vision" and (
                        not self.vision
                        or stamp < next_vision
                        or stamp - started < 600
                        or record["attempts"].get("vision", 0) >= 2
                    ):
                        continue
                    attempts = record["attempts"]
                    attempts[route] = attempts.get(route, 0) + 1
                    try:
                        if route == "dom":
                            pool = await self.page.evaluate(
                                EVAL, dict(req, mode="list")
                            )
                            rows = [r | {"label": r["text"]} for r in pool or []]
                        elif route == "ax":
                            next_ax = stamp + 850
                            rows = await self._ax(req, goal)
                        else:
                            next_vision = stamp + 3200
                            rows = await self._vision(req, goal)
                        pick = unique(kind, goal, rows)
                    except Error as exc:
                        last = type(exc).__name__
                        continue
                    finally:
                        work = record["work_ms"]
                        work[route] = round(work.get(route, 0) + now() - stamp, 3)
                    if not pick:
                        continue
                    args = dict(req, mode="element", index=pick["index"], expected=pick)
                    handle = await self.page.evaluate_handle(EVAL, args)
                    if not handle.as_element():
                        await handle.dispose()
                        raise Stopped("The selected control changed.")
                    record["via"] = route
                    return handle.as_element(), pick
                if self.readiness:
                    await self.readiness.wait(self.page.url, 120)
                else:
                    await asyncio.sleep(0.12)
            if last:
                record["last_read_error"] = last
            raise Stopped(f"No unique, safe {kind} control before the deadline.")
        finally:
            record["elapsed_ms"] = round(now() - started, 3)

    async def verify_control(self, node, kind, expected):
        valid = await node.evaluate(
            "(node,args) => (" + INSPECT + ")(args) === node",
            dict(
                mode="element",
                kind=kind,
                origin=self.origin,
                index=expected["index"],
                expected=expected,
            ),
        )
        if not valid:
            raise Stopped("The selected control changed before the click.")

    async def verify_input(self, node, action, query):
        valid = await node.evaluate(
            "(node,args) => (" + INSPECT + ")(args,node)",
            dict(
                mode="filled",
                kind="search",
                origin=self.origin,
                action=action,
                query=query,
            ),
        )
        if not valid:
            raise Stopped("The search field or form changed after entry.")

    async def close(self):
        if self.session:
            await self.session.detach()
