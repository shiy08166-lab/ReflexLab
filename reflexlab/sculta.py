"""Build bounded solids with Sculta MCP. Every preview rebuilds the full solid."""

from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path

from .modeling import DIMS, Feature, ORIGIN
from .models import Stopped, now


def read_feature(kind, text):
    if (
        not isinstance(kind, str)
        or kind not in DIMS
        or not isinstance(text, str)
        or len(text) > 100
    ):
        raise Stopped("Select a feature and enter dimensions.")
    raw = re.split(r"\s*[,，]\s*|\s+", text.strip().replace("−", "-"))
    if not all(re.fullmatch(r"-?\d{1,3}(?:\.\d{1,2})?", n) for n in raw):
        raise Stopped("Use numbers separated by spaces or commas.")
    return Feature(kind, tuple(map(float, raw))).validate()


def solid(items):
    """Numbers are in STL units, interpreted here as millimeters."""
    if not 1 <= len(items) <= 10:
        raise Stopped("Use one base and up to nine features.")
    base = items[0].validate()
    if base.kind == "Round base":
        d, h = base.values
        code = f"cyl({d / 2},{h},segs=96,z0=0)"
    elif base.kind == "Box base":
        w, d, h = base.values
        code = f"box({w},{d},{h},z0=0)"
    else:
        raise Stopped("Create a base first.")
    top = h
    for feature in items[1:]:
        dims = feature.validate().values
        if feature.kind == "Through hole":
            d, x, y = dims
            code += f" | cut(cyl({d / 2},{top + 2},segs=96,at=({x},{y},{top / 2})))"
        elif feature.kind == "Raised pad":
            w, d, height, x, y = dims
            overlap = min(0.05, h / 4)
            z = h + (height - overlap) / 2
            code += f" | add(box({w},{d},{height + overlap},at=({x},{y},{z})))"
            top = max(top, h + height)
        elif feature.kind == "Pocket":
            w, d, depth, x, y = dims
            if depth >= h:
                raise Stopped("A pocket needs a floor.")
            z = h + (1 - depth) / 2
            code += f" | cut(box({w},{d},{depth + 1},at=({x},{y},{z})))"
        else:
            raise Stopped("Only one base is allowed.")
    return "part = " + code + " | color(0.09,0.38,0.73)"


class Stdio:
    """Portable direct MCP transport for reproductions without Codex."""

    def __init__(self, executable, folder):
        self.executable = str(Path(executable).resolve(strict=True))
        self.root = Path(folder).resolve(strict=True)

    def call(self, name, params):
        messages = [
            dict(
                id=1,
                method="initialize",
                params=dict(
                    protocolVersion="2024-11-05",
                    capabilities={},
                    clientInfo=dict(name="reflexlab", version="0.3.0"),
                ),
            ),
            dict(method="notifications/initialized"),
            dict(id=2, method="tools/call", params=dict(name=name, arguments=params)),
        ]
        lines = "".join(json.dumps(dict(jsonrpc="2.0", **m)) + "\n" for m in messages)
        resp = subprocess.run(
            [self.executable, "--root", str(self.root)],
            input=lines,
            cwd=self.root,
            capture_output=True,
            check=True,
            text=True,
            timeout=15,
        )
        packets = [json.loads(line) for line in resp.stdout.splitlines()]
        return next(p["result"] for p in packets if p.get("id") == 2)


class Studio:
    """One isolated page. The UI can only append, undo or export numeric features."""

    def __init__(self, folder, transport, stock=None):
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=False)
        self.client = transport
        self.items = [stock] if stock else []
        self.locked = len(self.items)
        self.events = []
        self.busy = False
        self.exported = False
        self.started = None
        self.serial = 0
        self.image = ""
        if self.items:
            self.image = self.render(self.items, False)

    def render(self, items, final):
        self.serial += 1
        code = solid(items)
        prefix = "part" if final else f"preview-{self.serial:02d}"
        png = self.folder / (prefix + ".png")
        paths = [png]
        if final:
            paths.append(self.folder / "part.stl")
        if any(f.exists() or f.is_symlink() for f in paths):
            raise Stopped("Output already exists.")
        result = self.client.call(
            "eval",
            dict(
                code=code,
                out=list(map(str, paths)),
                inline=False,
                view="iso",
                size=640,
                strict=True,
            ),
        )
        if result.get("isError") or any(
            not f.is_file() or f.is_symlink() for f in paths
        ):
            raise Stopped("Sculta could not build this feature.")
        data = png.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise Stopped("Missing preview.")
        if final:
            (self.folder / "part.sculta").write_text(code + "\n", encoding="utf-8")
        return "data:image/png;base64," + base64.b64encode(data).decode()

    def snapshot(self, message="Ready"):
        return dict(
            message=message,
            image=self.image,
            locked=self.locked,
            exported=self.exported,
            items=[[f.kind, f.text()] for f in self.items],
        )

    def submit(self, source, action, kind="", values=""):
        page = source["page"]
        if (
            source["frame"] != page.main_frame
            or page.url != ORIGIN + "/"
            or self.started is None
            or self.busy
            or self.exported
            or len(self.events) >= 40
        ):
            raise Stopped("This session is inactive.")
        self.busy = True
        begin = now()
        record = dict(
            action=action if action in ("apply", "undo", "export") else "unknown",
            start_ms=round(begin - self.started, 3),
            ok=False,
        )
        try:
            items = self.items.copy()
            if action == "apply":
                f = read_feature(kind, values)
                items.append(f)
                record.update(feature=f.kind, dimensions=f.values)
            elif action == "undo" and len(items) > self.locked:
                items.pop()
            elif action != "export" or not items:
                raise Stopped("Choose a valid operation.")
            stamp = now()
            self.image = self.render(items, action == "export") if items else ""
            record.update(ok=True, engine_ms=round(now() - stamp, 3))
            self.items = items
            self.exported = action == "export"
            return self.snapshot("Exported" if self.exported else "Ready")
        except Stopped as e:
            return self.snapshot("Check · " + str(e))
        finally:
            record.update(
                end_ms=round(now() - self.started, 3), features=len(self.items)
            )
            self.events.append(record)
            self.busy = False

    async def open(self, context):
        page = await context.new_page()
        doc = Path(__file__).with_name("studio.html").read_text(encoding="utf-8")

        async def route(r):
            if r.request.url == ORIGIN + "/" and r.request.resource_type == "document":
                await r.fulfill(body=doc, content_type="text/html; charset=utf-8")
            else:
                await r.abort()

        await context.route("**/*", route)
        await page.expose_binding("studioAction", self.submit)
        await page.goto(ORIGIN + "/")
        await page.evaluate("args => boot(...args)", [DIMS, self.snapshot()])
        await page.get_by_role("status").filter(has_text="Ready").wait_for(timeout=6000)
        return page
