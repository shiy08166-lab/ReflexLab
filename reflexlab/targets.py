import re
from urllib.parse import urlsplit


async def search_box(page):
    fields = page.locator("input:is([type=search],[type=text],:not([type])):visible")
    rows = await fields.evaluate_all(
        """es=>es.map(e=>[e.placeholder,e.name,e.ariaLabel,e.className,e.id,e.closest('form')?.action,e.parentElement.className].join(' '))"""
    )
    if not rows:
        raise ValueError("no search field")
    idx = max(
        range(len(rows)),
        key=lambda i: len(re.findall("search|搜尋|搜索|搜寻|搜商品", rows[i], re.I)),
    )
    return fields.nth(idx)


async def filter_target(page, text):
    candidates = page.get_by_text(text, exact=True).filter(visible=True)
    await candidates.first.wait_for()
    return candidates.first


async def product_link(page, pattern):
    links = page.locator("a[href]:visible")
    rows = await links.evaluate_all(
        """es=>es.map(e=>[e.href,e.innerText.trim(),!!e.querySelector('h1,h2,h3,h4')])"""
    )
    for i, (href, label, heading) in enumerate(rows):
        if (
            urlsplit(href).hostname == urlsplit(page.url).hostname
            and re.search(pattern, href)
            and label
        ):
            return links.nth(i), href, label
    raise ValueError("no labeled product link")
