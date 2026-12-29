"""Bounded multilingual shopping plans and validation for the Desktop Chrome adapter."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .models import Candidate, LocalRanker, Stopped, validate

ORIGINS = {"apple-us": "https://www.apple.com", "sanmin": "https://www.sanmin.com.tw"}
FILTERS = {"Accessories": "accessories", "繁體書": "t", "簡體書": "s", "外文書": "a"}
ACTIONS = ("search", "filter", "open")
_HINT = "Try “Search Apple for iPhone, filter Accessories and open the first result” or “在三民书局搜索 Python，筛选繁体书，打开第 2 本”。"


def need(ok, reason):
    if not ok:
        raise Stopped(reason)


def clean(s):
    return " ".join(unicodedata.normalize("NFKC", s).split())


# Match the entire request. Preserve the search text verbatim and keep supplied
# choices distinct from defaults that need confirmation in on-demand mode.
_EXTRA_FILTERS = {
    "accesorios": "Accessories",
    "libros en chino tradicional": "繁體書",
    "libros en chino simplificado": "簡體書",
    "libros en otros idiomas": "外文書",
    "アクセサリ": "Accessories",
    "アクセサリー": "Accessories",
    "繁体字の本": "繁體書",
    "簡体字の本": "簡體書",
    "洋書": "外文書",
}
_EXTRA_ORDINALS = {
    "最初": 1,
    "primero": 1,
    **{
        word: i
        for i, word in enumerate(
            "primer segundo tercer cuarto quinto sexto séptimo octavo noveno décimo".split(),
            1,
        )
    },
}
_SPA = re.compile(
    r"busca(?:r)?\s+(?:(?:en\s+(?P<prefix>Apple(?: US)?|Sanmin)\s+)(?P<term>[^,]+?)|"
    r"(?P<query>[^,]+?)\s+en\s+(?P<store>Apple(?: US)?|Sanmin))"
    r"(?:(?:\s*,\s*(?:y\s+)?|\s+y\s+)filtra(?:r)?\s+(?:por\s+)?(?P<filter>accesorios|libros en chino (?:tradicional|simplificado)|libros en otros idiomas))?"
    r"(?:(?:\s*,\s*(?:y\s+)?|\s+y\s+)(?P<open>abre|abrir)\s+(?:el\s+)?(?:(?P<number>\d+|\w+)\s+resultado|resultado(?:\s+(?P<index>\d+))?|los detalles))?[.!]?",
    re.I,
)
_JPN = re.compile(
    r"(?P<store>Apple(?: US)?|アップル|Sanmin|三民書局)\s*で\s*(?P<query>.+?)\s*を検索(?:して(?:ください)?|し|する)?"
    r"(?:\s*[,、]?\s*(?P<filter>アクセサリー?|繁体字の本|簡体字の本|洋書)(?:に|で)絞り込(?:み|んで|む))?"
    r"(?:\s*[,、]?\s*(?:(?P<number>最初|\d+番目)の)?(?P<open>結果|詳細|商品)を開(?:く|いて|いてください))?[。.]?",
    re.I,
)


def _localized_plan(text, include_defaults):
    match = _SPA.fullmatch(text) or _JPN.fullmatch(text)
    need(match, _HINT)
    parts = match.groupdict()
    name = (parts.get("prefix") or parts["store"]).casefold()
    site = "sanmin" if name in ("sanmin", "三民書局") else "apple-us"
    q = (parts.get("term") or parts["query"]).strip()
    for left, right in ('""', "“”", "「」", "『』", "«»"):
        if q.startswith(left) and q.endswith(right):
            q = q[1:-1]
            break
    # A malformed second instruction must not become part of a search term.
    need(
        not re.search(
            r"(?i)\b(?:abre|abrir|filtrar?|en (?:Apple|Sanmin)|y (?:luego|busca))\b|を検索|を開|絞り込",
            q,
        ),
        _HINT,
    )
    category = "繁體書" if site == "sanmin" else "Accessories"
    if parts["filter"]:
        category = _EXTRA_FILTERS.get(parts["filter"].casefold())
        need(category, "Unexpected filter.")
        need((site == "apple-us") == (category == "Accessories"), "Unexpected filter.")
    n = parts.get("index") or parts.get("number")
    token = n.casefold().removesuffix("番目") if n else ""
    position = (
        int(token) if token.isdecimal() else _EXTRA_ORDINALS.get(token, 0 if n else 1)
    )
    need(1 <= position <= 10, "Choose a result from 1 to 10.")
    return _finish_plan(
        site,
        q,
        category,
        position,
        bool(parts["open"]),
        bool(parts["filter"]),
        bool(n),
        include_defaults,
    )


def parse_goal(goal: str, *, include_defaults=False) -> dict:
    """Accept search, optionally a category and a result ordinal. Reject unsupported actions."""
    need(isinstance(goal, str) and 0 < len(goal) <= 240, _HINT)
    text = clean(goal)
    need(
        not re.search(
            r"(?i)https?[:/]|www\.|@|账户|賬戶|登录|登入|付款|下[单單]|購買|购买|加入|购物车|購物車|支付|提交|发送|删除|价格|价钱|低于|以内|便宜|排序|最贵|最小|比价|比较|推荐|下载|上传|结账|結帳|按[销量評价]|"
            r"\b(buy|purchase|email|send|login|pay|checkout|delete|cart|order|discount|sort|cheapest|under|below|price|compare|download|upload)\b|[$¥€£]|[<>]",
            text,
        ),
        "Only search, category filters and opening product pages are available.",
    )
    need(
        not re.search(
            r"(?i)京东|淘宝|拼多多|天猫|亚马逊|\b(amazon|ebay|walmart|taobao|jd\.com)\b",
            text,
        ),
        "Choose Apple US or Sanmin. Other stores are not supported.",
    )
    if re.match(r"(?i)busca(?:r)?\s", text) or "を検索" in text:
        need(
            not re.search(
                r"(?i)\b(?:comprar?|pagar?|pide|guardar?|enviar?|subir?|añad(?:ir|e)|agregar?|ordena(?:r)?|precio|cesta|elimina(?:r)?|inicia(?:r)? sesión|carrito|descarga(?:r)?)\b|購入|買う|カート|ログイン|支払|削除|並べ替え|ダウンロード",
                text,
            ),
            "Only read-only store searches are supported.",
        )
        return _localized_plan(text, include_defaults)
    sanmin = bool(re.search(r"(?i)三民|\bsanmin\b", text))
    apple = bool(
        re.search(r"(?i)苹果官网|蘋果官網|\bapple(?:\s+us)?\b|苹果商店|蘋果商店", text)
    )
    need(not (sanmin and apple), "Choose one store per task.")
    options = [
        ("繁體書", r"繁[体體](?:中文)?[书書]?|traditional(?: chinese)?(?: books?)?"),
        ("簡體書", r"[简簡][体體](?:中文)?[书書]?|simplified(?: chinese)?(?: books?)?"),
        ("外文書", r"外文[书書]?|foreign(?: language)? books?"),
        ("Accessories", r"配件|配饰|accessories"),
    ]
    categories = [label for label, pattern in options if re.search(pattern, text, re.I)]
    need(len(categories) <= 1, "Choose a single filter.")
    if categories and not apple and not sanmin:
        sanmin = categories[0] != "Accessories"
    if not sanmin and not apple:
        apple = bool(
            re.search(
                r"(?i)苹果|蘋果|iphone|ipad|macbook|airpods|apple watch|imac|magsafe",
                text,
            )
        )
    need(apple or sanmin or categories, _HINT)
    site = "sanmin" if sanmin else "apple-us"
    category = categories[0] if categories else ("繁體書" if sanmin else "Accessories")
    need(
        sanmin != (category == "Accessories"),
        "This store does not support that category.",
    )
    filtering = bool(re.search(r"(?i)筛选|篩選|过滤|過濾|\bfilter\b", text))
    need(not filtering or categories, "Specify Accessories, 繁體書, 簡體書 or 外文書.")
    # An initial 'open Apple' is navigation, not a request for a product.
    term = re.search(
        r"(?i)\b(?:search(?:\s+for)?|find|look\s+up)\b|搜索|搜尋|搜寻|查找|找一下|搜一下|搜|找",
        text,
    )
    need(term, _HINT)
    tail = text[term.end() :].strip()
    opening = bool(
        re.search(
            r"(?i)打开|打開|点开|點開|查看|详情|詳情|\b(open|show|view|details?)\b",
            tail,
        )
    )
    # Product names such as "iPhone 16" are not requests for result 16.
    choose_tail = re.split(
        r"(?i)打开|打開|点开|點開|查看|\b(?:open|view|show)\b", tail, 1
    )
    selection = choose_tail[-1] if len(choose_tail) == 2 else ""
    ordinal = re.search(
        r"(?i)第\s*([一二三四五六七八九十兩两\d]+)|"
        r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d+(?:st|nd|rd|th)?)\b",
        selection,
    )
    position = 1
    if ordinal:
        token = next(t for t in ordinal.groups() if t).lower()
        indexes = {v: i + 1 for i, v in enumerate("一二三四五六七八九十")}
        indexes.update(
            {
                v: i + 1
                for i, v in enumerate(
                    "first second third fourth fifth sixth seventh eighth ninth tenth".split()
                )
            }
        )
        indexes.update({"兩": 2, "两": 2})
        position = indexes.get(token, 0)
        if token[0].isdigit():
            position = int(re.match(r"\d+", token).group())
        need(1 <= position <= 10, "Choose a result from 1 to 10.")
        opening = True
    quoted = re.search(r"""["“「『]([^"”」』]{1,64})["”」』]""", tail)
    if quoted:
        q = quoted.group(1)
    else:
        tail = re.sub(
            r"(?i)^(?:on\s+)?(?:the\s+)?(?:apple(?:\s+us)?|sanmin)(?:\s+store)?\s+for\s+",
            "",
            tail,
        ).strip()
        tail = re.sub(
            r"(?i)^for\s+|^(?:一下|一个|一本|商品[:：]|关键词[:：])\s*", "", tail
        )
        tail = tail.lstrip(":： ")
        tail = re.sub(
            r"(?i)^apple(?: us)?\s+(?=iphone|ipad|macbook|airpods|imac|magsafe)",
            "",
            tail,
        )
        q = re.split(
            r"(?i)[,。;!、?]|(?:并且|然后|然後|并|並|再|只看|筛选|篩選|过滤|過濾|打开|打開|点开|點開|查看)|\s+(?:and|then|on|at|from|in|filter|show|open|view|with|select)\b",
            tail,
            1,
        )[0]
        for _, pattern in options:
            q = re.sub(r"(?i)(?:的|\s)*(?:" + pattern + r")\s*$", "", q)
    return _finish_plan(
        site,
        q,
        category,
        position,
        opening,
        bool(categories),
        bool(ordinal),
        include_defaults,
    )


def _finish_plan(
    site,
    q,
    category,
    position,
    opening,
    explicit_filter,
    explicit_position,
    include_defaults,
):
    q = clean(q).strip(" .'‘’")
    need(
        bool(re.fullmatch(r"[\w\u3400-\u9fff][\w\u3400-\u9fff .+&’'()\-]{0,63}", q))
        and re.search(r"[\w\u3400-\u9fff]", q),
        _HINT,
    )
    count = 3 if opening else (2 if explicit_filter else 1)
    plan = dict(site=site, query=q, category=category, position=position, count=count)
    # Preserve which choices the parser supplied. A product number in the
    # search query does not constitute an explicit result selection.
    if include_defaults and opening:
        defaults = []
        if not explicit_filter:
            defaults.append("filter")
        if not explicit_position:
            defaults.append("open")
        if defaults:
            plan["defaults"] = defaults
    return plan


def search_url(plan):
    prefix = "/us/search/" if plan["site"] == "apple-us" else "/search?k="
    return ORIGINS[plan["site"]] + prefix + quote(plan["query"], safe="")


def product_url(site, url):
    need(isinstance(url, str) and len(url) < 2048, "Invalid product link.")
    u = urlsplit(url)
    pattern = (
        r"/shop/product/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_%.-]+)*/?"
        if site == "apple-us"
        else r"/product/index/\d+"
    )
    need(
        u.scheme == "https"
        and "https://" + u.netloc == ORIGINS[site]
        and re.fullmatch(pattern, u.path)
        and all(
            part not in (".", "..") and not any(c in unquote(part) for c in "/\\")
            for part in u.path.split("/")
        ),
        "Unexpected product link.",
    )
    need(not re.search(r"(?i)%(?:2e|2f|5c|25)", u.path), "Unexpected product address.")
    return ORIGINS[site] + u.path


def check_search(plan, url, filtered=False):
    u = urlsplit(url)
    need(
        u.scheme == "https" and "https://" + u.netloc == ORIGINS[plan["site"]],
        "Wrong store.",
    )
    params = parse_qs(u.query)
    if plan["site"] == "apple-us":
        match = re.fullmatch("/(?:us/)?search/([^/]+)/?", u.path)
        need(
            match and unquote(match[1]).casefold() == plan["query"].casefold(),
            "Unexpected Apple search.",
        )
    else:
        need(
            u.path == "/search" and params.get("k") == [plan["query"]],
            "Unexpected bookstore search.",
        )
        if filtered:
            need(
                params.get("pt") == [FILTERS[plan["category"]]], "Filter did not apply."
            )


def verified_step(plan, index, observation, prior, *, local=True):
    """Validate DOM receipts. Keep only the selected title/path, never page HTML or tracking queries."""
    need(
        isinstance(observation, dict) and index in range(plan["count"]),
        "Unexpected step.",
    )
    site = plan["site"]
    url = observation.get("url")
    need(isinstance(url, str) and len(url) < 2048, "Missing page location.")
    if index == 0:
        check_search(plan, url)
        labels = observation.get("categories")
        need(
            isinstance(labels, list)
            and 0 < len(labels) <= 24
            and all(isinstance(x, str) and 0 < len(x) <= 100 for x in labels),
            "No verifiable search results.",
        )
        result = {"url": search_url(plan), "label": plan["query"]}
        if plan["count"] > 1 and local:
            choices = [Candidate(str(i), clean(x)) for i, x in enumerate(labels)]
            decision = LocalRanker().choose(plan["category"], choices)
            selected = validate(
                {"id": decision.id, "confidence": decision.confidence},
                choices,
                decision.model,
                decision.milliseconds,
            )
            need(
                choices[int(selected.id)].label == plan["category"],
                "Requested filter is unavailable.",
            )
            result["decision"] = dict(
                model=selected.model,
                id=selected.id,
                label=plan["category"],
                elapsed_ms=selected.milliseconds,
            )
        return result
    if index == 1:
        check_search(plan, url, filtered=True)
        need(
            observation.get("selected") == plan["category"],
            "Category selection was not confirmed.",
        )
        links = observation.get("products")
        n = plan["position"]
        need(
            isinstance(links, list) and n <= len(links) <= 10,
            "Not enough matching products.",
        )
        item = links[n - 1]
        need(
            isinstance(item, dict)
            and isinstance(item.get("title"), str)
            and 0 < len(item["title"].strip()) <= 280,
            "Product has no title.",
        )
        return dict(
            label=plan["category"],
            available=len(links),
            target=product_url(site, item.get("url")),
            title=clean(item["title"]),
        )
    expected = prior[1]
    actual = product_url(site, url)
    need(
        actual.rstrip("/") == expected["target"].rstrip("/"),
        "Detail page has a different address.",
    )
    title = observation.get("title")
    need(
        isinstance(title, str)
        and clean(title).casefold() == expected["title"].casefold(),
        "Detail page title did not match the chosen product.",
    )
    return dict(label=expected["title"], url=actual)
