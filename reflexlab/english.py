"""Live English-language checks. Each target is public and read-only."""

import re
from urllib.parse import urljoin, urlsplit

from .metrics import describe
from .models import now
from .targets import filter_target, product_link, search_box


async def run(browser, site):
    apple = site == "apple-us"
    start_url = (
        "https://www.apple.com/us/search/iPad"
        if apple
        else "https://books.toscrape.com/"
    )
    names = (
        ["Search for iPhone", "Select Accessories", "Open first product"]
        if apple
        else ["Select Travel", "Open first book", "Return to catalog"]
    )
    ctx = await browser.new_context(locale="en-US")
    ctx.set_default_timeout(20000)
    p = await ctx.new_page()
    rows = []
    data = dict(site=site, steps=rows, status="incomplete")
    try:
        setup = now()
        await p.goto(start_url, wait_until="domcontentloaded", timeout=35000)
        await p.locator(
            "input:visible" if apple else "article.product_pod"
        ).first.wait_for()
        data["setup_ms"] = now() - setup
        start = now()
        for i, name in enumerate(names):
            row = dict(step=i + 1, name=name, ok=False)
            rows.append(row)
            if apple and i == 0:
                box = await search_box(p)
                await box.fill("iPhone")
                await box.press("Enter", no_wait_after=True)
                await p.wait_for_url(
                    re.compile(r"/search/iPhone", re.I), wait_until="commit"
                )
                await p.get_by_text(re.compile("results found", re.I)).first.wait_for()
            elif apple and i == 1:
                tab = p.get_by_role("tab", name="Accessories", exact=True)
                await tab.click()
                await p.locator('a[href*="/shop/product/"]:visible').first.wait_for()
                if await tab.get_attribute("aria-selected") != "true":
                    raise ValueError("unconfirmed filter")
            elif not apple and i == 0:
                await (await filter_target(p, "Travel")).click()
                await p.get_by_role("heading", name="Travel", exact=True).wait_for()
            elif not apple and i == 2:
                await (await filter_target(p, "Home")).click()
                await p.get_by_role(
                    "heading", name="All products", exact=True
                ).wait_for()
            else:
                if apple:
                    link, href, name = await product_link(p, "/shop/product/")
                else:
                    link = p.locator("article.product_pod h3 a").first
                    name = await link.get_attribute("title")
                    href = urljoin(p.url, await link.get_attribute("href"))
                if urlsplit(href).netloc != urlsplit(start_url).netloc:
                    raise ValueError("origin")
                await p.goto(href, wait_until="commit")
                title = await p.locator("h1:visible").first.inner_text()
                if (
                    " ".join(name.split()).lower()
                    not in " ".join(title.split()).lower()
                ):
                    raise ValueError("title mismatch")
                row["title"] = title
            if urlsplit(p.url).netloc != urlsplit(start_url).netloc:
                raise ValueError("origin")
            end = now()
            row.update(ok=True, elapsed_ms=end - start, path=urlsplit(p.url).path)
            start = end
        data["status"] = "finished"
    except Exception as exc:
        data["error"] = type(exc).__name__
        if rows and not rows[-1]["ok"]:
            rows[-1]["elapsed_ms"] = now() - start
    finally:
        await ctx.close()
    data["summary"] = describe(r["elapsed_ms"] for r in rows)
    return data
