"""Parse bounded Finder to TextEdit commands. The user prepares one local workspace."""

import re

from .pointer import SPEEDS
from .shopping import need

DRAG_SPEEDS = (*SPEEDS, "rapid")
SAMPLES = ("Coral.txt", "Ocean.txt", "Pine.txt")
NAME = r"[A-Za-z0-9][A-Za-z0-9_-]{0,29}\.txt"
CN = (
    r"从\s*(?:Finder|访达)\s*(?:的\s*RL-Files\s*窗口)?\s*依次把\s*(?P<items>.+?)"
    r"\s*逐个拖到(?:右侧)?文本编辑的\s*RL-List\s*文稿末尾"
    r"(?:。只用鼠标拖拽，每次确认路径出现后再拖下一个，完成后停止，不操作其他窗口)?[。]?"
)
EN = (
    r"Drag (?P<items>.+?) (?:one by one )?from Finder to (?:the end of )?"
    r"RL-List in TextEdit(?: in order)?[.]?"
)

TW = (
    r"從\s*Finder\s*(?:的\s*RL-Files\s*視窗)?\s*依序將\s*(?P<items>.+?)"
    r"\s*逐一拖到「文字編輯」的\s*RL-List\s*文件末尾[。]?"
)
JA = r"Finderから\s*(?P<items>.+?)\s*を順番にテキストエディットの\s*RL-List\s*の末尾にドラッグする[。]?"
ES = r"Arrastra (?P<items>.+?) desde Finder al final de RL-List en TextEdit[.]?"


def check_names(names):
    need(
        1 <= len(names) <= 3
        and all(isinstance(n, str) and re.fullmatch(NAME, n) for n in names)
        and len({n.lower() for n in names}) == len(names),
        "Choose one to three distinct .txt sample names without paths.",
    )


def drag_plan(goal):
    need(isinstance(goal, str) and 0 < len(goal) <= 240, "Invalid drag goal.")
    match = next(
        (
            m
            for p in (CN, EN, TW, JA, ES)
            if (m := re.fullmatch(p, goal.strip(), flags=re.I))
        ),
        None,
    )
    need(match, "Try Drag Coral.txt from Finder to RL-List in TextEdit.")
    names = re.split(r"\s*(?:、|，|,)\s*|\s+(?:and|y)\s+", match["items"])
    check_names(names)
    return dict(
        site="finder",
        name="Finder → TextEdit",
        files=names,
        count=len(names),
        query=names[0],
        category=names[1] if len(names) > 1 else "",
        title=names[2] if len(names) > 2 else "",
    )


def admit(session, plan, speed):
    need(session, "Prepare a Finder drag in ReflexLab first.")
    need(
        session["speed"] in DRAG_SPEEDS and speed in (None, session["speed"]),
        "Use the speed chosen when preparing the drag.",
    )
    need(set(plan["files"]) <= set(session["files"]), "Use only prepared file names.")


def expected_text(header, paths):
    return header + "".join(str(p) for p in paths)
