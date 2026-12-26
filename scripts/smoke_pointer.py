"""Visible macOS mouse check. All pages are local and all catalog requests intercepted."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from reflexlab.catalog_commands import CATALOGS
from reflexlab.catalog_pointer import CHALLENGE
from reflexlab.desktop import Desktop
from reflexlab.desktop_catalog import catalog_window, serve_prepared
from reflexlab.mac_pointer import MacInput, permissions
from reflexlab.pointer import Pointer

ORIGIN = "https://catalog.example"
BOARD = 'On Arduino, search for "uno", filter by "Board" and open "Arduino Uno Rev3"'
CANVAS = """<body style="font:20px system-ui;background:#eff6f6;padding:40px;color:#123345">
<h2>ReflexLab · Local pointer check</h2>
<p>Move the mouse or type to take over.</p>
<style>button,#tile,#slot{position:absolute;width:130px;height:90px;border-radius:16px;
  display:grid;place-items:center;font:inherit;user-select:none}
  button{left:385px;top:185px}#tile{left:330px;top:375px;color:white;background:#016655}
  #slot{left:800px;top:375px;border:2px dashed #016655}</style>
<button id="target">Click</button><div id="slot">Drop</div><section id="tile">Drag</section>
<script>
const log = {clicks:0, downs:0, ups:0, moves:0, drags:0, drops:0, trusted:true};
document.addEventListener('pointerdown',e=>{
  log.downs++;log.trusted&&=e.isTrusted;
  if(e.target===tile)tile.setPointerCapture(e.pointerId);
});
document.addEventListener('pointermove',e=>{
  log.moves++;
  if(e.buttons===1&&tile.hasPointerCapture(e.pointerId)){
    log.drags++;tile.style.left=(e.clientX-65)+'px'; tile.style.top=(e.clientY-45)+'px';
  }
});
document.addEventListener('pointerup',e=>{
  log.ups++;log.trusted&&=e.isTrusted;
  if(e.target===tile&&Math.abs(865-e.clientX)<5&&Math.abs(420-e.clientY)<5)log.drops++;
});
target.onclick=()=>{target.innerText='Clicked';log.clicks++};
</script>"""


async def gestures(page):
    await page.set_content(CANVAS)
    await page.bring_to_front()
    cdp = await page.context.browser.new_browser_cdp_session()
    try:
        rows = (await cdp.send("SystemInfo.getProcessInfo"))["processInfo"]
        (pid,) = (int(r["id"]) for r in rows if r["type"] == "browser")
    finally:
        await cdp.detach()
    await asyncio.sleep(0.35)
    device = MacInput(pid, viewport=(1390, 776))

    def point(x, y):
        return device.region.x + x, device.region.y + y

    try:
        mouse = Pointer(device)
        await mouse.click(point(450, 230))
        for index in range(5):
            await page.evaluate("tile.style.left='330px'")
            await mouse.drag(point(395, 420), point(865, 420))
            await asyncio.sleep(0.1)
            result = await page.evaluate("log")
            if not (
                result["clicks"] == 1
                and result["trusted"]
                and result["drags"] > 1
                and result["downs"] == result["ups"] == index + 2
                and result["drops"] == index + 1
            ):
                raise AssertionError(("Unexpected pointer events", result))
        speeds = {}
        for mode in ("slow", "normal", "fast"):
            await mouse.move(point(450, 230))
            mover = Pointer(device, mode)
            await mover.move(point(900, 230))
            await asyncio.sleep(0.04)
            device.confirm(point(900, 230))
            speeds[mode] = mover.stats["movement_ms"]
        if not speeds["slow"] > speeds["normal"] > speeds["fast"]:
            raise AssertionError("Unexpected movement timings")
        return dict(events=result, move_450_ms=speeds)
    finally:
        device.close()


async def fixture(route):
    url = urlsplit(route.request.url)
    if url.netloc != "catalog.example":
        return await route.abort()
    pages = {
        "/": '<form action="/results"><input name="q" placeholder="Search"></form>',
        "/results": '<a href="/filtered?q=uno&type=board">Board</a>',
        "/filtered": '<a href="/detail">Arduino Uno Rev3</a>',
        "/detail": "<h1>Arduino Uno Rev3</h1>",
    }
    if url.path not in pages:
        return await route.abort()
    await route.fulfill(
        content_type="text/html",
        body='<body style="padding:170px 250px;font:26px system-ui"><style>input{font:inherit}</style>'
        + pages[url.path],
    )


async def verify_pauses(page):
    await page.goto(ORIGIN + "/")
    await page.evaluate("""() => {
        window.inputs=0;
        addEventListener("pointerdown",()=>inputs++);
        document.body.insertAdjacentHTML("beforeend",'<h1>Verify you are human</h1>');
    }""")
    assert await page.evaluate(CHALLENGE)
    with (
        TemporaryDirectory() as temp,
        patch.dict(CATALOGS, arduino=("Arduino", ORIGIN + "/")),
    ):
        engine = Desktop(Path(temp), launch_catalog=lambda _: None)
        worker = asyncio.create_task(
            serve_prepared(
                engine, page, "arduino", None, seconds=20, pointer_speed="normal"
            )
        )
        try:
            async with asyncio.timeout(25):
                while not engine.online("ready-arduino"):
                    await asyncio.sleep(0.01)
                task = engine.request("run", goal=BOARD, source="mcp")
                tid = task["id"]

                async def expect_pause():
                    while engine.request("status")["phase"] == "running":
                        await asyncio.sleep(0.02)
                    status = engine.request("status")
                    assert (
                        status["phase"] == "paused"
                        and status["pause_reason"] == "verification"
                    )
                    assert not status["steps"] and await page.evaluate("inputs") == 0

                await expect_pause()
                engine.request("resume", task_id=tid)
                await expect_pause()
                # Only this synthetic fixture changes its test content. A real challenge is left to the user.
                await page.evaluate("document.querySelector('h1').remove()")
                await asyncio.sleep(0.18)
                assert engine.request("status")["phase"] == "paused"
                engine.request("resume", task_id=tid)
                await worker
                state = engine.request("status")
                if state["phase"] != "done":
                    raise AssertionError(
                        (
                            "Catalog check failed",
                            state.get("error"),
                            state.get("pause_reason"),
                        )
                    )
                clicks = [s["lookup"]["native"]["ups"] for s in state["steps"]]
                assert clicks == [1, 1, 1] and page.url == ORIGIN + "/detail"
                return dict(verification_pauses=2, inputs_while_paused=0, clicks=clicks)
        finally:
            if not worker.done():
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)


async def main(browser):
    permissions()
    async with catalog_window(browser) as page:
        await page.context.set_offline(True)
        await page.route("**/*", fixture)
        report = await gestures(page)
        report["catalog"] = await verify_pauses(page)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", required=True, type=Path)
    asyncio.run(main(parser.parse_args().browser))
