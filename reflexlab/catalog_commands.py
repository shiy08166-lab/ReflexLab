"""Multilingual named-result instructions. Only these public starting pages are available."""

from __future__ import annotations

import re
import unicodedata

from .catalog import Goal
from .models import Stopped

# Starting points only. Search fields, filters, result links and heading checks are generic.
CATALOGS = {
    "adafruit": ("Adafruit", "https://www.adafruit.com/"),
    "arduino": ("Arduino Official Store", "https://store.arduino.cc/search"),
    "gutenberg": ("Project Gutenberg", "https://www.gutenberg.org/"),
}
ALIASES = {
    "arduino": "arduino",
    "arduino store": "arduino",
    "arduino 官方商店": "arduino",
    "古腾堡计划": "gutenberg",
    "古騰堡計劃": "gutenberg",
    "gutenberg": "gutenberg",
    **{name.casefold(): key for key, (name, _) in CATALOGS.items()},
}
SITE = (
    "(?:" + "|".join(re.escape(s) for s in sorted(ALIASES, key=len, reverse=True)) + ")"
)
HINT = 'Try a named result. On Arduino, search for "uno", filter by "Board" and open "Arduino Uno Rev3".'
# A token is a quoted label or plain text bounded by the next action.
LABEL = r'(?:"[^"]{1,180}"|[^,。！？;!"\n]{1,180}?)'
SEPARATOR = r"(?:\s*,\s*(?:(?:and|then)\s+)?|\s+(?:and|then)\s+)"
EN = re.compile(
    rf"(?:please )?(?:(?:on|at) (?P<site>{SITE}),? (?:search(?: for)?|find)"
    rf"|search (?P<store>{SITE}) for|(?:find|search for)) "
    rf"(?P<query>{LABEL})(?: on (?P<after>{SITE}))?{SEPARATOR}"
    rf"(?:filter(?: by| to)?|select|choose) (?P<facet>{LABEL}){SEPARATOR}"
    rf"(?:open|view) (?P<title>{LABEL})"
    rf"(?:(?:,? (?:and )?(?:verify|check) (?:the )?heading(?: is)?| with (?:the )?heading) (?P<heading>{LABEL}))?"
    r"[.]?(?: Use only the current test page and stop at the detail heading[.])?",
    re.I,
)
ZH = re.compile(
    rf"(?:请|請)?(?:在|到)\s*(?P<site>{SITE})\s*(?:上|中)?\s*"
    rf"(?:搜索|搜尋|查找|搜)\s*(?P<query>{LABEL})\s*,?\s*(?:然后|然後|再)?"
    rf"(?:筛选|篩選|选择|選擇|只看)\s*(?P<facet>{LABEL})\s*,?\s*(?:并|並|再|然后|然後)?"
    rf"(?:打开|打開|查看|点开|點開)\s*(?P<title>{LABEL})"
    rf"(?:\s*,\s*(?:确认|確認|核对|核對)(?:页|頁|页面|頁面)?(?:标题|標題)(?:为|為|是)?\s*(?P<heading>{LABEL}))?"
    r"[。.]?(?:只用当前测试网页的控件,看到详情标题后停止。)?",
    re.I,
)
# Require quoted site labels in these templates so translated verbs never
# become part of an arbitrary title or an extra instruction.
QUOTED = r'"[^"\n]{1,180}"'
JA = re.compile(
    rf"(?P<site>{SITE})\s*で\s*(?P<query>{QUOTED})\s*を検索(?:し|して)[、,]?\s*"
    rf"(?P<facet>{QUOTED})\s*で絞り込(?:み|んで)[、,]?\s*(?P<title>{QUOTED})\s*を"
    rf"(?:開く|開き[、,]?\s*見出しが\s*(?P<heading>{QUOTED})\s*であることを確認する)[。.]?",
    re.I,
)
ES = re.compile(
    rf"En (?P<site>{SITE}),? busca (?P<query>{QUOTED}), filtra por (?P<facet>{QUOTED})"
    rf",? y abre (?P<title>{QUOTED})(?: con el encabezado (?P<heading>{QUOTED}))?[.]?",
    re.I,
)
UNSUPPORTED = re.compile(
    r"https?[:/]|www\.|@|[<>{};\\]|//|登录|登入|购买|購買|支付|加购|购物车|下单|下载|上传|提交|删除|注册|发送"
    r"|購入|ログイン|支払|カート|削除|送信|ダウンロード|アップロード"
    r"|\b(comprar?|pagar?|eliminar?|carrito|enviar?|descargar?|iniciar? sesión)\b"
    r"|\b(buy|purchase|checkout|cart|log ?in|sign in|delete|submit|send|pay|download|upload|register)\b",
    re.I,
)


def label(raw):
    text = raw.strip()
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1].strip()
    if not text or UNSUPPORTED.search(text):
        raise Stopped("Only search, filter and opening a named result are available.")
    return text


def catalog_plan(instruction):
    """Return None for the legacy adapters. Fail closed on incomplete catalog requests."""
    if not isinstance(instruction, str) or len(instruction) > 240:
        return None
    text = unicodedata.normalize("NFKC", instruction.strip())
    if not re.search(SITE, text, re.I):
        return None
    if any(ord(c) < 32 for c in text):
        raise Stopped(HINT)
    text = " ".join(
        text.translate(str.maketrans({c: '"' for c in "「」『』“”«»"})).split()
    )
    match = (
        ZH.fullmatch(text)
        or EN.fullmatch(text)
        or JA.fullmatch(text)
        or ES.fullmatch(text)
    )
    if not match:
        # A book or accessory named after a catalog still belongs to the requested store.
        if re.search(
            r"\b(apple|sanmin)\b|(?:Apple(?: US)?|Sanmin|アップル)\s*で|三民|苹果官网|蘋果官網",
            text,
            re.I,
        ):
            return None
        raise Stopped(HINT)
    fields = match.groupdict()
    sites = [fields[k] for k in ("site", "store", "after") if fields.get(k)]
    if len(sites) != 1:
        raise Stopped(HINT)
    site = ALIASES.get(sites[0].casefold())
    if not site:
        raise Stopped(HINT)
    name, start = CATALOGS[site]
    goal = Goal(
        start,
        label(fields["query"]),
        label(fields["facet"]),
        label(fields["title"]),
        heading=label(fields["heading"]) if fields.get("heading") else "",
    )
    goal.validate()
    return dict(
        site=site,
        name=name,
        query=goal.query,
        category=goal.facet,
        title=goal.title,
        heading=goal.heading or goal.title,
        count=3,
    )


def as_goal(plan):
    return Goal(
        CATALOGS[plan["site"]][1],
        plan["query"],
        plan["category"],
        plan["title"],
        heading=plan["heading"],
    )
