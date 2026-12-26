"""Check all three lookup paths on an isolated catalog. Requires Playwright and macOS Vision."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from reflexlab.catalog import Goal, local_vision, run, search_ready
from reflexlab.catalog_locator import EVAL, Locator
from reflexlab.catalog_readiness import Readiness
from reflexlab.models import Stopped
from reflexlab.catalog_commands import CATALOGS
from reflexlab.desktop import Desktop
from reflexlab.desktop_bridge import rpc
from reflexlab.desktop_catalog import operate


async def fixture(route):
    url = urlsplit(route.request.url)
    if url.netloc != "catalog.example":
        await route.abort()
        return
    if url.path == "/":
        html = (
            '<form action="/results"><input name="q" placeholder="Search books"></form>'
        )
    elif url.path == "/results" and url.query == "q=skies":
        html = '<a aria-label="Large print" href="/results?q=skies&format=large">LP</a>'
    elif url.path == "/results" and url.query == "q=skies&format=large":
        html = """
            <a href="/work"><canvas width="480" height="96"></canvas></a>
            <script>
              const ctx=document.querySelector("canvas").getContext("2d");
              ctx.font="bold 44px Arial";
              ctx.fillText("Clear Skies",40,62);
            </script>"""
    elif url.path == "/work":
        html = "<h1>Clear Skies</h1>"
    else:
        await route.abort()
        return
    await route.fulfill(content_type="text/html", body=html)


async def verify_boundaries(page, goal):
    """Exercise the wildcard and form checks before the timed fixture."""
    await page.goto(goal.start + "?q=skies%2A")
    if await search_ready(page, goal.query):
        raise AssertionError("A URL wildcard alone must not verify the search.")
    field = page.locator('input[name="q"]')
    await field.fill(goal.query)
    if not await search_ready(page, goal.query):
        raise AssertionError("Visible query did not confirm the wildcard.")
    await field.evaluate("field => field.hidden = true")
    if await search_ready(page, goal.query):
        raise AssertionError("Hidden input counted as query evidence.")

    await page.goto(goal.start)
    locator = Locator(page, goal.origin)
    node, meta = await locator.locate("search", goal.query)
    try:
        await node.fill(goal.query)
        await node.evaluate("field => field.form.method = 'post'")
        try:
            await locator.verify_input(node, meta["href"], goal.query)
        except Stopped:
            pass
        else:
            raise AssertionError("Changed search form passed verification.")
    finally:
        await node.dispose()
        await locator.close()
    await page.set_content(
        '<form><input name="q" placeholder="Search books">'
        '<button formmethod="post">Search</button></form>'
    )
    if await page.evaluate(EVAL, dict(mode="list", kind="search", origin=goal.origin)):
        raise AssertionError("A submit override was accepted.")


async def check_desktop(page, vision):
    """Exercise the MCP handler and desktop status store without touching the user's jobs."""
    queued = []
    with TemporaryDirectory() as temp:
        engine = Desktop(Path(temp), launch_catalog=queued.append)
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "reflexlab_shop",
                "arguments": {
                    "goal": 'On Adafruit, search for "skies", filter by "Large print" and open "Clear Skies"'
                },
            },
        }
        reply = rpc(engine, request)["result"]
        if reply["isError"] or len(queued) != 1:
            raise AssertionError("MCP did not queue exactly one job.")
        task_id = json.loads(reply["content"][0]["text"])["id"]
        if queued[0] != task_id:
            raise AssertionError("Worker did not receive the MCP task ID.")
        # Keep the fixture on a reserved example origin. All browser requests are intercepted.
        with patch.dict(CATALOGS, adafruit=("Adafruit", "https://catalog.example/")):
            await operate(engine, page, task_id, vision)
        result = engine.request("status", task_id=task_id)
        routes = [s["via"] for s in result["steps"]]
        if result["phase"] != "done" or routes != ["dom", "ax", "vision"]:
            raise AssertionError("The desktop engine did not verify all three routes.")
        return dict(source=result["source"], phase=result["phase"], routes=routes)


async def check_readiness(page, goal):
    """Hold the parser and a speculative response open independently of real navigation."""
    await page.unroute("**/*", fixture)
    allow_script = asyncio.Event()
    allow_filter = asyncio.Event()
    hint_started = asyncio.Event()
    requests = []
    result_url = goal.start + "results?q=skies"
    target = goal.start + "items/skies"
    blocked = asyncio.Event()

    async def handle(route):
        req = route.request
        if req.url == goal.start + "slow.js":
            blocked.set()
            await allow_script.wait()
            await route.fulfill(content_type="text/javascript", body="")
        elif req.url == target and req.resource_type == "fetch":
            requests.append(
                (req.method, req.headers.get("cookie"), req.headers.get("referer"))
            )
            hint_started.set()
            await allow_filter.wait()
            await route.fulfill(
                content_type="text/html", body="<h1>Untrusted preview</h1>"
            )
        elif req.url == result_url:
            await route.fulfill(
                content_type="text/html",
                body="""
                <a href="/results?q=skies&large=yes">Large print</a>
                <a href="/items/skies">Clear Skies</a>
                <script src="/slow.js"></script>""",
            )
        elif req.url == result_url + "&large=yes":
            await asyncio.wait_for(hint_started.wait(), 2)
            allow_filter.set()
            await route.fulfill(
                content_type="text/html",
                body="""
                <a href="/items/updated">Clear Skies</a>""",
            )
        elif req.url == goal.start + "items/updated":
            await route.fulfill(content_type="text/html", body="<h1>Clear Skies</h1>")
        else:
            await fixture(route)

    await page.route("**/*", handle)
    await page.context.add_cookies(
        [{"name": "test", "value": "local", "url": goal.start}]
    )
    await page.goto(result_url, wait_until="commit")
    await asyncio.wait_for(blocked.wait(), 2)
    await page.wait_for_selector("a")
    readiness = Readiness(page, goal.origin)
    kwargs = {"readiness": readiness, "target": ("filter", goal.facet)}
    assert not await search_ready(page, goal.query)
    assert await search_ready(page, goal.query, **kwargs)
    assert readiness.stats["early"]
    facet = page.locator("a").first
    await facet.evaluate("a => a.setAttribute('aria-busy','true')")
    assert not await search_ready(page, goal.query, **kwargs)
    await facet.evaluate("""a => {
        a.removeAttribute('aria-busy');
        const cover = document.body.appendChild(document.createElement('div'));
        cover.style.cssText='position:fixed;inset:0;background:white';
    }""")
    assert not await search_ready(page, goal.query, **kwargs)
    allow_script.set()
    await page.wait_for_load_state("domcontentloaded")
    await page.set_content("""<a href="/items/other">Clear Skies</a>
        <a href="/items/skies">Clear Skies</a>""")
    await readiness.preload(goal.title)
    assert readiness.stats["preload"] == "skipped" and not requests
    await page.set_content(
        '<a href="/items/skies" onclick="return false">Clear Skies</a>'
    )
    inert = Readiness(page, goal.origin)
    await inert.preload(goal.title)
    assert inert.stats["preload"] == "skipped" and not requests
    await page.evaluate("() => { setTimeout(() => document.body.hidden = true, 75) }")
    await readiness.wait(page.url, 1500)
    assert readiness.stats["wakes"] == {"mutation": 1}
    await page.set_content('<a href="/items/old">Large print</a>')
    locator = Locator(page, goal.origin)
    node, initial = await locator.locate("filter", goal.facet)
    try:
        await node.evaluate("a => a.href = '/items/new'")
        try:
            await locator.verify_control(node, "filter", initial)
        except Stopped:
            pass
        else:
            raise AssertionError("A changed filter passed the pre-click check.")
    finally:
        await node.dispose()
        await locator.close()
    await page.goto(goal.start)
    run_report = await run(page, goal, limit=9, adaptive=True)
    assert run_report["ok"] and page.url.endswith("/items/updated"), run_report
    assert requests == [("GET", None, None)] and allow_filter.is_set()
    assert run_report["lookups"][1]["readiness"]["preload"] == "requested"
    return dict(
        parser_check=True, mutation=True, preload=len(requests), fresh_target=True
    )


async def smoke(browser_path):
    goal = Goal("https://catalog.example/", "skies", "Large print", "Clear Skies")
    with local_vision(True) as vision:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(executable_path=browser_path)
            try:
                page = await browser.new_page(service_workers="block")
                await page.route("**/*", fixture)
                await verify_boundaries(page, goal)
                await page.goto(goal.start)
                report = await run(page, goal, vision)
                report["desktop"] = await check_desktop(page, vision)
                report["adaptive"] = await check_readiness(page, goal)
            finally:
                await browser.close()
    report["fixture"] = "synthetic routing check, no live website"
    print(json.dumps(report, indent=2))
    if not report["ok"] or [r["via"] for r in report["lookups"]] != [
        "dom",
        "ax",
        "vision",
    ]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser")
    asyncio.run(smoke(parser.parse_args().browser))
