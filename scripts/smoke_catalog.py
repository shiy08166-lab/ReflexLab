"""Check all three lookup paths on an isolated catalog. Requires Playwright and macOS Vision."""

import argparse
import asyncio
import json
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from reflexlab.catalog import Goal, local_vision, run, search_ready
from reflexlab.catalog_locator import EVAL, Locator
from reflexlab.models import Stopped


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
