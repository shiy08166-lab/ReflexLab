"""Optional live bookstore experiment. No account or browser profile is used."""

import asyncio
import re
from urllib.parse import parse_qs, urlsplit

from .metrics import describe
from .models import Candidate, Stopped, now
from .providers import Qwen

BASE = "https://www.sanmin.com.tw"
WORDS = ["Python", "Excel", "Java", "Linux"]
S = [
    "#qu:visible,#txt_qu:visible",
    ".Facets.商品類型 a:visible",
    'a[href^="/product/index/"]:has(h3):visible',
]


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def trusted(p):
    check(p.url.startswith(BASE + "/"), "origin")


from html.parser import HTMLParser


class Products(HTMLParser):
    def __init__(self):
        super().__init__()
        self.href = None
        self.parts = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.href = (
                BASE + href if re.fullmatch(r"/product/index/\d+", href) else None
            )
        if tag == "h3" and self.href:
            self.parts = []

    def handle_data(self, s):
        if self.parts is not None:
            self.parts.append(s)

    def handle_endtag(self, tag):
        if tag == "h3" and self.href and self.parts:
            self.rows.append(dict(url=self.href, title="".join(self.parts).strip()))
            self.parts = None
        if tag == "a":
            self.href = None
            self.parts = None


def first_product(body):
    parser = Products()
    for i in range(0, len(body), 4096):
        parser.feed(body[i : i + 4096])
        if parser.rows:
            return parser.rows[0]
    raise ValueError("missing response product")


import base64
import codecs

from .targets import filter_target, product_link, search_box


async def watch(tab, url, rec, zero, dispatch):
    session = await tab.context.new_cdp_session(tab)
    await session.send("Network.enable")
    parser = Products()
    decoder = codecs.getincrementaldecoder("utf8")("replace")
    pending = []
    active = False
    rid = None
    rec.update(chunks=0, stream_bytes=0)

    def feed(data):
        if not data or parser.rows:
            return
        chunk = base64.b64decode(data)
        rec["chunks"] += 1
        rec["stream_bytes"] += len(chunk)
        parser.feed(decoder.decode(chunk))
        if parser.rows:
            rec["parsed_ms"] = now() - zero
            rec["stream_product"] = parser.rows[0]
            dispatch(parser.rows[0])

    async def response(event):
        nonlocal active, rid
        if (
            event["type"] != "Document"
            or event["response"]["url"] != url
            or event["response"]["status"] != 200
        ):
            return
        rid = event["requestId"]
        try:
            result = await session.send(
                "Network.streamResourceContent", {"requestId": rid}
            )
            feed(result["bufferedData"])
            for data in pending:
                feed(data)
            active = True
        except Exception as exc:
            rec["stream_error"] = type(exc).__name__

    def receive(e):
        if e["requestId"] == rid and e.get("data"):
            if active:
                feed(e["data"])
            else:
                pending.append(e["data"])

    def finish(e):
        if e["requestId"] == rid:
            rec["download_finished_ms"] = now() - zero

    session.on("Network.responseReceived", response)
    session.on("Network.dataReceived", receive)
    session.on("Network.loadingFinished", finish)


async def nav(page):
    return await page.evaluate(
        """()=>{let n=performance.getEntriesByType('navigation')[0];return {page_load_ms:performance.now(),connect_ms:n.connectEnd-n.connectStart,ttfb_ms:n.responseStart,document_ms:n.responseEnd}}"""
    )


async def run(browser, cloud, warm):
    ctx = await browser.new_context(
        locale="zh-TW", viewport={"width": 1360, "height": 920}
    )
    ctx.set_default_timeout(30000)

    async def plan(goal):
        if cloud:
            return await asyncio.to_thread(cloud.plan, goal, 3)
        return [
            "Search for the book",
            "Traditional Chinese books",
            "Open first product",
        ], 0.0

    tasks = []
    steps = []
    data = dict(
        site=BASE,
        chrome=browser.version,
        planner="deepseek-flash" if cloud else "fixture",
        keywords=WORDS,
        steps=steps,
        tasks=tasks,
        status="running",
        timing="Nonoverlapping steps from start of plan and tab preparation through verified results, excludes initial SQL. Real search submit, direct navigation to predicted filter and first product, live href checks before activation. Nearest rank P95.",
    )
    data["definitions"] = {
        "page_load_ms": "Browser navigation start to first verified usable DOM, includes overlapping loads, excludes unrelated assets still loading",
        "operation_ms": "Control lookup, submit or activate and verification, excluding foreground wait for page and plan",
        "page_wait_ms": "Remaining page wait on critical path after dispatch or target selection",
        "elapsed_ms": "From previous verification, includes all waits. First starts with planning and preloading. SQL setup excluded.",
    }

    def save():
        stats = {
            k: describe(s.get(k) for s in steps)
            for k in [
                "elapsed_ms",
                "operation_ms",
                "page_load_ms",
                "page_wait_ms",
                "switch_verify_ms",
                "extract_ms",
                "qwen_ms",
                "action_verify_ms",
            ]
        }
        stats.update(
            tasks_ok=sum(t["ok"] for t in tasks),
            steps_ok=sum(s["ok"] for s in steps),
            planned_steps=12,
            planning=describe(t.get("planning_ms") for t in tasks),
        )
        data["summary"] = stats
        stats["including_warmup_ms"] = describe(
            s["elapsed_ms"]
            + (
                next(t.get("warmup_ms", 0) for t in tasks if t["word"] == s["word"])
                if s["step"] == 1
                else 0
            )
            for s in steps
        )
        stats["within_178"] = sum(s["ok"] and s["elapsed_ms"] <= 178 for s in steps)

    for word in WORDS:
        setup = now()
        tabs = []
        jobs = {}
        records = {}
        r = None
        t = dict(word=word, ok=False, initial_attempts=[], background=records)
        tasks.append(t)
        filtered = BASE + "/search?k=" + word + "&pt=t"
        goal = f"Search the store for {word} using the main search box, filter to Traditional Chinese books (繁體書), then open the first product in the filtered results."
        t["goal"] = goal

        async def prepare(url, stage, title=None):
            rec = records[stage] = dict(url=url, start_ms=now() - zero, attempts=[])
            for n in range(2):
                tab = await ctx.new_page()
                tabs.append(tab)
                try:
                    if stage == 2:

                        def dispatch(product):
                            if 3 not in jobs:
                                jobs[3] = asyncio.create_task(
                                    prepare(product["url"], 3, product["title"])
                                )

                        await watch(tab, url, rec, zero, dispatch)
                    resp = await tab.goto(url, wait_until="commit", timeout=25000)
                    check(
                        resp and resp.status == 200 and tab.url == url, "invalid page"
                    )
                    if stage == 2:
                        await tab.locator(S[2]).first.wait_for()
                        if "stream_product" not in rec:
                            body = await resp.text()
                            rec["response_ms"] = now() - zero
                            if "stream_product" not in rec:
                                rec["fallback"] = True
                                rec["stream_product"] = first_product(body)
                                rec["parsed_ms"] = now() - zero
                                dispatch(rec["stream_product"])
                        product = rec["stream_product"]
                        rec.update(response_product=product)
                        a = tab.locator(S[2]).first
                        await a.wait_for()
                        href = await a.evaluate("e=>e.href")
                        name = await a.locator("h3").inner_text()
                        check(
                            re.fullmatch(re.escape(BASE) + r"/product/index/\d+", href)
                            and name,
                            "invalid product",
                        )
                        await tab.locator(".Facets.商品類型").wait_for()
                        check(
                            "繁體書"
                            in await tab.locator(".Facets.商品類型").inner_text(),
                            "filter",
                        )
                        rec.update(product=href, name=name)
                        check(
                            href == product["url"]
                            and " ".join(name.split())
                            == " ".join(product["title"].split()),
                            "network DOM mismatch",
                        )
                        rec["matched"] = True
                    else:
                        await tab.get_by_text(title, exact=True).first.wait_for()
                        check(title in await tab.title(), "title mismatch")
                    rec.update(await nav(tab))
                    rec["ready_ms"] = now() - zero
                    rec["attempts"].append("ready")
                    return tab
                except Exception as e:
                    rec["attempts"].append(type(e).__name__)
                    if n or isinstance(e, ValueError):
                        raise
                    await tab.close()

        async def choose(page, i, r):
            trusted(page)
            generic = None
            try:
                if i == 0:
                    generic = await search_box(page)
                elif i == 1:
                    generic = await filter_target(page, "繁體書")
                else:
                    generic, _, _ = await product_link(page, r"/product/index/\d+$")
            except ValueError:
                pass
            loc = page.locator(S[i])
            rows = await loc.evaluate_all(
                r"""els=>els.slice(0,5).map(e=>({label:e.placeholder||e.innerText.split('\n')[0].trim(),target:e.href||e.id,title:e.querySelector('h3')?.innerText}))"""
            )
            check(rows, "no controls")
            r["controls"] = rows
            hits = [
                j
                for j, x in enumerate(rows)
                if (
                    x["target"] == "qu"
                    if i == 0
                    else x["target"] == filtered and "繁體書" in x["label"]
                    if i == 1
                    else j == 0
                    and x.get("title")
                    and re.fullmatch(
                        re.escape(BASE) + r"/product/index/\d+", x["target"]
                    )
                )
            ]
            if len(hits) == 1:
                j = hits[0]
                r["method"] = "local"
            else:
                intents, _ = await jobs[0]
                labels = [f"{k + 1}. {x['label']}" for k, x in enumerate(rows)]
                choices = [Candidate(f"C{k + 1}", x) for k, x in enumerate(labels)]
                check(cloud is not None, "ambiguous control")
                ans = await asyncio.to_thread(Qwen(cloud).choose, intents[i], choices)
                r.update(
                    method="qwen", qwen_ms=ans.milliseconds, confidence=ans.confidence
                )
                j = int(ans.id[1:]) - 1
                check(ans.confidence >= 0.8, "uncertain decision")
            control = loc.nth(j)
            target = rows[j]["target"]
            check(await control.evaluate("e=>e.href||e.id") == target, "changed target")
            r["generic_match"] = (
                generic is not None
                and await generic.evaluate("e=>e.closest('a')?.href||e.id") == target
            )
            if r["generic_match"]:
                control = generic
            r.update(selected=j, target=target)
            return control, rows[j]

        try:
            p = await ctx.new_page()
            tabs.append(p)
            for attempt in range(3):
                ts = now()
                try:
                    await p.goto(
                        BASE + "/search?k=SQL", wait_until="commit", timeout=22000
                    )
                    await p.locator("#qu").wait_for()
                    await p.locator("#txt_qu").wait_for(timeout=15000)
                    t["initial_attempts"].append(dict(ms=now() - ts, ok=True))
                    break
                except Exception as err:
                    t["initial_attempts"].append(
                        dict(ms=now() - ts, ok=False, error=type(err).__name__)
                    )
                    if attempt == 2:
                        raise
            warm_start = now()
            t["warmup"] = warm and await p.evaluate(
                """async()=>{try{const a=await fetch('/',{method:"HEAD",cache:"no-store",signal:AbortSignal.timeout(4000)});return a.status}catch(e){return e.name}}"""
            )
            t["warmup_ms"] = now() - warm_start if warm else 0
            t["setup_ms"] = now() - setup
            zero = start = now()
            jobs[0] = asyncio.create_task(plan(goal))
            jobs[2] = asyncio.create_task(prepare(filtered, 2))
            for i in range(3):
                r = dict(
                    word=word, step=i + 1, before=p.url, start_ms=start - zero, ok=False
                )
                steps.append(r)
                if i == 1:
                    intents, t["planning_ms"] = await jobs[0]
                    t["plan"] = intents
                    check(
                        re.search("traditional|繁體|繁体", intents[1], re.I)
                        and re.search("first|1st|#1|第一", intents[2], re.I),
                        "unexpected plan",
                    )
                op = now()
                r["plan_wait_ms"] = op - start
                ts = now()
                control, x = await choose(p, i, r)
                r["extract_ms"] = now() - ts
                act = now()
                if i == 0:
                    check(x["target"] == "qu", "search")
                    await control.fill(word)
                    await control.press("Enter", no_wait_after=True)
                    wait_start = now()
                    await p.wait_for_url(
                        lambda u: (
                            u.startswith(BASE + "/search")
                            and any(
                                parse_qs(urlsplit(u).query).get(k) == [word]
                                for k in ("k", "qu")
                            )
                        ),
                        wait_until="commit",
                    )
                    await p.locator(S[2]).first.wait_for()
                    await p.locator(S[1]).first.wait_for()
                    r.update(await nav(p))
                    check(word.lower() in (await p.title()).lower(), "query")
                else:
                    check(
                        x["target"] == filtered if i == 1 else r["selected"] == 0,
                        "unexpected choice",
                    )
                    wait_start = now()
                    p = await jobs[i + 1]
                    r.update(
                        {
                            k: records[i + 1][k]
                            for k in ("page_load_ms", "ttfb_ms", "document_ms")
                        }
                    )
                    check(p.url == x["target"], "prediction mismatch")
                    r["background_wait_ms"] = now() - act
                r["page_wait_ms"] = now() - wait_start
                trusted(p)
                ts = now()
                await p.bring_to_front()
                r["activate_ms"] = now() - ts
                if i < 2:
                    await p.locator(S[2]).first.wait_for()
                    if i == 1:
                        check(
                            "繁體書"
                            in await p.locator(".Facets.商品類型").inner_text(),
                            "filter",
                        )
                else:
                    await p.get_by_text(x["title"], exact=True).first.wait_for()
                    check(x["title"] in await p.title(), "detail")
                title = await p.title()
                end = now()
                r.update(
                    operation_ms=end - op - r["page_wait_ms"],
                    after=p.url,
                    title=title,
                    ok=True,
                    action_verify_ms=end - act,
                    elapsed_ms=end - start,
                    verified_ms=end - zero,
                )
                if i:
                    r["switch_verify_ms"] = end - ts
                start = end
                print(
                    word,
                    i + 1,
                    r["method"],
                    round(r["elapsed_ms"]),
                    round(r["operation_ms"]),
                    round(r["page_load_ms"]),
                )
            t.update(
                ok=True,
                execution_ms=end - zero,
                including_warmup_ms=end - zero + t["warmup_ms"],
            )
        except Exception as e:
            t["error"] = type(e).__name__
            if r and not r["ok"]:
                r.update(error=t["error"], elapsed_ms=now() - start)
            print(word, t["error"])
            if isinstance(e, (Stopped, RuntimeError)):
                break
        finally:
            t["wall_ms"] = now() - setup
            while any(not j.done() for j in jobs.values()):
                await asyncio.gather(*list(jobs.values()), return_exceptions=True)
            for j in jobs.values():
                j.exception()
            await asyncio.gather(*(tab.close() for tab in tabs), return_exceptions=True)
            save()
    data["status"] = "finished" if len(tasks) == 4 else "interrupted"
    save()
    await ctx.close()
    return data
