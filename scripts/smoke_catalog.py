"""Check all three lookup paths on an isolated catalog. Requires Playwright and macOS Vision."""

import argparse
import asyncio
import json
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from reflexlab.catalog import Goal, local_vision, run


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


async def smoke(browser_path):
    goal = Goal("https://catalog.example/", "skies", "Large print", "Clear Skies")
    with local_vision(True) as vision:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(executable_path=browser_path)
            try:
                page = await browser.new_page(service_workers="block")
                await page.route("**/*", fixture)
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
